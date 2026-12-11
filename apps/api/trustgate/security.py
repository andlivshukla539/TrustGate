"""Request-level safety: body limits, per-IP rate limiting, admin guard.

These are deliberately small and dependency-free. They are not a replacement for
a real gateway; they exist so a single public instance cannot be turned into a
credit-burning appliance by a scripted client.

The rate limiter can share its sliding-window counters across worker processes
by pointing ``TRUSTGATE_RATE_DB`` at a SQLite file (stdlib only). Without it the
counters live in this process, so ``uvicorn --workers 4`` would grant four times
the intended allowance.
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import secrets
import sqlite3
import time
from collections import defaultdict, deque
from threading import Lock
from typing import Deque, Dict, Optional, Tuple

from fastapi import HTTPException, Request, UploadFile

logger = logging.getLogger("trustgate.security")

# Declared upload cap (kept in one place so the route and the middleware agree).
MAX_UPLOAD_BYTES = int(os.getenv("TRUSTGATE_MAX_UPLOAD_BYTES", str(10 * 1024 * 1024)))
MAX_JSON_BYTES = int(os.getenv("TRUSTGATE_MAX_JSON_BYTES", str(2 * 1024 * 1024)))
CHUNK = 64 * 1024

# Only these peer addresses may supply X-Forwarded-For. Empty (the default) means
# the connection's own address is used, so a client cannot choose its own bucket.
TRUSTED_PROXIES = tuple(p.strip() for p in
                        os.getenv("TRUSTGATE_TRUSTED_PROXIES", "").split(",") if p.strip())

MAX_RANK_PDFS = 10
_LIMITS = {
    "/scan": MAX_UPLOAD_BYTES,
    "/score-pdf": MAX_UPLOAD_BYTES + 64 * 1024,
    "/rank-pdfs": MAX_UPLOAD_BYTES * MAX_RANK_PDFS + 64 * 1024,
    "/demo/attack": 8 * 1024,
}
def _normalize_path(path: str) -> str:
    """Collapse parameterized routes so limits and rate rules match them."""
    if path.startswith("/demo/attack/"):
        return "/demo/attack"
    return path


def limit_for(path: str) -> int:
    return _LIMITS.get(_normalize_path(path), MAX_JSON_BYTES)


def client_ip(scope) -> str:
    """The caller's address, following X-Forwarded-For only from a trusted proxy.

    Behind nginx/Cloudflare every request arrives from the proxy's address; using
    it directly would put all visitors in one bucket. Reading the header from an
    untrusted peer would instead let a caller pick its own limit.
    """
    client = scope.get("client")
    peer = client[0] if client else "unknown"
    if not TRUSTED_PROXIES or peer not in TRUSTED_PROXIES:
        return peer
    headers = {key.decode("latin-1").lower(): value.decode("latin-1")
               for key, value in scope.get("headers", [])}
    chain = [part.strip() for part in headers.get("x-forwarded-for", "").split(",")
             if part.strip()]
    # Right to left: the last hop that is not one of our own proxies is the caller.
    for candidate in reversed(chain):
        if candidate not in TRUSTED_PROXIES:
            return candidate
    return peer


class BodyLimitMiddleware:
    """Reject oversized bodies before the application reads them.

    Only the declared ``Content-Length`` is checked here (a streaming client
    without one is caught by :func:`read_limited` inside the route), which keeps
    the middleware cheap and avoids re-reading the body.
    """

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        headers = {key.decode("latin-1").lower(): value.decode("latin-1")
                   for key, value in scope.get("headers", [])}
        declared = headers.get("content-length")
        if declared:
            try:
                too_big = int(declared) > limit_for(scope.get("path", ""))
            except ValueError:
                too_big = False
            if too_big:
                payload = json.dumps({
                    "detail": f"Request body exceeds the limit for {scope.get('path')}."
                }).encode()
                await send({"type": "http.response.start", "status": 413,
                            "headers": [(b"content-type", b"application/json"),
                                        (b"content-length", str(len(payload)).encode())]})
                await send({"type": "http.response.body", "body": payload})
                return
        await self.app(scope, receive, send)


class RateLimitStore:
    """Sliding-window hit counter.

    ``path=None`` keeps everything in this process. A path opens a SQLite file
    that every worker on the host shares, so the configured limit is the real
    limit rather than a per-worker one. Any SQLite failure degrades to the
    in-process counters instead of failing the request.
    """

    def __init__(self, path: Optional[str] = None):
        self.path = path
        self._lock = Lock()
        self._hits: Dict[str, Deque[float]] = defaultdict(deque)
        self._db: Optional[sqlite3.Connection] = None
        if path:
            try:
                db = sqlite3.connect(path, timeout=5.0, check_same_thread=False)
                db.execute("PRAGMA journal_mode=WAL")
                db.execute("PRAGMA synchronous=NORMAL")
                db.execute(
                    "CREATE TABLE IF NOT EXISTS hits (key TEXT NOT NULL, ts REAL NOT NULL)"
                )
                db.execute("CREATE INDEX IF NOT EXISTS hits_key_ts ON hits (key, ts)")
                db.commit()
                self._db = db
            except sqlite3.Error as exc:
                logger.warning("rate-limit store unusable (%s); using in-process counters", exc)
                self._db = None

    def allow(self, key: str, limit: int, window: int) -> Tuple[bool, float]:
        if self._db is not None:
            try:
                return self._allow_sql(key, limit, window)
            except sqlite3.Error as exc:
                logger.warning("rate-limit store failed (%s); using in-process counters", exc)
                self._db = None
        return self._allow_memory(key, limit, window)

    def _allow_memory(self, key: str, limit: int, window: int) -> Tuple[bool, float]:
        now = time.monotonic()
        with self._lock:
            if len(self._hits) > 50_000:  # bound memory on a hostile client pool
                self._hits.clear()
            bucket = self._hits[key]
            while bucket and now - bucket[0] > window:
                bucket.popleft()
            if len(bucket) >= limit:
                return False, max(0.0, window - (now - bucket[0]))
            bucket.append(now)
            return True, 0.0

    def _allow_sql(self, key: str, limit: int, window: int) -> Tuple[bool, float]:
        assert self._db is not None
        now = time.time()
        with self._lock:
            db = self._db
            db.execute("DELETE FROM hits WHERE key = ? AND ts <= ?", (key, now - window))
            (count,) = db.execute("SELECT COUNT(*) FROM hits WHERE key = ?", (key,)).fetchone()
            if count >= limit:
                (oldest,) = db.execute(
                    "SELECT MIN(ts) FROM hits WHERE key = ?", (key,)).fetchone()
                db.commit()
                return False, max(0.0, window - (now - (oldest or now)))
            db.execute("INSERT INTO hits (key, ts) VALUES (?, ?)", (key, now))
            # Global bound: drop anything older than an hour on every write.
            db.execute("DELETE FROM hits WHERE ts <= ?", (now - 3600,))
            db.commit()
            return True, 0.0

    def close(self) -> None:
        if self._db is not None:
            try:
                self._db.close()
            finally:
                self._db = None


class RateLimitMiddleware:
    """Fixed-route per-IP limiter for expensive calls (sliding window per route)."""

    RULES: Dict[Tuple[str, str], Tuple[int, int]] = {
        ("POST", "/scan"): (int(os.getenv("TRUSTGATE_RATE_SCAN", "30")), 60),
        ("POST", "/score"): (int(os.getenv("TRUSTGATE_RATE_SCORE", "30")), 60),
        ("POST", "/score-pdf"): (int(os.getenv("TRUSTGATE_RATE_SCORE", "30")), 60),
        ("POST", "/gate/text"): (int(os.getenv("TRUSTGATE_RATE_SCORE", "30")), 60),
        ("POST", "/rank"): (int(os.getenv("TRUSTGATE_RATE_RANK", "10")), 60),
        ("POST", "/rank-pdfs"): (int(os.getenv("TRUSTGATE_RATE_RANK", "10")), 60),
        ("POST", "/benchmark/run"): (int(os.getenv("TRUSTGATE_RATE_BENCH", "1")), 300),
        ("POST", "/demo/attack"): (int(os.getenv("TRUSTGATE_RATE_DEMO", "60")), 60),
        # Reads that cost real work: a cache miss rebuilds all 40 fixtures.
        ("GET", "/benchmark/detection"): (int(os.getenv("TRUSTGATE_RATE_DETECT", "20")), 60),
        ("GET", "/demo/pool"): (int(os.getenv("TRUSTGATE_RATE_DEMO", "60")), 60),
    }

    def __init__(self, app):
        self.app = app
        self.enabled = os.getenv("TRUSTGATE_RATE_LIMIT", "on").lower() not in ("off", "0", "false")
        self.store = RateLimitStore(os.getenv("TRUSTGATE_RATE_DB") or None)

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or not self.enabled:
            await self.app(scope, receive, send)
            return
        raw_path = scope.get("path", "")
        norm_path = _normalize_path(raw_path)
        rule = self.RULES.get((scope.get("method", ""), norm_path))
        if rule is None:
            await self.app(scope, receive, send)
            return
        ip = client_ip(scope)
        limit, window = rule
        key = f"{ip}:{norm_path}"
        if self.store._db is not None:
            allowed, retry_after = await asyncio.to_thread(
                self.store.allow, key, limit, window
            )
        else:
            allowed, retry_after = self.store.allow(key, limit, window)
        if not allowed:
            payload = json.dumps({
                "detail": f"Rate limit exceeded for {norm_path} ({limit}/{window}s)."
            }).encode()
            await send({"type": "http.response.start", "status": 429,
                        "headers": [(b"content-type", b"application/json"),
                                    (b"retry-after", str(int(retry_after) + 1).encode()),
                                    (b"content-length", str(len(payload)).encode())]})
            await send({"type": "http.response.body", "body": payload})
            return
        await self.app(scope, receive, send)


async def read_limited(upload: UploadFile, limit: int | None = None) -> bytes:
    """Read an upload with a hard byte ceiling, aborting as soon as it is passed."""
    if limit is None:
        limit = MAX_UPLOAD_BYTES
    data = bytearray()
    while True:
        chunk = await upload.read(CHUNK)
        if not chunk:
            break
        data.extend(chunk)
        if len(data) > limit:
            raise HTTPException(413, f"File exceeds the {limit // (1024 * 1024)}MB limit.")
    return bytes(data)


def client_is_loopback(request: Request) -> bool:
    host =client_ip(request.scope)
    return host in ("127.0.0.1", "::1", "localhost", "testclient")


def require_admin(request: Request) -> None:
    """Guard cost-bearing endpoints.

    With ``TRUSTGATE_ADMIN_TOKEN`` set, a matching ``X-TrustGate-Token`` header
    is required. Without it, only loopback callers are allowed — so a deployed
    instance does not expose a public "spend the owner's credits" button.
    """
    token = os.getenv("TRUSTGATE_ADMIN_TOKEN", "")
    if not token:
        if client_is_loopback(request):
            return
        raise HTTPException(
            403,
            "Benchmark runs are disabled for remote callers. "
            "Set TRUSTGATE_ADMIN_TOKEN and send it as X-TrustGate-Token.",
        )
    provided = request.headers.get("x-trustgate-token", "")
    if not secrets.compare_digest(provided, token):
        raise HTTPException(403, "Invalid admin token.")

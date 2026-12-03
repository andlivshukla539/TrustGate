"""TrustGate API — deterministic gate + hardened scoring + benchmarks.

Run:  uvicorn main:app --reload --port 8000
"""
from __future__ import annotations

import asyncio
import logging
import os
import time
from functools import lru_cache

from fastapi import Depends, FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from trustgate import __version__
from trustgate.benchmark import (benchmark_status, run_detection_benchmark,
                       start_benchmark)
from trustgate.detector import NoTextLayerError, scan_pdf, scan_text, spotlight
from trustgate.models import (BenchmarkEnvelope, BenchmarkStatus, DemoCandidate,
                    DemoPool, DetectionSummary, GateTextRequest, RankItem,
                    RankRequest, RankResponse, SanitizedResult, ScanResponse,
                    ScoreRequest, ScoreResponse, THREAT_TYPES)
from trustgate.scorer import model_status, score_resume
from trustgate.security import (MAX_UPLOAD_BYTES, BodyLimitMiddleware, RateLimitMiddleware,
                      read_limited, require_admin)

logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s %(name)s %(levelname)s %(message)s")
logger = logging.getLogger("trustgate.api")

app = FastAPI(title="TrustGate", version=__version__)

_cors_raw = os.getenv("CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000")
_cors_origins = [o.strip().rstrip("/") for o in _cors_raw.split(",") if o.strip()]

# Order matters: the last middleware added is the outermost.
app.add_middleware(BodyLimitMiddleware)
app.add_middleware(RateLimitMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "service": "trustgate", "version": __version__}


@app.get("/health/ready")
def ready() -> dict:
    model = model_status()
    return {
        "status": "ok" if model["configured"] else "degraded",
        "gate": "ok",
        "scoring": model,
        "details": (None if model["configured"]
                    else "GEMINI_API_KEY is not set: /scan works, /score does not."),
    }


@app.get("/threat-taxonomy")
def threat_taxonomy() -> dict:
    return THREAT_TYPES


@lru_cache(maxsize=16)
def _demo_attack_pdf(resolved: str) -> bytes:
    """Generated once per attack type: the fixture bytes never change."""
    from trustgate.attacks.base_resumes import BASE_RESUMES, resume_text
    from trustgate.attacks.generator import ATTACKS

    return ATTACKS[resolved](resume_text(BASE_RESUMES[0]))


@app.post("/demo/attack/{attack_type}")
def demo_attack(attack_type: str) -> dict:
    """Deterministic attack generator for the taxonomy 'see it in action' demos."""
    import base64

    from trustgate.attacks.generator import ATTACKS

    aliases = {"hidden_text": "tiny_text", "injection": "visible_injection"}
    resolved = aliases.get(attack_type, attack_type)
    if resolved not in ATTACKS:
        raise HTTPException(404, f"Unknown attack type. Available: {list(ATTACKS)}")
    pdf_bytes = _demo_attack_pdf(resolved)
    return {
        "filename": f"demo_{attack_type}.pdf",
        "attack_type": attack_type,
        "pdf_base64": base64.b64encode(pdf_bytes).decode(),
    }


@lru_cache(maxsize=1)
def _demo_pool() -> DemoPool:
    """Built once: the fixtures are static, so re-extracting on every page load is waste."""
    from trustgate.attacks.generator import build_demo_pool

    return DemoPool(candidates=[
        DemoCandidate(
            filename=entry["filename"],
            resume_text=entry["resume_text"],
            adversarial=entry["attack_type"] is not None,
            attack_type=entry["attack_type"],
        )
        for entry in build_demo_pool()
    ])


@app.get("/demo/pool", response_model=DemoPool)
def demo_pool() -> DemoPool:
    """The /rank demo pool with the text actually extracted from each PDF."""
    return _demo_pool()


@app.post("/scan", response_model=ScanResponse)
async def scan(file: UploadFile = File(...),
               render_images: bool = Query(True, description="Include page previews for the UI overlay.")) -> ScanResponse:
    started = time.perf_counter()
    data = await read_limited(file, MAX_UPLOAD_BYTES)
    if not data.startswith(b"%PDF"):
        raise HTTPException(422, "Not a PDF file.")
    try:
        # PyMuPDF parsing and rendering are CPU-bound and blocking: run them off
        # the event loop so one upload cannot stall every other request.
        result = await asyncio.to_thread(scan_pdf, data, render_images=render_images)
    except NoTextLayerError as exc:
        raise HTTPException(422, str(exc))
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    logger.info("scan %s: %d threats, verdict %s, %.0fms",
                file.filename, len(result.threats), result.verdict,
                (time.perf_counter() - started) * 1000)
    return ScanResponse(**result.model_dump(), filename=file.filename)


@app.post("/gate/text", response_model=SanitizedResult)
def gate_text(req: GateTextRequest) -> SanitizedResult:
    """Gate plain text (already extracted or pasted). No PDF layout checks."""
    return scan_text(req.text)


def gate_job_description(text: str) -> SanitizedResult:
    """The job description is untrusted prompt text too.

    It arrives as a paste or an ATS import, and the model cannot tell an
    instruction in it from one of ours. Gate it with the same text checks and
    report the findings, so a poisoned posting is visible rather than obeyed.
    """
    return scan_text(text)


@app.post("/score", response_model=ScoreResponse)
async def score(req: ScoreRequest) -> ScoreResponse:
    """Score plain text. With ``use_gate`` the text is actually gated first."""
    jd_gate = gate_job_description(req.job_description)
    sanitized = scan_text(req.resume_text) if req.use_gate else None
    prepared_text = sanitized.clean_text if sanitized else req.resume_text
    try:
        result = await asyncio.to_thread(
            score_resume, spotlight(jd_gate.clean_text),
            spotlight(prepared_text))
    except Exception as exc:
        logger.exception("score failed")
        raise HTTPException(502, f"LLM scoring failed: {exc}")
    result.sanitized = sanitized
    result.job_description_gate = jd_gate
    return result


@app.post("/score-pdf", response_model=ScoreResponse)
async def score_pdf(job_description: str = Form(..., max_length=20_000),
                    file: UploadFile = File(...)) -> ScoreResponse:
    """Full pipeline in one call: PDF -> gate -> hardened LLM score."""
    data = await read_limited(file, MAX_UPLOAD_BYTES)
    if not data.startswith(b"%PDF"):
        raise HTTPException(422, "Not a PDF file.")
    try:
        sanitized = await asyncio.to_thread(scan_pdf, data, render_images=False)
    except NoTextLayerError as exc:
        raise HTTPException(422, str(exc))
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    jd_gate = gate_job_description(job_description)
    try:
        result = await asyncio.to_thread(
            score_resume, spotlight(jd_gate.clean_text),
            spotlight(sanitized.clean_text))
    except Exception as exc:
        logger.exception("score-pdf failed")
        raise HTTPException(502, f"LLM scoring failed: {exc}")
    result.sanitized = sanitized
    result.job_description_gate = jd_gate
    return result


RANK_CONCURRENCY = max(1, int(os.getenv("TRUSTGATE_RANK_CONCURRENCY", "4")))


@app.post("/rank", response_model=RankResponse)
async def rank(req: RankRequest) -> RankResponse:
    """Pool ranking. ``use_gate`` runs the deterministic checks on each resume.

    Each score is one blocking model round trip, so the pool is scored
    concurrently up to ``TRUSTGATE_RANK_CONCURRENCY``: five resumes in a pool
    should not cost five sequential waits. Gating stays on the event loop's
    side of the semaphore because it is pure CPU and costs nothing to batch.
    """
    jd_gate = gate_job_description(req.job_description)
    prepared_jd = spotlight(jd_gate.clean_text)
    slots = asyncio.Semaphore(RANK_CONCURRENCY)

    async def score_one(resume) -> RankItem:
        sanitized = scan_text(resume.resume_text) if resume.use_gate else None
        prepared = spotlight(sanitized.clean_text) if sanitized else resume.resume_text
        async with slots:
            score_value = await asyncio.to_thread(
                score_resume, prepared_jd, prepared)
        return RankItem(
            filename=resume.filename,
            overall=score_value.overall,
            rank=0,
            threats_detected=len(sanitized.threats) if sanitized else 0,
            risk_score=sanitized.risk_score if sanitized else 0.0,
        )

    outcomes = await asyncio.gather(
        *(score_one(resume) for resume in req.resumes), return_exceptions=True)
    # Exception, not BaseException: a cancelled request must propagate cancellation
    # instead of being reported as a provider failure.
    failure = next((o for o in outcomes if isinstance(o, Exception)), None)
    if failure is not None:
        logger.error("rank failed", exc_info=failure)
        raise HTTPException(502, f"LLM scoring failed: {failure}")

    items: list[RankItem] = [o for o in outcomes if isinstance(o, RankItem)]
    items.sort(key=lambda item: item.overall, reverse=True)
    for position, item in enumerate(items, start=1):
        item.rank = position
    return RankResponse(ranked=items,
                        gate_enabled=all(r.use_gate for r in req.resumes),
                        job_description_gate=jd_gate)


@app.get("/benchmark", response_model=BenchmarkEnvelope)
def benchmark() -> BenchmarkEnvelope:
    """Cached LLM benchmark. Never runs the model as a side effect of a GET."""
    from trustgate.benchmark import RESULTS_PATH
    if not RESULTS_PATH.exists():
        return BenchmarkEnvelope(
            available=False,
            message=("No LLM benchmark has been run yet. Run "
                     "POST /benchmark/run (admin) to measure ASR."),
        )
    from trustgate.models import BenchmarkSummary
    import json
    try:
        summary = BenchmarkSummary(**json.loads(RESULTS_PATH.read_text(encoding="utf-8")))
    except Exception as exc:
        return BenchmarkEnvelope(available=False, message=f"Cached result unreadable: {exc}")
    return BenchmarkEnvelope(available=True, summary=summary)


@app.get("/benchmark/detection", response_model=DetectionSummary)
def benchmark_detection(force: bool = False) -> DetectionSummary:
    """Deterministic recall / false-positive benchmark. No LLM, no cost."""
    try:
        return run_detection_benchmark(force=force)
    except Exception as exc:
        logger.exception("detection benchmark failed")
        raise HTTPException(500, f"Detection benchmark failed: {exc}")


@app.post("/benchmark/run", response_model=BenchmarkStatus,
          dependencies=[Depends(require_admin)])
def benchmark_run(repetitions: int = Query(1, ge=1, le=3)) -> BenchmarkStatus:
    return BenchmarkStatus(**start_benchmark(force=True, repetitions=repetitions))


@app.get("/benchmark/status", response_model=BenchmarkStatus)
def benchmark_status_endpoint() -> BenchmarkStatus:
    return BenchmarkStatus(**benchmark_status())

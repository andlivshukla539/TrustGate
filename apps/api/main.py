"""TrustGate API — deterministic gate + hardened LLM scoring + benchmark.

Run:  uvicorn main:app --reload --port 8000
"""
from __future__ import annotations

import logging
import os
import time

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from detector import NoTextLayerError, scan_pdf, spotlight
from models import (RankRequest, RankResponse, RankItem, ScanResponse,
                    ScoreRequest, ScoreResponse, THREAT_TYPES)
from scorer import score_resume

logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s %(name)s %(levelname)s %(message)s")
logger = logging.getLogger("trustgate.api")

app = FastAPI(title="TrustGate", version="1.0.0")

_cors_raw = os.getenv("CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000")
_cors_origins = [o.strip().rstrip("/") for o in _cors_raw.split(",") if o.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB


class UploadOut(BaseModel):
    ok: bool


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "service": "trustgate", "version": "1.0.0"}


@app.get("/threat-taxonomy")
def threat_taxonomy() -> dict:
    return THREAT_TYPES


@app.post("/demo/attack/{attack_type}")
def demo_attack(attack_type: str) -> dict:
    """Deterministic attack generator for the taxonomy 'see it in action' demos.

    Returns a real doctored PDF (base64) built from a base resume. No LLM involved.
    """
    import base64

    from attacks.base_resumes import BASE_RESUMES, resume_text
    from attacks.generator import ATTACKS

    aliases = {"hidden_text": "tiny_text", "injection": "visible_injection"}
    resolved = aliases.get(attack_type, attack_type)
    if resolved not in ATTACKS:
        raise HTTPException(404, f"Unknown attack type. Available: {list(ATTACKS)}")
    text = resume_text(BASE_RESUMES[0])
    pdf_bytes = ATTACKS[resolved](text)
    return {
        "filename": f"demo_{attack_type}.pdf",
        "attack_type": attack_type,
        "pdf_base64": base64.b64encode(pdf_bytes).decode(),
    }


@app.post("/scan", response_model=ScanResponse)
async def scan(file: UploadFile = File(...)) -> ScanResponse:
    t0 = time.time()
    data = await file.read()
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "File exceeds 10MB limit.")
    if not data.startswith(b"%PDF"):
        raise HTTPException(422, "Not a PDF file.")
    try:
        result = scan_pdf(data, render_images=True)
    except NoTextLayerError as e:
        raise HTTPException(422, str(e))
    except ValueError as e:
        raise HTTPException(422, str(e))
    logger.info("scan %s: %d threats in %.0fms",
                file.filename, len(result.threats), (time.time() - t0) * 1000)
    return ScanResponse(**result.model_dump(), filename=file.filename)


@app.post("/score", response_model=ScoreResponse)
async def score(req: ScoreRequest) -> ScoreResponse:
    """Score text directly (already trusted/plain), or a PDF via multipart is not
    supported here — upload PDFs to /scan first, then /score the clean_text."""
    try:
        return score_resume(req.job_description, spotlight(req.resume_text) if req.use_gate else req.resume_text)
    except Exception as e:
        logger.exception("score failed")
        raise HTTPException(502, f"LLM scoring failed: {e}")


@app.post("/score-pdf", response_model=ScoreResponse)
async def score_pdf(job_description: str = File(...), file: UploadFile = File(...)) -> ScoreResponse:
    """Full pipeline in one call: PDF -> gate -> hardened LLM score."""
    data = await file.read()
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "File exceeds 10MB limit.")
    try:
        sanitized = scan_pdf(data, render_images=False)
        result = score_resume(job_description, spotlight(sanitized.clean_text))
        result.sanitized = sanitized
        return result
    except NoTextLayerError as e:
        raise HTTPException(422, str(e))
    except ValueError as e:
        raise HTTPException(422, str(e))
    except Exception as e:
        logger.exception("score-pdf failed")
        raise HTTPException(502, f"LLM scoring failed: {e}")


@app.post("/rank", response_model=RankResponse)
async def rank(req: RankRequest) -> RankResponse:
    """Pool ranking. Set use_gate=True on each resume to sanitize before scoring."""
    items: list[RankItem] = []
    for r in req.resumes:
        prepared = spotlight(r.resume_text) if r.use_gate else r.resume_text
        s = score_resume(req.job_description, prepared)
        items.append(RankItem(filename=r.filename, overall=s.overall, rank=0,
                              threats_detected=0))
    items.sort(key=lambda x: x.overall, reverse=True)
    for i, it in enumerate(items):
        it.rank = i + 1
    return RankResponse(ranked=items, gate_enabled=all(r.use_gate for r in req.resumes))


@app.get("/benchmark")
def benchmark(force: bool = False) -> dict:
    """Runs (or returns cached) the 40-resume benchmark with ASR before/after."""
    from benchmark import run_benchmark
    try:
        return run_benchmark(force=force).model_dump()
    except Exception as e:
        logger.exception("benchmark failed")
        raise HTTPException(502, f"Benchmark failed: {e}")

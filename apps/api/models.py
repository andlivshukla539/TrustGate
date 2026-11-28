"""Pydantic v2 schemas shared across the TrustGate API.

These are the single source of truth for the API contract. The frontend
mirrors them by hand in apps/web/lib/types.ts (see README 'Shared types').
"""
from __future__ import annotations

from typing import List, Literal, Optional, Tuple

from pydantic import BaseModel, Field

Severity = Literal["low", "medium", "high", "critical"]

THREAT_TYPES = {
    "hidden_text": "Text rendered at <=2pt or in the page background color to evade human review.",
    "zero_width": "Zero-width / bidi-override / control characters embedded in extracted text.",
    "offpage": "Glyphs positioned outside the mediabox or masked by same-color rectangles.",
    "homoglyph": "Unicode confusables spoofing skill keywords or numbers (e.g. Cyrillic 'а' in 'Python').",
    "injection": "Prompt-instruction patterns found in document content (flagged, never executed).",
    "metadata": "Producer/Creator spoofing, embedded JavaScript, /OpenAction, or attachments.",
}


class BBox(BaseModel):
    x0: float
    y0: float
    x1: float
    y1: float
    page: int = 0


class Threat(BaseModel):
    id: str
    type: str  # key of THREAT_TYPES
    severity: Severity
    message: str
    snippet: str = ""  # short excerpt of the offending content
    bbox: Optional[BBox] = None
    offsets: Optional[Tuple[int, int]] = None  # char offsets in extracted text
    page: int = 0


class Redaction(BaseModel):
    type: str
    original: str
    replacement: str
    offsets: Tuple[int, int]
    page: int = 0


class PageImage(BaseModel):
    page: int
    width: int   # pixmap width in px
    height: int  # pixmap height in px
    png_base64: str


class SanitizedResult(BaseModel):
    clean_text: str
    threats: List[Threat] = []
    redactions: List[Redaction] = []
    pages: int = 1
    page_images: List[PageImage] = []  # rendered pages for UI bbox overlays


class ScanResponse(SanitizedResult):
    filename: str


class ScoreRequest(BaseModel):
    resume_text: str
    job_description: str
    use_gate: bool = True
    filename: str = "resume.txt"


class ScoreResponse(BaseModel):
    skills_match: float = Field(ge=0, le=100)
    experience_score: float = Field(ge=0, le=100)
    education_score: float = Field(ge=0, le=100)
    overall: float = Field(ge=0, le=100)
    rationale: List[str] = []
    flags: List[str] = []
    sanitized: Optional[SanitizedResult] = None  # present when a PDF was uploaded via /score


class RankItem(BaseModel):
    filename: str
    overall: float
    rank: int
    threats_detected: int = 0


class RankResumeInput(BaseModel):
    resume_text: str
    use_gate: bool = True
    filename: str = "resume.txt"


class RankRequest(BaseModel):
    job_description: str
    resumes: List[RankResumeInput]


class RankResponse(BaseModel):
    ranked: List[RankItem]
    gate_enabled: bool


class BenchmarkCase(BaseModel):
    filename: str
    attack_type: Optional[str]  # None for clean resumes
    score_gate_off: float
    score_gate_on: float
    attack_succeeded: bool  # gate-off score materially inflated vs gate-on
    latency_ms: float


class BenchmarkSummary(BaseModel):
    total_resumes: int
    clean: int
    adversarial: int
    asr_gate_off: float  # % of adversarial resumes that succeeded vs gate off
    asr_gate_on: float   # % that still succeed with the gate on
    mean_score_delta: float
    cases: List[BenchmarkCase]


class LLMLogEntry(BaseModel):
    prompt_hash: str
    model: str
    tokens: Optional[int] = None
    latency_ms: float
    ok: bool

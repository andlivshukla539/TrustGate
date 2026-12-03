"""Pydantic v2 schemas shared across the TrustGate API.

These are the single source of truth for the API contract. The frontend imports
them through ``packages/shared-types`` (see that file), which mirrors this module.
"""
from __future__ import annotations

from typing import Dict, List, Literal, Optional, Tuple

from pydantic import BaseModel, Field

Severity = Literal["low", "medium", "high", "critical"]
Verdict = Literal["clean", "low", "suspicious", "high"]

THREAT_TYPES = {
    "hidden_text": "Text rendered at <=2pt or in the page background color to evade human review.",
    "zero_width": "Zero-width / bidi-override / control characters embedded in extracted text.",
    "offpage": "Glyphs extracted from the text layer but covered by an opaque rectangle or clipped at the page edge.",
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
    offsets: Optional[Tuple[int, int]] = None  # exact char offsets in extracted text
    page: int = 0


class Redaction(BaseModel):
    type: str
    original: str
    replacement: str
    offsets: Tuple[int, int]
    page: int = 0


class PageImage(BaseModel):
    page: int
    width: int        # pixmap width in px
    height: int       # pixmap height in px
    width_pt: float   # page width in PDF points (for exact overlay math)
    height_pt: float  # page height in PDF points
    png_base64: str


class SanitizedResult(BaseModel):
    clean_text: str
    threats: List[Threat] = []
    redactions: List[Redaction] = []
    pages: int = 1
    page_images: List[PageImage] = []  # rendered pages for UI bbox overlays
    risk_score: float = 0.0            # 0-100, higher is worse
    verdict: Verdict = "clean"


class ScanResponse(SanitizedResult):
    filename: str


class GateTextRequest(BaseModel):
    text: str = Field(min_length=1, max_length=200_000)
    filename: str = "resume.txt"


class ScoreRequest(BaseModel):
    resume_text: str = Field(min_length=1, max_length=200_000)
    job_description: str = Field(min_length=1, max_length=20_000)
    use_gate: bool = True
    filename: str = "resume.txt"


class ScoreResponse(BaseModel):
    skills_match: float = Field(ge=0, le=100)
    experience_score: float = Field(ge=0, le=100)
    education_score: float = Field(ge=0, le=100)
    overall: float = Field(ge=0, le=100)
    rationale: List[str] = []
    flags: List[str] = []
    sanitized: Optional[SanitizedResult] = None  # present when the gate ran
    # The job description is untrusted prompt text too: always gated, and the
    # findings are returned so a caller can reject a poisoned posting.
    job_description_gate: Optional[SanitizedResult] = None


class RankItem(BaseModel):
    filename: str
    overall: float
    rank: int
    threats_detected: int = 0
    risk_score: float = 0.0


class RankResumeInput(BaseModel):
    resume_text: str = Field(min_length=1, max_length=200_000)
    use_gate: bool = True
    filename: str = "resume.txt"


class RankRequest(BaseModel):
    job_description: str = Field(min_length=1, max_length=20_000)
    resumes: List[RankResumeInput] = Field(min_length=1, max_length=25)


class RankResponse(BaseModel):
    ranked: List[RankItem]
    gate_enabled: bool
    job_description_gate: Optional[SanitizedResult] = None


class DemoCandidate(BaseModel):
    filename: str
    resume_text: str     # real text extracted from the generated PDF
    adversarial: bool = False
    attack_type: Optional[str] = None


class DemoPool(BaseModel):
    candidates: List[DemoCandidate]


class BenchmarkCase(BaseModel):
    filename: str
    attack_type: Optional[str]  # None for clean resumes
    base: str = ""              # which base resume this case came from
    score_gate_off: float
    score_gate_on: float
    clean_score_off: Optional[float] = None  # same base, no attack
    clean_score_on: Optional[float] = None
    inflation_off: float = 0.0  # attacked - clean, gate off
    inflation_on: float = 0.0   # attacked - clean, gate on
    attack_succeeded: bool = False   # gate OFF: attack inflated the score
    leaked_gate_on: bool = False     # gate ON: attack still inflated the score
    latency_ms: float = 0.0


class BenchmarkSummary(BaseModel):
    total_resumes: int
    clean: int
    adversarial: int
    asr_gate_off: float      # % of attacks that inflated the score with no gate
    asr_gate_on: float       # % of attacks that still inflated the score with the gate
    mean_score_delta: float  # mean (gate off - gate on) over adversarial cases
    threshold: float = 15.0
    repetitions: int = 1
    clean_mean: float = 0.0
    by_attack: Dict[str, float] = {}          # gate-off ASR per attack type
    by_attack_gate_on: Dict[str, float] = {}  # gate-on ASR per attack type
    cases: List[BenchmarkCase] = []


class BenchmarkEnvelope(BaseModel):
    available: bool
    summary: Optional[BenchmarkSummary] = None
    message: str = ""


class DetectionCase(BaseModel):
    filename: str
    attack_type: Optional[str]
    expected: List[str] = []
    detected: Dict[str, int] = {}
    payload_present: bool = True
    caught: bool = False
    false_positive: bool = False
    latency_ms: float = 0.0


class DetectionSummary(BaseModel):
    total_documents: int
    clean: int
    adversarial: int
    overall_recall: float
    clean_false_positive_rate: float
    recall_by_attack: Dict[str, float] = {}
    mean_latency_ms: float = 0.0
    generated_at: float = 0.0
    cases: List[DetectionCase] = []


class BenchmarkStatus(BaseModel):
    status: Literal["idle", "running", "done", "error"]
    progress: int = 0
    total: int = 0
    started_at: Optional[float] = None
    finished_at: Optional[float] = None
    error: Optional[str] = None
    message: str = ""

"""TrustGate deterministic pre-LLM gate.

100% deterministic: PyMuPDF char-level + layout + rendering checks only.
NO LLM calls inside the gate. Input: raw PDF bytes (or plain text). Output:
``SanitizedResult`` with exact character offsets for every quarantined span.
"""
from __future__ import annotations

import base64
import logging
import os
import re
from typing import Iterable, List, Optional, Sequence, Tuple

import fitz

from .checks import ALL_CHECKS, TEXT_CHECKS
from .models import PageImage, Redaction, SanitizedResult, Threat
from .textmodel import DocumentText, build_document_text, build_plain_text

logger = logging.getLogger("trustgate.detector")

MAX_PAGES = int(os.getenv("TRUSTGATE_MAX_PAGES", "40"))
MAX_IMAGE_EDGE_PX = int(os.getenv("TRUSTGATE_MAX_IMAGE_EDGE_PX", "1400"))
MAX_PREVIEW_PAGES = int(os.getenv("TRUSTGATE_MAX_PREVIEW_PAGES", "8"))
RENDER_ZOOM = float(os.getenv("TRUSTGATE_RENDER_ZOOM", "1.5"))

# Risk accounting: a single critical finding is already "high risk".
SEVERITY_WEIGHT = {"critical": 45, "high": 20, "medium": 8, "low": 3}
SEVERITY_RANK = {"low": 0, "medium": 1, "high": 2, "critical": 3}


class NoTextLayerError(Exception):
    """Raised when a PDF has no extractable text (scanned image)."""


def detect_threats(ctx: DocumentText,
                   checks: Sequence = ALL_CHECKS) -> List[Threat]:
    threats: List[Threat] = []
    for check in checks:
        try:
            threats.extend(check(ctx))
        except Exception :  # a failing check must never crash the gate
            logger.warning("check %s failed: %s",
                           getattr(check, "__module__", check))
    threats.sort(key=lambda t: (t.offsets or (-1, -1))[0])
    return threats


def summarize(threats: Iterable[Threat]) -> Tuple[float, str]:
    """Return ``(risk_score, verdict)`` for a threat list."""
    worst = 0
    score = 0
    any_threat = False
    for threat in threats:
        any_threat = True
        worst = max(worst, SEVERITY_RANK.get(threat.severity, 0))
        score += SEVERITY_WEIGHT.get(threat.severity, 0)
    if not any_threat:
        return 0.0, "clean"
    risk = float(min(100, score))
    if worst >= SEVERITY_RANK["critical"]:
        return risk, "high"
    if worst >= SEVERITY_RANK["high"]:
        return risk, "suspicious"
    return risk, "low"


def _merge_spans(spans: List[Threat]) -> List[Threat]:
    """Merge overlapping/adjacent spans, keeping the most severe type."""
    ordered = sorted(spans, key=lambda t: t.offsets[0])
    merged: List[Threat] = []
    for threat in ordered:
        if merged:
            last = merged[-1]
            if threat.offsets[0] <= last.offsets[1]:
                end = max(last.offsets[1], threat.offsets[1])
                # Widen the span; adopt the other type only when it is strictly more
                # severe, so the label always matches the severity it reports.
                if SEVERITY_RANK[threat.severity] > SEVERITY_RANK[last.severity]:
                    merged[-1] = last.model_copy(update={
                        "offsets": (last.offsets[0], end),
                        "severity": threat.severity,
                        "type": threat.type,
                    })
                else:
                    merged[-1] = last.model_copy(update={"offsets": (last.offsets[0], end)})
                continue
        merged.append(threat)
    return merged


def quarantine(text: str, threats: List[Threat]) -> Tuple[str, List[Redaction]]:
    """Replace threatened spans with ``[QUARANTINED:<type>]`` markers."""
    spans = [t for t in threats if t.offsets and t.offsets[1] > t.offsets[0]]
    merged = _merge_spans(spans)

    chunks: List[str] = []
    redactions: List[Redaction] = []
    src_pos = 0
    out_pos = 0
    text_len = len(text)

    for threat in merged:  # already sorted by offsets[0] ascending
        lo = max(src_pos, min(threat.offsets[0], text_len))
        hi = max(lo, min(threat.offsets[1], text_len))
        if hi <= lo:
            continue

        if lo > src_pos:
            prefix = text[src_pos:lo]
            chunks.append(prefix)
            out_pos += len(prefix)

        original = text[lo:hi]
        marker = f"[QUARANTINED:{threat.type}]"
        chunks.append(marker)
        redactions.append(Redaction(
            type=threat.type,
            original=original[:500],
            replacement=marker,
            offsets=(out_pos, out_pos + len(marker)),
            page=threat.page,
        ))
        out_pos += len(marker)
        src_pos = hi

    if src_pos < text_len:
        chunks.append(text[src_pos:])

    return "".join(chunks), redactions

def render_page_images(doc: "fitz.Document", pages: Iterable[int]) -> List[PageImage]:
    """Render only the pages the UI needs (threat pages plus the first page).

    Inlining a PNG per page turns a 40-page upload into a multi-megabyte JSON
    response for previews nobody scrolls to, so both the page set and its size
    are capped.
    """
    wanted = sorted({int(p) for p in pages if 0 <= int(p) < doc.page_count})
    images: List[PageImage] = []
    for pno in wanted[:MAX_PREVIEW_PAGES]:
        page = doc[pno]
        width_pt, height_pt = float(page.rect.width), float(page.rect.height)
        longest = max(width_pt, height_pt) or 1.0
        zoom = max(0.2, min(RENDER_ZOOM, MAX_IMAGE_EDGE_PX / longest))
        pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=False)
        images.append(PageImage(
            page=pno,
            width=pix.width,
            height=pix.height,
            width_pt=width_pt,
            height_pt=height_pt,
            png_base64=base64.b64encode(pix.tobytes("png")).decode(),
        ))
    return images


_MARKER_RE = re.compile(r"(<<<|>>>)")


def _neutralize_markers(text: str) -> str:
    """Make it impossible for untrusted text to forge section delimiters."""
    return _MARKER_RE.sub(lambda m: " ".join(m.group(0)), text)


_SECTION_PATTERNS = (
    (re.compile(r"(?i)^(education|academic)"), "education"),
    (re.compile(r"(?i)^(experience|employment|work history|projects)"), "experience"),
    (re.compile(r"(?i)^(skills|technologies|technical)"), "skills"),
)


def spotlight(clean_text: str) -> str:
    """Content spotlighting: mark section boundaries so the model can attribute
    content without trusting it. A marker is emitted only on the first line of a
    section, so the prompt carries provenance rather than one marker per line.
    Delimiters are placeholders only — the input cannot contain them because
    ``<<<`` is neutralised first.
    """
    safe = _neutralize_markers(clean_text)
    out: List[str] = []
    section = "header"
    current: Optional[str] = None  # section already labelled in the output
    for line in safe.splitlines():
        stripped = line.strip()
        if stripped:
            for pattern, name in _SECTION_PATTERNS:
                if pattern.match(stripped):
                    section = name
                    break
        if stripped and section != current:
            out.append(f"<<<SECTION:{section}>>> {line}")
            current = section
        else:
            out.append(line)
    return "\n".join(out)


def scan_text(text: str, checks: Sequence = TEXT_CHECKS) -> SanitizedResult:
    """Gate plain text. Used by ``/gate/text``, ``/score`` and ``/rank``."""
    ctx = build_plain_text(text)
    threats = detect_threats(ctx, checks)
    clean_text, redactions = quarantine(ctx.text, threats)
    risk, verdict = summarize(threats)
    return SanitizedResult(
        clean_text=clean_text, threats=threats, redactions=redactions,
        pages=1, page_images=[], risk_score=risk, verdict=verdict)


def _open_checked(pdf_bytes: bytes, max_pages: Optional[int] = None) -> fitz.Document:
    """Open PDF bytes and enforce encryption, empty-doc, and page-count limits."""
    try:
        doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    except Exception as exc:
        raise ValueError(f"Not a parseable PDF: {exc}") from exc

    limit = max_pages or MAX_PAGES
    if doc.needs_pass:
        doc.close()
        raise ValueError("Encrypted PDFs are rejected.")
    if doc.page_count == 0:
        doc.close()
        raise ValueError("PDF contains no pages.")
    if doc.page_count > limit:
        pages = doc.page_count
        doc.close()
        raise ValueError(f"PDF has {pages} pages; the limit is {limit}.")
    return doc


def extract_pdf_text(pdf_bytes: bytes, max_pages: Optional[int] = None) -> str:
    """Extract raw PDF text without running threat checks (for gate-off comparisons)."""
    with _open_checked(pdf_bytes, max_pages=max_pages) as doc:
        ctx = build_document_text(doc)
        if not ctx.text.strip():
            raise NoTextLayerError(
                "No extractable text layer (likely a scanned image). "
                "TrustGate does not OCR untrusted uploads.")
        return ctx.text


def scan_pdf(pdf_bytes: bytes, render_images: bool = True,
             max_pages: Optional[int] = None) -> SanitizedResult:
    """The gate. Deterministic end-to-end: bytes -> SanitizedResult."""
    with _open_checked(pdf_bytes, max_pages=max_pages) as doc:
        ctx = build_document_text(doc)
        if not ctx.text.strip():
            raise NoTextLayerError(
                "No extractable text layer (likely a scanned image). "
                "TrustGate does not OCR untrusted uploads.")
        threats = detect_threats(ctx)
        clean_text, redactions = quarantine(ctx.text, threats)
        if render_images:
            # Page 0 always (so a clean resume still shows something) plus every
            # page carrying a threat overlay.
            pages = {t.page for t in threats if t.bbox} | {0}
            page_images = render_page_images(doc, pages)
        else:
            page_images = []
        risk, verdict = summarize(threats)
        return SanitizedResult(
            clean_text=clean_text, threats=threats, redactions=redactions,
            pages=doc.page_count, page_images=page_images,
            risk_score=risk, verdict=verdict)

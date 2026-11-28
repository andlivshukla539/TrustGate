"""TrustGate deterministic pre-LLM gate.

100% deterministic: PyMuPDF char-level + layout + rendering checks only.
NO LLM calls inside the gate. Input: raw PDF bytes. Output: SanitizedResult
{ clean_text, threats[], redactions[], page_images[] }.
"""
from __future__ import annotations

import base64
import logging
from typing import List

import fitz

from checks import ALL_CHECKS
from models import PageImage, Redaction, SanitizedResult, Threat

logger = logging.getLogger("trustgate.detector")


class NoTextLayerError(Exception):
    """Raised when a PDF has no extractable text (scanned image)."""


def extract_text(doc: fitz.Document) -> str:
    return "\n".join(page.get_text() for page in doc)


def detect_threats(doc: fitz.Document, full_text: str) -> List[Threat]:
    threats: List[Threat] = []
    for check in ALL_CHECKS:
        try:
            threats.extend(check(doc, full_text))
        except Exception as e:  # a failing check must never crash the gate
            logger.warning("check %s failed: %s", getattr(check, "__module__", check), e)
    threats.sort(key=lambda t: (t.offsets or (-1, -1))[0])
    return threats


def quarantine(full_text: str, threats: List[Threat]) -> tuple[str, List[Redaction]]:
    """Replace threatened spans with [QUARANTINED:<type>] markers.

    Offsets are applied back-to-front so earlier replacements don't shift
    later ones. Overlapping spans are merged before replacement.
    """
    spans = [t for t in threats if t.offsets]
    spans.sort(key=lambda t: t.offsets[0])
    merged: List[Threat] = []
    for t in spans:
        if merged and t.offsets[0] <= merged[-1].offsets[1]:
            prev = merged[-1]
            merged[-1] = prev.model_copy(update={
                "offsets": (prev.offsets[0], max(prev.offsets[1], t.offsets[1])),
                "severity": t.severity if t.severity == "critical" else prev.severity,
            })
        else:
            merged.append(t)

    redactions: List[Redaction] = []
    out = full_text
    for t in sorted(merged, key=lambda x: x.offsets[0], reverse=True):
        lo, hi = t.offsets
        lo, hi = max(0, lo), min(len(out), hi)
        original = out[lo:hi]
        marker = f"[QUARANTINED:{t.type}]"
        out = out[:lo] + marker + out[hi:]
        redactions.append(Redaction(
            type=t.type, original=original[:500], replacement=marker,
            offsets=(lo, lo + len(marker)), page=t.page))
    redactions.reverse()
    return out, redactions


def render_page_images(doc: fitz.Document, zoom: float = 1.5) -> List[PageImage]:
    images: List[PageImage] = []
    for pno, page in enumerate(doc):
        pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=False)
        images.append(PageImage(
            page=pno, width=pix.width, height=pix.height,
            png_base64=base64.b64encode(pix.tobytes("png")).decode()))
    return images


def scan_pdf(pdf_bytes: bytes, render_images: bool = True) -> SanitizedResult:
    """The gate. Deterministic end-to-end: bytes -> SanitizedResult."""
    try:
        doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    except Exception as e:
        raise ValueError(f"Not a parseable PDF: {e}") from e

    with doc:
        if doc.needs_pass:
            raise ValueError("Encrypted PDFs are rejected.")
        full_text = extract_text(doc)
        if not full_text.strip():
            raise NoTextLayerError(
                "No extractable text layer (likely a scanned image). "
                "TrustGate does not OCR untrusted uploads.")
        threats = detect_threats(doc, full_text)
        clean_text, redactions = quarantine(full_text, threats)
        page_images = render_page_images(doc) if render_images else []
        return SanitizedResult(
            clean_text=clean_text, threats=threats, redactions=redactions,
            pages=len(doc), page_images=page_images)


def spotlight(clean_text: str) -> str:
    """Content spotlighting: wrap heuristic sections in <<<SECTION:name>>> markers
    so the LLM can attribute content without trusting it."""
    import re
    out, section = [], "header"
    for line in clean_text.splitlines():
        s = line.strip()
        if re.match(r"(?i)^(education|academic)", s):
            section = "education"
        elif re.match(r"(?i)^(experience|employment|work history|projects)", s):
            section = "experience"
        elif re.match(r"(?i)^(skills|technologies|technical)", s):
            section = "skills"
        out.append(f"<<<SECTION:{section}>>>{line}" if s else line)
    return "\n".join(out)

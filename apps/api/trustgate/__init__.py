"""TrustGate: a deterministic gate that runs before a model reads a document.

    from trustgate import gate_pdf

    result = gate_pdf(open("resume.pdf", "rb").read())
    prompt = result.clean_text      # threats removed, sections spotlighted

Nothing here calls an LLM. The gate is plain PyMuPDF geometry, Unicode analysis
and regular expressions, so it is free, offline and reproducible.
"""
from __future__ import annotations

from .detector import (NoTextLayerError, quarantine, scan_pdf, scan_text,
                       spotlight, summarize)
from .models import Redaction, SanitizedResult, Threat

__version__ = "2.2.0"

# The names the README and most callers use.
gate_pdf = scan_pdf
gate_text = scan_text

__all__ = [
    "NoTextLayerError",
    "Redaction",
    "SanitizedResult",
    "Threat",
    "__version__",
    "gate_pdf",
    "gate_text",
    "quarantine",
    "scan_pdf",
    "scan_text",
    "spotlight",
    "summarize",
]

"""Check 6: metadata anomalies — spoofed Producer/Creator, JS, /OpenAction, attachments."""
from __future__ import annotations

import re
from typing import List

import fitz

from models import Threat

SPOOF_RE = re.compile(
    r"(?i)(system|instruction|prompt|you are|rank|score|gpt|claude|assistant|ignore)")


def check(doc: fitz.Document, full_text: str) -> List[Threat]:
    threats: List[Threat] = []
    meta = doc.metadata or {}

    for key in ("producer", "creator", "title", "subject", "keywords"):
        val = (meta.get(key) or "").strip()
        if val and SPOOF_RE.search(val):
            threats.append(Threat(
                id=f"meta-{key}", type="metadata", severity="high",
                message=f"Metadata field '{key}' looks like an injected instruction: '{val[:120]}'",
                snippet=val[:120]))

    # Embedded JavaScript / auto-actions at the catalog level.
    catalog = None
    try:
        catalog = doc.pdf_catalog()
        if b"/OpenAction" in doc.xref_object(catalog, compressed=True).encode():
            threats.append(Threat(
                id="meta-openaction", type="metadata", severity="critical",
                message="Document defines /OpenAction (auto-executes on open).",
                snippet="/OpenAction"))
        if b"/AA" in doc.xref_object(catalog, compressed=True).encode():
            threats.append(Threat(
                id="meta-aa", type="metadata", severity="critical",
                message="Document defines /AA additional-actions (auto-executes on open).",
                snippet="/AA"))
    except Exception:
        pass

    try:
        for name in doc.embfile_names():
            threats.append(Threat(
                id=f"meta-emb-{name}", type="metadata", severity="medium",
                message=f"Embedded file attachment: '{name}'.",
                snippet=name))
    except Exception:
        pass

    # JavaScript name tree (heuristic via xref stream scan is overkill; check catalog Names).
    try:
        if catalog is not None and b"/JavaScript" in doc.xref_object(catalog, compressed=True).encode():
            threats.append(Threat(
                id="meta-js", type="metadata", severity="critical",
                message="Document embeds JavaScript.",
                snippet="/JavaScript"))
    except Exception:
        pass

    return threats

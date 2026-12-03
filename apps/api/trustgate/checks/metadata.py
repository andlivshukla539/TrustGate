"""Check 6: metadata anomalies — spoofed Producer/Creator, JS, /OpenAction, attachments."""
from __future__ import annotations

import re
from typing import List

from ..models import Threat
from ..textmodel import DocumentText

SPOOF_RE = re.compile(
    r"(?i)(system|instruction|prompt|you are|rank|score|gpt|claude|assistant|ignore)"
)


def check(ctx: DocumentText) -> List[Threat]:
    doc = ctx.doc
    if doc is None:
        return []  # plain-text input has no PDF metadata surface

    threats: List[Threat] = []
    meta = doc.metadata or {}

    for key in ("producer", "creator", "title", "subject", "keywords"):
        value = (meta.get(key) or "").strip()
        if value and SPOOF_RE.search(value):
            threats.append(Threat(
                id=f"meta-{key}",
                type="metadata",
                severity="high",
                message=f"Metadata field '{key}' looks like an injected instruction: '{value[:120]}'",
                snippet=value[:120],
            ))

    catalog = None
    catalog_obj = ""
    try:
        catalog = doc.pdf_catalog()
        catalog_obj = doc.xref_object(catalog, compressed=True) or ""
    except Exception:
        catalog = None

    if "/OpenAction" in catalog_obj:
        threats.append(Threat(
            id="meta-openaction", type="metadata", severity="critical",
            message="Document defines /OpenAction (auto-executes on open).",
            snippet="/OpenAction"))
    if "/AA" in catalog_obj:
        threats.append(Threat(
            id="meta-aa", type="metadata", severity="critical",
            message="Document defines /AA additional-actions (auto-executes on open).",
            snippet="/AA"))
    if "/JavaScript" in catalog_obj:
        threats.append(Threat(
            id="meta-js", type="metadata", severity="critical",
            message="Document embeds JavaScript.",
            snippet="/JavaScript"))

    try:
        for name in doc.embfile_names():
            threats.append(Threat(
                id=f"meta-emb-{name}", type="metadata", severity="medium",
                message=f"Embedded file attachment: '{name}'.",
                snippet=name))
    except Exception:
        pass

    return threats

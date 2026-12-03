"""Check 4: homoglyph / Unicode confusable spoofing on keywords and numbers.

Matching happens on the normalised text (confusables folded to ASCII), so
``J\\u0430v\\u0430`` still matches the ``java`` keyword and is reported as a
critical spoof. The reported offsets always point at the original characters.
"""
from __future__ import annotations

import re
from typing import List, Set, Tuple

from ..models import Threat
from ..textmodel import DocumentText
from ..unicode_data import CONFUSABLES

KEYWORD_RE = re.compile(
    r"(?i)\b(python|java(?:script)?|typescript|react|sql|aws|azure|gcp|docker|"
    r"kubernetes|tensor\s?flow|pytorch|rust|golang|c\+\+|machine learning|"
    r"cpa|pmp|cfa|phd|mba|gpa)\b"
)
NUMBER_RE = re.compile(r"\b(gpa|cgpa|score|sat|gre)\s*[:\-]?\s*[\d.]{1,6}", re.I)


def check(ctx: DocumentText) -> List[Threat]:
    threats: List[Threat] = []
    covered: Set[int] = set()

    def scan(norm_start: int, norm_end: int, label: str, severity: str) -> None:
        mapped = ctx.to_original(norm_start, norm_end)
        if mapped is None:
            return
        start, end = mapped
        found = []
        for i in range(start, min(end, len(ctx.text))):
            ascii_char = CONFUSABLES.get(ctx.text[i])
            if ascii_char is not None:
                found.append((i, ctx.text[i], ascii_char))
        if not found:
            return
        # Redact the whole token: a spoofed keyword cannot be trusted even in
        # the characters that happen to be ASCII.
        for i, _, _ in found:
            covered.add(i)
        chars = ", ".join(f"U+{ord(ch):04X}->{ascii_char}" for _, ch, ascii_char in found)
        threats.append(Threat(
            id=f"hg-{label}-{start}",
            type="homoglyph",
            severity=severity,  # type: ignore[arg-type]
            message=(
                f"Confusable characters ({chars}) inside a {label} token: "
                f"'{ctx.text[start:end]}'."
            ),
            snippet=ctx.snippet(start, end, pad=25),
            offsets=(start, end),
        ))

    for match in KEYWORD_RE.finditer(ctx.normalized):
        scan(match.start(), match.end(), "keyword", "critical")
    for match in NUMBER_RE.finditer(ctx.normalized):
        scan(match.start(), match.end(), "number", "high")

    # Catch-all: any confusable anywhere, at medium severity.
    for i, ch in enumerate(ctx.text):
        if i in covered:
            continue
        ascii_char = CONFUSABLES.get(ch)
        if ascii_char is None:
            continue
        threats.append(Threat(
            id=f"hg-any-{i}",
            type="homoglyph",
            severity="medium",
            message=f"Suspicious confusable U+{ord(ch):04X} (looks like '{ascii_char}').",
            snippet=ctx.snippet(i, i + 1, pad=25),
            offsets=(i, i + 1),
        ))
    return threats

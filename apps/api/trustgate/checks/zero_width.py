"""Check 2: zero-width, bidi-override and control characters.

Runs are reported as a single threat (one marker in the sanitized text) instead
of one threat per character, which keeps the quarantine readable and the
``Threat`` list small on heavily poisoned documents.
"""
from __future__ import annotations

import re
from typing import List

from ..models import Threat
from ..textmodel import DocumentText
from ..unicode_data import LOW_SEVERITY_INVISIBLE, ZERO_WIDTH_CHARS, char_name

_CLASS = "[" + re.escape(ZERO_WIDTH_CHARS) + "]"
PATTERN = re.compile(_CLASS + "+")


def check(ctx: DocumentText) -> List[Threat]:
    threats: List[Threat] = []
    for match in PATTERN.finditer(ctx.text):
        run = match.group(0)
        chars = sorted(set(run))
        label = ", ".join(char_name(c) for c in chars[:3])
        if len(chars) > 3:
            label += f" (+{len(chars) - 3} more)"
        low_only = all(c in LOW_SEVERITY_INVISIBLE for c in chars)
        threats.append(Threat(
            id=f"zw-{match.start()}",
            type="zero_width",
            severity="medium" if low_only else "high",
            message=(
                f"{len(run)} invisible control character"
                f"{'s' if len(run) > 1 else ''} at offset {match.start()}: {label}."
            ),
            snippet=ctx.snippet(match.start(), match.end(), pad=20),
            offsets=(match.start(), match.end()),
        ))
    return threats

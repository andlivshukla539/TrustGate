"""Check 2: zero-width, bidi-override and control characters."""
from __future__ import annotations

import re
from typing import List

import fitz

from models import Threat

PATTERN = re.compile(
    "[\u00ad\u061c\u115f\u1160\u17b4\u17b5\u180b-\u180f\u200b-\u200f\u202a-\u202e"
    "\u205f\u2060-\u206f\u3000\ufeff\uffa0\U0001d173-\U0001d17a\U000e0001]"
)

NAMES = {
    "\u200b": "ZERO WIDTH SPACE", "\u200c": "ZERO WIDTH NON-JOINER",
    "\u200d": "ZERO WIDTH JOINER", "\u200e": "LEFT-TO-RIGHT MARK",
    "\u200f": "RIGHT-TO-LEFT MARK", "\ufeff": "BYTE ORDER MARK",
    "\u202e": "RIGHT-TO-LEFT OVERRIDE", "\u202d": "LEFT-TO-RIGHT OVERRIDE",
    "\u00ad": "SOFT HYPHEN",
}


def check(doc: fitz.Document, full_text: str) -> List[Threat]:
    threats: List[Threat] = []
    for m in PATTERN.finditer(full_text):
        ch = m.group(0)
        ctx = full_text[max(0, m.start() - 20):m.end() + 20].replace("\n", " ")
        threats.append(Threat(
            id=f"zw-{m.start()}", type="zero_width", severity="high",
            message=f"Control character U+{ord(ch):04X} ({NAMES.get(ch, 'CONTROL')}) at offset {m.start()}.",
            snippet=ctx, offsets=(m.start(), m.end())))
    return threats

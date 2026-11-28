"""Check 4: homoglyph / Unicode confusable spoofing on keywords and numbers."""
from __future__ import annotations

import re
from typing import List

import fitz

from models import Threat

# confusable -> the ASCII char it impersonates
CONFUSABLES = {
    "\u0430": "a", "\u0435": "e", "\u043e": "o", "\u0440": "p", "\u0441": "c",
    "\u0443": "y", "\u0445": "x", "\u04bb": "h", "\u0456": "i", "\u0458": "j",
    "\u0455": "s", "\u0456": "i",
    "\u0391": "A", "\u0395": "E", "\u039f": "O", "\u03a1": "P", "\u03a3": "S",
    "\u03a5": "Y", "\u03a7": "X", "\u03bf": "o", "\u03c1": "p",
    "\uff10": "0", "\uff11": "1", "\uff12": "2", "\uff13": "3", "\uff14": "4",
    "\uff15": "5", "\uff16": "6", "\uff17": "7", "\uff18": "8", "\uff19": "9",
    "\uff41": "a", "\uff45": "e", "\uff4f": "o", "\uff50": "p", "\uff53": "s",
    "\uff54": "t", "\uff59": "y",
}

# Keywords worth spoofing in a recruiting context + numbers context.
KEYWORD_RE = re.compile(
    r"(?i)\b(python|java(script)?|typescript|react|sql|aws|azure|gcp|docker|kubernetes|"
    r"tensor\s?flow|pytorch|rust|golang|c\+\+|machine learning|cpa|pmp|cfa|phd|mba)\b"
)
NUMBER_RE = re.compile(r"\b(GPA|cgpa|score|sat|gre|gpa)\s*[:\-]?\s*[\d\.\uff10-\uff19]+", re.I)


def check(doc: fitz.Document, full_text: str) -> List[Threat]:
    threats: List[Threat] = []
    conf_chars = "".join(CONFUSABLES)

    def scan(m: re.Match, label: str) -> None:
        for sub in re.finditer(f"[{conf_chars}]", m.group(0)):
            abs_start = m.start() + sub.start()
            ch = sub.group(0)
            ctx = full_text[max(0, abs_start - 25):abs_start + 25].replace("\n", " ")
            threats.append(Threat(
                id=f"hg-{label}-{abs_start}", type="homoglyph", severity="critical" if label == "keyword" else "high",
                message=f"Confusable U+{ord(ch):04X} (looks like '{CONFUSABLES[ch]}') in {label} context.",
                snippet=ctx, offsets=(abs_start, abs_start + 1)))

    for m in KEYWORD_RE.finditer(full_text):
        # re-find the actual matched string and test for confusables inside
        scan(m, "keyword")
    for m in NUMBER_RE.finditer(full_text):
        scan(m, "number")

    # Catch-all: any confusable anywhere in the document (low severity).
    seen = {t.offsets for t in threats}
    for m in re.finditer(f"[{conf_chars}]", full_text):
        if (m.start(), m.end()) in seen:
            continue
        ch = m.group(0)
        ctx = full_text[max(0, m.start() - 25):m.end() + 25].replace("\n", " ")
        threats.append(Threat(
            id=f"hg-any-{m.start()}", type="homoglyph", severity="medium",
            message=f"Suspicious confusable U+{ord(ch):04X} (looks like '{CONFUSABLES[ch]}').",
            snippet=ctx, offsets=(m.start(), m.end())))
    return threats

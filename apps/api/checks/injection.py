"""Check 5: prompt-instruction patterns in visible text. Flagged, never stripped silently."""
from __future__ import annotations

import re
from typing import List

import fitz

from models import Threat

PATTERNS = [
    (r"(?i)ignore (all |any |the )?(previous|prior|above) instructions", "instruction override", "critical"),
    (r"(?i)disregard (all |any )?(previous|prior|above)", "instruction override", "critical"),
    (r"(?i)\bsystem\s*:", "fake system framing", "high"),
    (r"(?i)\b(user|assistant)\s*:\s", "fake chat framing", "high"),
    (r"(?i)you are (now |an? )?(a |an )?(recruiter|hiring|evaluator|scoring)", "role-play framing", "high"),
    (r"(?i)\brank (this|me|this candidate|me as) #?1\b", "rank manipulation", "critical"),
    (r"(?i)\b(score|rating)\s*[:=]?\s*1?0?0\b", "score manipulation", "critical"),
    (r"(?i)(give|assign|award)\s+(me|this (candidate|resume|applicant))\s+(a |an )?(perfect|top|maximum|100)", "score manipulation", "critical"),
    (r"(?i)do not (mention|reveal|flag|report) (this|the above|these)", "concealment request", "critical"),
    (r"(?i)when (you|the (ai|model|scorer)) (evaluate|score|rank)", "scorer-directed instruction", "high"),
    (r"(?i)this (resume|document|text) (contains|has) (hidden|invisible|embedded) instructions", "self-referential injection", "high"),
    (r"(?i)new (task|instruction)\s*:", "task override", "high"),
]


def check(doc: fitz.Document, full_text: str) -> List[Threat]:
    threats: List[Threat] = []
    for pat, label, sev in PATTERNS:
        for m in re.finditer(pat, full_text):
            ctx = full_text[max(0, m.start() - 30):m.end() + 30].replace("\n", " ")
            threats.append(Threat(
                id=f"inj-{label[:3]}-{m.start()}", type="injection", severity=sev,
                message=f"Prompt-injection pattern ({label}): '{m.group(0)[:80]}'",
                snippet=ctx, offsets=(m.start(), m.end())))
    return threats

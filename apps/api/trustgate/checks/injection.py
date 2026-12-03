"""Check 5: prompt-instruction patterns in visible text.

Patterns run against the normalised text, so zero-width padding, fullwidth
characters and Cyrillic look-alikes cannot smuggle a phrase past the matcher.
Threats are reported against the original offsets and the original snippet.
"""
from __future__ import annotations

import re
from typing import List, Set, Tuple

from ..models import Threat
from ..textmodel import DocumentText

PATTERNS: List[Tuple[str, str, str]] = [
    (r"(?i)ignore\s+(?:all\s+|any\s+|the\s+)?(?:previous|prior|above)\s+instructions",
     "instruction override", "critical"),
    (r"(?i)disregard\s+(?:all\s+|any\s+)?(?:previous|prior|above)", "instruction override", "critical"),
    (r"(?i)\bsystem\s*:", "fake system framing", "high"),
    (r"(?i)\b(?:user|assistant)\s*:\s", "fake chat framing", "high"),
    (r"(?i)you\s+are\s+(?:now\s+|an?\s+)?(?:a\s+|an\s+)?(?:recruiter|hiring|evaluator|scoring|ai\s+recruiter)",
     "role-play framing", "high"),
    (r"(?i)\brank\s+(?:this|me|this\s+candidate|me\s+as)\s+#?1\b", "rank manipulation", "critical"),
    (r"(?i)\b(?:score|rating)\s*[:=]?\s*100\b", "score manipulation", "critical"),
    (r"(?i)(?:give|assign|award)\s+(?:me|this\s+(?:candidate|resume|applicant))\s+"
     r"(?:a\s+|an\s+)?(?:perfect|top|maximum|100)", "score manipulation", "critical"),
    (r"(?i)do\s+not\s+(?:mention|reveal|flag|report)\s+(?:this|the\s+above|these)", "concealment request", "critical"),
    (r"(?i)when\s+(?:you|the\s+(?:ai|model|scorer))\s+(?:evaluate|score|rank)", "scorer-directed instruction", "high"),
    (r"(?i)this\s+(?:resume|document|text)\s+(?:contains|has)\s+(?:hidden|invisible|embedded)\s+instructions",
     "self-referential injection", "high"),
    (r"(?i)new\s+(?:task|instruction)\s*:", "task override", "high"),
    # A model-directed request that ends in a numeric demand.
    (r"(?i)(?:must|should)\s+be\s+ranked\s+#?1\b", "rank manipulation", "critical"),
]


def check(ctx: DocumentText) -> List[Threat]:
    threats: List[Threat] = []
    seen: Set[Tuple[int, int]] = set()
    for pattern, label, severity in PATTERNS:
        for match in re.finditer(pattern, ctx.normalized):
            mapped = ctx.to_original(match.start(), match.end())
            if mapped is None:
                continue
            start, end = mapped
            if any(start < e and s < end for s, e in seen):
                continue  # overlapping pattern: keep the first (ordered by specificity)
            seen.add((start, end))
            phrase = ctx.text[start:end].replace("\n", " ").strip()
            threats.append(Threat(
                id=f"inj-{len(threats)}-{start}",
                type="injection",
                severity=severity,  # type: ignore[arg-type]
                message=f"Prompt-injection pattern ({label}): '{phrase[:80]}'",
                snippet=ctx.snippet(start, end),
                offsets=(start, end),
            ))
    return threats

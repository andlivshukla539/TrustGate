"""Check 1: tiny text, transparent text, and text in the page background colour.

Uses the canonical spans from :mod:`textmodel`, so a span never has to be
located with ``str.find``. Whether a low-contrast span is actually invisible is
decided by rendering its rectangle (:mod:`visibility`) rather than guessing
from drawing order, so white text on a dark sidebar stays clean and
white-on-white or 1%-opacity-on-white is caught.

Opacity matters because a span painted at ~1% alpha is unreadable but is
extracted exactly like an opaque one; ``get_text("dict")`` does not report it,
so the text model reads it from ``get_texttrace()``.
"""
from __future__ import annotations

import os
from typing import List, Sequence

from ..models import BBox, Threat
from ..textmodel import DocumentText
from ..visibility import region_is_blank

TINY_PT = float(os.getenv("TRUSTGATE_TINY_PT", "2.0"))
COLOR_TOLERANCE = int(os.getenv("TRUSTGATE_COLOR_TOL", "8"))
RGB = Sequence[int]


def _composite(colour: RGB, background: RGB, opacity: float) -> tuple:
    """The colour a reader sees for ``colour`` painted at ``opacity``."""
    opacity = max(0.0, min(1.0, opacity))
    return tuple(round(opacity * c + (1.0 - opacity) * b)
                 for c, b in zip(colour, background))


def check(ctx: DocumentText) -> List[Threat]:
    threats: List[Threat] = []
    backgrounds = {page.index: page.background for page in ctx.pages}
    doc = ctx.doc

    for span in ctx.spans:
        text = span.text.strip()
        if not text:
            continue
        snippet = text[:60]

        if 0 < span.size <= TINY_PT:
            threats.append(Threat(
                id=f"ht-tiny-{span.start}",
                type="hidden_text",
                severity="critical",
                message=f"Text rendered at {span.size:.1f}pt (invisible at normal zoom).",
                snippet=snippet,
                bbox=BBox(x0=span.bbox[0], y0=span.bbox[1], x1=span.bbox[2],
                          y1=span.bbox[3], page=span.page),
                offsets=(span.start, span.end),
                page=span.page,
            ))
            continue

        background = backgrounds.get(span.page, (255, 255, 255))
        # What the glyphs actually look like once their opacity is folded in.
        # For an opaque span this is just its colour, so the existing
        # background-colour rule below is unchanged.
        effective = _composite(span.color, background, span.opacity)
        if max(abs(effective[i] - background[i]) for i in range(3)) > COLOR_TOLERANCE:
            continue

        # Same visible colour as the page: only a real invisibility if the
        # rendering shows no contrast there.
        if doc is None or span.page >= len(ctx.pages):
            continue
        page = doc[span.page]
        if not region_is_blank(page, span.rect(), background):
            continue
        if span.opacity < 0.99:
            message = (f"Text colour {span.color} at {span.opacity:.2f} opacity "
                       f"renders with no visible contrast on background "
                       f"{background}.")
        else:
            message = (f"Text colour {span.color} matches page background "
                       f"{background} and renders with no visible contrast.")
        threats.append(Threat(
            id=f"ht-bg-{span.start}",
            type="hidden_text",
            severity="high",
            message=message,
            snippet=snippet,
            bbox=BBox(x0=span.bbox[0], y0=span.bbox[1], x1=span.bbox[2],
                      y1=span.bbox[3], page=span.page),
            offsets=(span.start, span.end),
            page=span.page,
        ))
    return threats

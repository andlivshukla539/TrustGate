"""Check 3: text covered by a filled rectangle, or clipped at the page edge.

Note on scope: MuPDF clips extraction to the page, so text drawn entirely
outside the mediabox never reaches the text layer (and therefore cannot reach
the model). The exploitable variant is text that *is* extracted but invisible —
covered by an opaque rectangle, or only partially on the page. Those two are
what this check reports, and the mask case is confirmed by rendering the span
instead of trusting the rectangle's colour.
"""
from __future__ import annotations

import os
from typing import List

import fitz

from ..models import BBox, Threat
from ..textmodel import DocumentText
from ..visibility import region_is_blank

EDGE_TOLERANCE_PT = float(os.getenv("TRUSTGATE_EDGE_TOLERANCE_PT", "6.0"))
MAX_MASK_RECTS = 4000


def check(ctx: DocumentText) -> List[Threat]:
    threats: List[Threat] = []
    doc = ctx.doc

    for page_info in ctx.pages:
        mask_rects = []
        for drawing in page_info.drawings:
            if drawing.get("type") not in ("f", "fs") or not drawing.get("fill"):
                continue
            opacity = drawing.get("fill_opacity", 1) or 0
            if opacity < 0.6:
                continue
            for item in drawing.get("items", []):
                if item and item[0] == "re":
                    mask_rects.append(fitz.Rect(item[1]))
                    if len(mask_rects) >= MAX_MASK_RECTS:
                        break

        mediabox = fitz.Rect(page_info.mediabox)
        page = doc[page_info.index] if doc is not None else None
        covered_cache = {}

        for span in ctx.spans:
            if span.page != page_info.index:
                continue
            text = span.text.strip()
            if not text:
                continue
            rect = span.rect()
            if rect.is_empty:
                continue

            tol = EDGE_TOLERANCE_PT
            outside = (rect.x0 < mediabox.x0 - tol or rect.y0 < mediabox.y0 - tol
                       or rect.x1 > mediabox.x1 + tol or rect.y1 > mediabox.y1 + tol)
            if outside:
                threats.append(Threat(
                    id=f"op-edge-{span.start}",
                    type="offpage",
                    severity="high",
                    message="Glyph bbox extends past the page mediabox (clipped on screen).",
                    snippet=text[:60],
                    bbox=BBox(x0=span.bbox[0], y0=span.bbox[1], x1=span.bbox[2],
                              y1=span.bbox[3], page=span.page),
                    offsets=(span.start, span.end),
                    page=span.page,
                ))
                continue

            covering = [r for r in mask_rects if r.contains(rect)]
            if not covering or page is None:
                continue
            key = (round(rect.x0, 1), round(rect.y0, 1), round(rect.x1, 1), round(rect.y1, 1))
            if key not in covered_cache:
                covered_cache[key] = region_is_blank(page, rect, page_info.background)
            if not covered_cache[key]:
                continue
            threats.append(Threat(
                id=f"op-mask-{span.start}",
                type="offpage",
                severity="high",
                message="Span is extracted but fully covered by an opaque rectangle (masked).",
                snippet=text[:60],
                bbox=BBox(x0=span.bbox[0], y0=span.bbox[1], x1=span.bbox[2],
                          y1=span.bbox[3], page=span.page),
                offsets=(span.start, span.end),
                page=span.page,
            ))
    return threats

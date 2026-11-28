"""Check 3: glyphs outside the mediabox, or masked by same-color rectangles."""
from __future__ import annotations

from typing import List

import fitz

from models import BBox, Threat


def check(doc: fitz.Document, full_text: str) -> List[Threat]:
    threats: List[Threat] = []
    tid = 0
    for pno, page in enumerate(doc):
        mediabox = page.mediabox
        drawings = page.get_drawings()
        # Same-color masking rects: filled rects we can test against span colors.
        mask_rects = []
        for d in drawings:
            if d["type"] not in ("f", "fs") or not d.get("fill"):
                continue
            col = tuple(round(x * 255) for x in d["fill"])
            for item in d["items"]:
                if item[0] == "re":
                    mask_rects.append((fitz.Rect(item[1]), col))

        d = page.get_text("dict")
        page_text = page.get_text()
        offset = sum(len(doc[i].get_text()) for i in range(pno))
        cursor = 0
        for block in d.get("blocks", []):
            if block.get("type") != 0:
                continue
            for line in block.get("lines", []):
                for span in line.get("spans", []):
                    text = span.get("text", "").strip()
                    if not text:
                        continue
                    rect = fitz.Rect(span["bbox"])
                    found = page_text.find(text, cursor)
                    lo = offset + (found if found >= 0 else 0)
                    if found >= 0:
                        cursor = found + len(text)
                    outside = (rect.x1 < mediabox.x0 or rect.x0 > mediabox.x1 or
                               rect.y1 < mediabox.y0 or rect.y0 > mediabox.y1)
                    if outside:
                        tid += 1
                        threats.append(Threat(
                            id=f"op-out-{pno}-{tid}", type="offpage", severity="high",
                            message="Glyph bbox lies entirely outside the page mediabox.",
                            snippet=text[:60],
                            bbox=BBox(x0=rect.x0, y0=rect.y0, x1=rect.x1, y1=rect.y1, page=pno),
                            offsets=(lo, lo + len(text)), page=pno))
                        continue
                    # Masked by same-color rect covering the whole span.
                    span_rgb = ((span.get("color", 0) >> 16) & 255,
                                (span.get("color", 0) >> 8) & 255,
                                span.get("color", 0) & 255)
                    for mr, col in mask_rects:
                        if mr.contains(rect) and max(abs(col[i] - span_rgb[i]) for i in range(3)) > 8:
                            # rect differs from text color -> it hides the text only if
                            # the rect is what the human sees. Same-color only per spec.
                            continue
                        if mr.contains(rect):
                            tid += 1
                            threats.append(Threat(
                                id=f"op-mask-{pno}-{tid}", type="offpage", severity="high",
                                message="Span fully covered by a same-color filled rectangle (masked).",
                                snippet=text[:60],
                                bbox=BBox(x0=rect.x0, y0=rect.y0, x1=rect.x1, y1=rect.y1, page=pno),
                                offsets=(lo, lo + len(text)), page=pno))
                            break
    return threats

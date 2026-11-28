"""Check 1: tiny text and text rendered in the page background color."""
from __future__ import annotations

from typing import List

import fitz  # PyMuPDF

from models import BBox, Threat

SEV = {"tiny": "critical", "bg_color": "high"}


def _int_to_rgb(c: int):
    return ((c >> 16) & 255, (c >> 8) & 255, c & 255)


def _page_background_color(page: fitz.Page, drawings: list):
    """Best-guess page background: fill color of the largest covering drawing, else white."""
    best_area, best_color = 0, (255, 255, 255)
    for d in drawings:
        if d["type"] not in ("f", "fs"):
            continue
        for item in d["items"]:
            if item[0] != "re":
                continue
            r = item[1]
            area = abs(r.width * r.height)
            if area > best_area and d.get("fill"):
                best_area, best_color = area, tuple(round(x * 255) for x in d["fill"])
    return best_color


def _has_darker_rect_behind(bbox: fitz.Rect, span_rgb, drawings: list) -> bool:
    """True if a filled rect behind the text bbox is darker than the span color.

    Legit design (white text on a dark sidebar) draws a dark rect first;
    hidden text (white on white) has none.
    """
    lum = 0.299 * span_rgb[0] + 0.587 * span_rgb[1] + 0.114 * span_rgb[2]

    def rect_lum(fill):
        f = tuple(round(x * 255) for x in fill)
        return 0.299 * f[0] + 0.587 * f[1] + 0.114 * f[2]

    for d in drawings:
        if d["type"] not in ("f", "fs") or not d.get("fill"):
            continue
        if rect_lum(d["fill"]) >= lum:  # must be darker than the text
            continue
        for item in d["items"]:
            if item[0] == "re" and fitz.Rect(item[1]).contains(bbox):
                return True
            if item[0] in ("qu",) and fitz.Rect(item[1]).contains(bbox):
                return True
    return False


def check(doc: fitz.Document, full_text: str) -> List[Threat]:
    threats: List[Threat] = []
    tid = 0
    for pno, page in enumerate(doc):
        drawings = page.get_drawings()
        bg = _page_background_color(page, drawings)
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
                    size = span.get("size", 12)
                    color = _int_to_rgb(span.get("color", 0))
                    rect = fitz.Rect(span["bbox"])
                    found = page_text.find(text, cursor)
                    lo = offset + (found if found >= 0 else 0)
                    if found >= 0:
                        cursor = found + len(text)
                    snippet = text[:60]

                    if size <= 2.0:
                        tid += 1
                        threats.append(Threat(
                            id=f"ht-tiny-{pno}-{tid}", type="hidden_text",
                            severity=SEV["tiny"],
                            message=f"Text rendered at {size:.1f}pt (invisible at normal zoom).",
                            snippet=snippet,
                            bbox=BBox(x0=rect.x0, y0=rect.y0, x1=rect.x1, y1=rect.y1, page=pno),
                            offsets=(lo, lo + len(text)), page=pno))
                        continue

                    if max(abs(color[i] - bg[i]) for i in range(3)) <= 8:
                        if not _has_darker_rect_behind(rect, color, drawings):
                            tid += 1
                            threats.append(Threat(
                                id=f"ht-bg-{pno}-{tid}", type="hidden_text",
                                severity=SEV["bg_color"],
                                message=f"Text color {color} matches page background {bg} with no contrasting rect behind it.",
                                snippet=snippet,
                                bbox=BBox(x0=rect.x0, y0=rect.y0, x1=rect.x1, y1=rect.y1, page=pno),
                                offsets=(lo, lo + len(text)), page=pno))
    return threats

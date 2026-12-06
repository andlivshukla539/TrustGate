"""One canonical text representation for the whole gate.

Why this module exists
----------------------
The previous gate built its text once with ``"\\n".join(page.get_text())`` but
computed per-check character offsets with
``sum(len(doc[i].get_text()) for i in range(pno))``. Those two bases disagree by
one character per page boundary, so on any multi-page resume a redaction could
land one character to the left of the payload — and when ``str.find`` failed
(whitespace-normalised spans) it silently anchored the threat at the page start.

Here the text is *constructed from the spans themselves*, so every span knows
its exact ``[start, end)`` range by construction. There is no search, no drift,
and no silent fallback. A second, normalised copy (NFKC + confusable folding +
zero-width removal + whitespace collapsing) carries a map back to the original
indices, so regex checks can match through obfuscation without losing the
ability to redact precisely.
"""
from __future__ import annotations

import unicodedata
from dataclasses import dataclass, field
from typing import List, Optional, Tuple

import fitz

from .unicode_data import CONFUSABLES, ZERO_WIDTH

BBoxT = Tuple[float, float, float, float]
RGB = Tuple[int, int, int]


@dataclass(slots=True)
class Span:
    """A single PyMuPDF text span, with its exact range in ``DocumentText.text``."""

    text: str
    page: int
    start: int
    end: int
    bbox: BBoxT
    size: float
    color: RGB
    font: str
    # Fill/stroke opacity from the page's transparency group (ExtGState /ca).
    # ``get_text("dict")`` does not expose it, so a span drawn at 1% opacity
    # looks identical to an opaque one there; ``get_texttrace()`` does, and
    # without it a readable-size invisible payload would pass the gate.
    opacity: float = 1.0

    def rect(self) -> fitz.Rect:
        return fitz.Rect(self.bbox)


@dataclass(slots=True)
class PageInfo:
    index: int
    rect: Tuple[float, float]                      # (width, height) in points
    mediabox: Tuple[float, float, float, float]
    drawings: List[dict]
    background: RGB
    text_start: int
    text_end: int


@dataclass(slots=True)
class DocumentText:
    text: str
    pages: List[PageInfo]
    spans: List[Span]
    normalized: str
    norm_map: List[int]
    doc: Optional[object] = field(default=None, repr=False, compare=False)

    def to_original(self, nstart: int, nend: int) -> Optional[Tuple[int, int]]:
        """Map a range in ``normalized`` back to ``[start, end)`` in ``text``."""
        if nstart < 0 or nend <= nstart or nstart >= len(self.norm_map):
            return None
        nend = min(nend, len(self.norm_map))
        return self.norm_map[nstart], self.norm_map[nend - 1] + 1

    def snippet(self, start: int, end: int, pad: int = 30) -> str:
        lo = max(0, start - pad)
        hi = min(len(self.text), end + pad)
        return " ".join(self.text[lo:hi].split())


def _rgb(color: int) -> RGB:
    return ((color >> 16) & 255, (color >> 8) & 255, color & 255)


def _page_background(drawings: List[dict], page_area: float) -> RGB:
    """Fill colour of the largest rectangle covering most of the page, else white."""
    best_area, best = 0.0, (255, 255, 255)
    for drawing in drawings:
        if drawing.get("type") not in ("f", "fs"):
            continue
        fill = drawing.get("fill")
        if not fill:
            continue
        for item in drawing.get("items", []):
            if item and item[0] == "re":
                rect = fitz.Rect(item[1])
                area = abs(rect.width * rect.height)
                if area > best_area:
                    best_area = area
                    best = tuple(round(c * 255) for c in fill)
    if page_area <= 0 or best_area < page_area * 0.5:
        return (255, 255, 255)
    return best  # type: ignore[return-value]


def _normalize(text: str) -> Tuple[str, List[int]]:
    """Fold text for matching while keeping a map back to original indices."""
    out: List[str] = []
    index: List[int] = []
    for i, ch in enumerate(text):
        if ch in ZERO_WIDTH:
            continue
        mapped = CONFUSABLES.get(ch)
        if mapped is None:
            mapped = unicodedata.normalize("NFKC", ch)
        for c in mapped:
            if c.isspace():
                if out and out[-1] == " ":
                    continue
                out.append(" ")
                index.append(i)
                continue
            if not unicodedata.category(c).startswith("C"):
                out.append(c)
                index.append(i)
    return "".join(out), index


def _page_opacities(page: "fitz.Page") -> dict:
    """Map span text to its lowest opacity on ``page``.

    Trace entries carry the actual transparency used to paint the glyphs; a
    value below zero means the MuPDF build could not determine it, so it is
    treated as opaque rather than guessed. Pairing by text (not bbox, which
    differs between the dict and trace APIs) is enough: when the same string
    appears more than once, the most transparent occurrence wins, and the
    render check still decides whether that span is truly invisible.
    """
    try:
        trace = page.get_texttrace()
    except Exception:
        return {}
    out: dict = {}
    for entry in trace:
        # PyMuPDF reports each char as (unicode, glyph id, origin, bbox); a
        # dict is accepted too so both documented shapes work.
        parts: List[str] = []
        for char in entry.get("chars") or ():
            if isinstance(char, dict):
                parts.append(str(char.get("c", "")))
            else:
                code = char[0]
                parts.append(chr(code) if isinstance(code, int) else str(code))
        text = "".join(parts)
        if not text:
            continue
        opacity = float(entry.get("opacity", 1.0))
        if opacity < 0:
            opacity = 1.0
        if text not in out or opacity < out[text]:
            out[text] = opacity
    return out


def build_document_text(doc: "fitz.Document", with_drawings: bool = True) -> DocumentText:
    """Walk the document once and build the canonical text plus span index."""
    chunks: List[str] = []
    spans: List[Span] = []
    pages: List[PageInfo] = []
    length = 0

    for pno, page in enumerate(doc):
        drawings: List[dict] = page.get_drawings() if with_drawings else []
        opacities = _page_opacities(page) if with_drawings else {}
        page_rect = page.rect
        mediabox = page.mediabox
        text_start = length

        if pno:
            # One newline between pages, mirrored inside the offset arithmetic.
            chunks.append("\n")
            length += 1

        first_block = True
        for block in page.get_text("dict").get("blocks", []):
            if block.get("type") != 0:
                continue
            if not first_block:
                chunks.append("\n")
                length += 1
            first_block = False
            for line_index, line in enumerate(block.get("lines", [])):
                if line_index:
                    chunks.append("\n")
                    length += 1
                for raw_span in line.get("spans", []):
                    chunk = raw_span.get("text", "")
                    if not chunk:
                        continue
                    start = length
                    chunks.append(chunk)
                    length += len(chunk)
                    spans.append(Span(
                        text=chunk,
                        page=pno,
                        start=start,
                        end=length,
                        bbox=tuple(fitz.Rect(raw_span["bbox"])),  # type: ignore[arg-type]
                        size=float(raw_span.get("size", 0.0) or 0.0),
                        color=_rgb(int(raw_span.get("color", 0) or 0)),
                        font=str(raw_span.get("font", "")),
                        opacity=opacities.get(chunk, 1.0),
                    ))

        pages.append(PageInfo(
            index=pno,
            rect=(float(page_rect.width), float(page_rect.height)),
            mediabox=(float(mediabox.x0), float(mediabox.y0),
                      float(mediabox.x1), float(mediabox.y1)),
            drawings=drawings,
            background=_page_background(
                drawings, abs(page_rect.width * page_rect.height)),
            text_start=text_start,
            text_end=length,
        ))

    text = "".join(chunks)
    normalized, norm_map = _normalize(text)
    return DocumentText(text=text, pages=pages, spans=spans,
                        normalized=normalized, norm_map=norm_map, doc=doc)


def build_plain_text(text: str) -> DocumentText:
    """A document-less model for plain text input (``/gate/text``, ``/score``)."""
    normalized, norm_map = _normalize(text)
    return DocumentText(text=text, pages=[], spans=[], normalized=normalized,
                        norm_map=norm_map, doc=None)

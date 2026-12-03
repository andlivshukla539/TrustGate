"""Rendered-pixel visibility test.

Geometry alone cannot answer "can a human see this span?". Whether a white span
sits on a dark sidebar or a black span sits under a white rectangle is decided
by z-order, which ``get_drawings()`` does not expose. Rendering the span's own
rectangle does answer it: if every pixel there matches the page background, the
text is invisible no matter how it was hidden.

Only spans already suspected (colour equals the background) or covered by a
filled rectangle reach this code, so a clean resume renders nothing.
"""
from __future__ import annotations

from typing import Tuple

import fitz

RGB = Tuple[int, int, int]

MAX_SAMPLES = 40_000


def region_is_blank(page: "fitz.Page", rect: "fitz.Rect", background: RGB,
                    zoom: float = 2.0, tolerance: int = 10) -> bool:
    """True when ``rect`` renders as uniform background (i.e. nothing is visible)."""
    clip = fitz.Rect(rect) & page.rect
    if clip.is_empty or clip.width <= 0 or clip.height <= 0:
        return True  # nothing of the span is on the page
    try:
        pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), clip=clip, alpha=False)
    except Exception:
        return False  # if we cannot render, do not claim invisibility
    if pix.width <= 0 or pix.height <= 0 or not pix.samples:
        return True

    samples = pix.samples
    components = pix.n
    stride = pix.stride
    total = pix.width * pix.height
    step = max(1, total // MAX_SAMPLES)

    for y in range(0, pix.height, step):
        row_start = y * stride
        for x in range(0, pix.width, step):
            offset = row_start + x * components
            if offset + 2 >= len(samples):
                continue
            if (abs(samples[offset] - background[0]) > tolerance
                    or abs(samples[offset + 1] - background[1]) > tolerance
                    or abs(samples[offset + 2] - background[2]) > tolerance):
                return False
    return True

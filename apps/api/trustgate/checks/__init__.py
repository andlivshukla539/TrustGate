"""Deterministic checks. Each is a pure function ``check(ctx) -> list[Threat]``.

Every check receives the same :class:`textmodel.DocumentText`, so all offsets
share one base and no check has to re-extract or re-search the document.
"""
from __future__ import annotations

from . import hidden_text, homoglyph, injection, metadata, offpage, zero_width

ALL_CHECKS = (
    hidden_text.check,
    zero_width.check,
    offpage.check,
    homoglyph.check,
    injection.check,
    metadata.check,
)

# Checks that need only text (no PDF layout), used by /gate/text and /score.
TEXT_CHECKS = (
    zero_width.check,
    homoglyph.check,
    injection.check,
)

__all__ = ["ALL_CHECKS", "TEXT_CHECKS"]

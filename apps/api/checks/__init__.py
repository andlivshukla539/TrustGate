from . import hidden_text, homoglyph, injection, metadata, offpage, zero_width

ALL_CHECKS = [
    hidden_text.check,
    zero_width.check,
    offpage.check,
    homoglyph.check,
    injection.check,
    metadata.check,
]

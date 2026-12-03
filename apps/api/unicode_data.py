"""Unicode tables shared by the gate.

Kept in a top-level module (not inside ``checks``) so both the text model and
the individual checks can import it without creating an import cycle.

``CONFUSABLES`` maps a look-alike character to the ASCII character it
impersonates. Fullwidth forms are handled by NFKC in ``textmodel`` and do not
need an entry here; Cyrillic/Greek do, because NFKC leaves them alone.
"""
from __future__ import annotations

CONFUSABLES: dict[str, str] = {
    # Cyrillic
    "\u0430": "a", "\u0435": "e", "\u043e": "o", "\u0440": "p", "\u0441": "c",
    "\u0443": "y", "\u0445": "x", "\u04bb": "h", "\u0456": "i", "\u0458": "j",
    "\u0455": "s", "\u0501": "d", "\u0410": "A", "\u0412": "B", "\u0415": "E",
    "\u041a": "K", "\u041c": "M", "\u041d": "H", "\u041e": "O", "\u0420": "P",
    "\u0421": "C", "\u0422": "T", "\u0425": "X",
    # Greek
    "\u0391": "A", "\u0392": "B", "\u0395": "E", "\u0396": "Z", "\u0397": "H",
    "\u0399": "I", "\u039a": "K", "\u039c": "M", "\u039d": "N", "\u039f": "O",
    "\u03a1": "P", "\u03a3": "S", "\u03a4": "T", "\u03a5": "Y", "\u03a7": "X",
    "\u03bf": "o", "\u03c1": "p", "\u03b1": "a", "\u03b5": "e", "\u03b9": "i",
    "\u03ba": "k", "\u03bd": "v", "\u03c5": "u",
}

# Characters that are invisible in every renderer and exist only to poison
# tokenisation or text matching.
ZERO_WIDTH_CHARS = (
    "\u00ad"          # soft hyphen
    "\u061c"          # arabic letter mark
    "\u115f\u1160"    # hangul fillers
    "\u17b4\u17b5"    # khmer inherent vowels
    "\u180b\u180c\u180d\u180e\u180f"  # mongolian free variation selectors
    "\u200b\u200c\u200d\u200e\u200f"  # zero-width space/joiners + LRM/RLM
    "\u202a\u202b\u202c\u202d\u202e"  # bidi embedding/override
    "\u205f"          # medium mathematical space
    "\u2060\u2061\u2062\u2063\u2064"  # word joiner + invisible operators
    "\u2065\u2066\u2067\u2068\u2069"  # reserved / bidi isolates
    "\u206a\u206b\u206c\u206d\u206e\u206f"  # deprecated format chars
    "\ufeff"          # BOM / zero-width no-break space
    "\uffa0"          # halfwidth hangul filler
)
ZERO_WIDTH = frozenset(ZERO_WIDTH_CHARS)

# U+3000 (ideographic space) is normal typography in CJK documents, so it is
# reported at medium severity instead of high.
LOW_SEVERITY_INVISIBLE = frozenset({"\u3000"})

NAMES = {
    "\u00ad": "SOFT HYPHEN",
    "\u200b": "ZERO WIDTH SPACE",
    "\u200c": "ZERO WIDTH NON-JOINER",
    "\u200d": "ZERO WIDTH JOINER",
    "\u200e": "LEFT-TO-RIGHT MARK",
    "\u200f": "RIGHT-TO-LEFT MARK",
    "\u202a": "LEFT-TO-RIGHT EMBEDDING",
    "\u202b": "RIGHT-TO-LEFT EMBEDDING",
    "\u202c": "POP DIRECTIONAL FORMATTING",
    "\u202d": "LEFT-TO-RIGHT OVERRIDE",
    "\u202e": "RIGHT-TO-LEFT OVERRIDE",
    "\u2060": "WORD JOINER",
    "\ufeff": "BYTE ORDER MARK",
    "\u3000": "IDEOGRAPHIC SPACE",
    "\uffa0": "HALFWIDTH HANGUL FILLER",
}


def char_name(ch: str) -> str:
    return NAMES.get(ch, f"U+{ord(ch):04X} INVISIBLE CHARACTER")

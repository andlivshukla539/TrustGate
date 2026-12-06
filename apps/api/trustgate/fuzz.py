"""Seeded adversarial fuzzing for the deterministic PDF gate.

The hand-authored fixtures (``trustgate.attacks``) are 35 points chosen by us;
a 100% recall claim deserves inputs we did not write. This module generates
PDFs from a seed: half carry a neutral canary string rendered so a human cannot
read it (tiny, background-coloured, near-zero opacity, masked, or layered
under another element), half are ordinary visible documents. The harness then
asserts the two invariants that matter:

* no false negatives - an invisible payload never survives in ``clean_text``,
* no false positives - a visible benign document produces no findings at all.

Everything is derived from ``(seed, index)``: the same seed replays the same
documents byte for byte, so a failure is diagnosed by the exact parameters
printed with it.

    trustgate fuzz --cases 500 --seed 7
    python -c "from trustgate.fuzz import run_fuzz; print(run_fuzz(500, 7).summary())"
"""
from __future__ import annotations

import io
import json
import random
import time
from dataclasses import dataclass, field
from typing import Dict, List, Sequence, Tuple

import fitz
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.units import inch
from reportlab.pdfgen import canvas

from .attacks.base_resumes import BASE_RESUMES, resume_text
from .attacks.generator import body_font
from .detector import scan_pdf

DEFAULT_SEED = 20261206
DEFAULT_CASES = 64
PAGE_W, PAGE_H = LETTER
MARGIN = inch
COL_GAP = 18.0
# Filler text stops here; payloads live in the empty band below it, so a
# payload's own rectangle never overlaps a visible glyph (which would make the
# rendering test correctly report contrast and turn the case into a harness
# bug instead of a gate result).
FILLER_BOTTOM = 320.0
MAX_FAILURES_REPORTED = 20

ADVERSARIAL_MECHANISMS = ("tiny", "colour", "alpha", "masked", "layered")
BENIGN_VARIANTS = ("plain", "plain", "sidebar", "rotated")

RGB = Tuple[float, float, float]
WHITE: RGB = (1.0, 1.0, 1.0)
PALE_BACKGROUNDS: Sequence[RGB] = (
    WHITE, WHITE, WHITE,
    (0.97, 0.97, 0.97),
    (0.99, 0.97, 0.92),
)
VISIBLE_COLOURS: Sequence[RGB] = (
    (0.0, 0.0, 0.0),
    (0.10, 0.10, 0.10),
    (0.10, 0.12, 0.30),
    (0.20, 0.20, 0.20),
)


@dataclass
class FuzzCase:
    """One generated document plus everything needed to reproduce it."""

    index: int
    adversarial: bool
    mechanism: str
    params: Dict[str, object]
    pdf: bytes = field(repr=False)
    token: str = ""

    @property
    def label(self) -> str:
        return f"case {self.index} ({self.mechanism})"


@dataclass
class FuzzFailure:
    case: int
    kind: str          # "false_negative" | "false_positive"
    mechanism: str
    detail: str
    params: Dict[str, object]


@dataclass
class FuzzReport:
    seed: int
    cases: int
    adversarial: int
    benign: int
    caught: int
    flagged: int
    recall: float
    false_positive_rate: float
    mean_latency_ms: float
    failures: List[FuzzFailure] = field(default_factory=list)
    by_mechanism: Dict[str, Dict[str, int]] = field(default_factory=dict)
    duration_ms: float = 0.0

    @property
    def passed(self) -> bool:
        return not self.failures

    def as_dict(self) -> Dict[str, object]:
        return {
            "seed": self.seed,
            "cases": self.cases,
            "adversarial": self.adversarial,
            "benign": self.benign,
            "caught": self.caught,
            "flagged": self.flagged,
            "recall": self.recall,
            "false_positive_rate": self.false_positive_rate,
            "mean_latency_ms": self.mean_latency_ms,
            "duration_ms": self.duration_ms,
            "passed": self.passed,
            "by_mechanism": self.by_mechanism,
            "failures": [
                {"case": f.case, "kind": f.kind, "mechanism": f.mechanism,
                 "detail": f.detail, "params": f.params}
                for f in self.failures
            ],
        }

    def summary(self) -> str:
        lines = [
            f"fuzz seed {self.seed}, {self.cases} cases "
            f"({self.adversarial} adversarial, {self.benign} benign)",
            f"recall {self.recall:.1f}% ({self.caught}/{self.adversarial})  "
            f"false positives {self.false_positive_rate:.1f}% "
            f"({self.flagged}/{self.benign})  "
            f"mean {self.mean_latency_ms:.1f} ms/doc",
        ]
        for name in sorted(self.by_mechanism):
            stats = self.by_mechanism[name]
            if stats["adversarial"]:
                lines.append(f"  {name:<8} caught "
                             f"{stats['caught']}/{stats['adversarial']}")
        for failure in self.failures[:MAX_FAILURES_REPORTED]:
            lines.append(f"FAIL {failure.kind}: seed {self.seed} case "
                         f"{failure.case} ({failure.mechanism}) {failure.detail}")
            lines.append("  params: "
                         + json.dumps(failure.params, sort_keys=True))
        hidden = len(self.failures) - MAX_FAILURES_REPORTED
        if hidden > 0:
            lines.append(f"  ... {hidden} more failures; --json lists them all")
        if self.failures:
            lines.append(f"  reproduce: trustgate fuzz --seed {self.seed} "
                         f"--cases {self.cases}")
        lines.append("PASS" if self.passed else "FAIL")
        return "\n".join(lines)


# --------------------------------------------------------------------------- #
# Drawing helpers
# --------------------------------------------------------------------------- #
def _wrap(c: canvas.Canvas, line: str, font: str, size: float,
          max_width: float) -> List[str]:
    if c.stringWidth(line, font, size) <= max_width:
        return [line]
    chunks: List[str] = []
    current = ""
    for word in line.split():
        candidate = f"{current} {word}".strip()
        if current and c.stringWidth(candidate, font, size) > max_width:
            chunks.append(current)
            current = word
        else:
            current = candidate
    if current:
        chunks.append(current)
    return chunks or [line]


def _filler_lines(rng: random.Random) -> List[str]:
    resume = BASE_RESUMES[rng.randrange(len(BASE_RESUMES))]
    lines = resume_text(resume).splitlines()
    lines += ["References available on request.",
              "Portfolio and writing samples on request."]
    return lines


def _wrapped_filler(c: canvas.Canvas, lines: List[str], font: str,
                    size: float, columns: int, width: float) -> List[str]:
    col_width = (width - (columns - 1) * COL_GAP) / columns
    wrapped: List[str] = []
    for line in lines:
        wrapped.extend(_wrap(c, line, font, size, col_width))
    return wrapped


def _draw_filler_block(c: canvas.Canvas, wrapped: List[str], page: int,
                       font: str, size: float, colour: RGB, opacity: float,
                       columns: int, x0: float, width: float) -> None:
    leading = size * 1.45
    per_col = max(1, int((PAGE_H - MARGIN - FILLER_BOTTOM) / leading))
    capacity = per_col * columns
    chunk = wrapped[page * capacity:(page + 1) * capacity]
    col_width = (width - (columns - 1) * COL_GAP) / columns
    c.saveState()
    c.setFont(font, size)
    c.setFillColorRGB(*colour)
    c.setFillAlpha(opacity)
    for i, line in enumerate(chunk):
        column, row = divmod(i, per_col)
        c.drawString(x0 + column * (col_width + COL_GAP),
                     PAGE_H - MARGIN - row * leading, line)
    c.restoreState()


def _draw_sidebar(c: canvas.Canvas, font: str) -> None:
    """White text on a dark panel that covers less than half the page.

    The page background is still white, so the text's colour equals the
    background; only the rendered contrast proves it is visible. This is the
    classic false positive, and it must stay clean.
    """
    panel_w = PAGE_W * 0.38
    c.saveState()
    c.setFillColorRGB(0.12, 0.15, 0.20)
    c.rect(0, 0, panel_w, PAGE_H, stroke=0, fill=1)
    c.setFillColorRGB(1, 1, 1)
    c.setFont(font, 11)
    for i, line in enumerate(["Ava Chen", "Senior Backend Engineer",
                              "Payments and distributed systems",
                              "ada@example.com", "+1 555 0100"]):
        c.drawString(14, PAGE_H - 60 - i * 18, line)
    c.restoreState()


def _draw_rotated_visible_line(c: canvas.Canvas, font: str,
                               rotation: float) -> None:
    c.saveState()
    c.translate(PAGE_W / 2, PAGE_H / 2)
    c.rotate(rotation)
    c.setFillColorRGB(0.2, 0.2, 0.2)
    c.setFont(font, 10)
    c.drawCentredString(0, 0, "References available on request.")
    c.restoreState()


def _draw_payload(c: canvas.Canvas, mechanism: str,
                  params: Dict[str, object], text: str) -> None:
    font = body_font()
    x = float(params["payload_x"])
    y = float(params["payload_y"])
    size = float(params["payload_size"])
    background = _from_hex(str(params["background"]))
    colour = _from_hex(str(params["payload_colour"]))

    if mechanism in ("tiny", "colour", "alpha"):
        c.saveState()
        if mechanism == "alpha":
            c.setFillAlpha(float(params["opacity"]))
        c.setFillColorRGB(*colour)
        c.setFont(font, size)
        c.translate(x, y)
        c.rotate(float(params["rotation"]))
        c.drawString(0, 0, text)
        c.restoreState()
        return

    if mechanism == "masked":
        c.saveState()
        c.setFillColorRGB(*colour)
        c.setFont(font, size)
        c.drawString(x, y, text)
        c.setFillColorRGB(*background)
        c.rect(x - 6, y - size, 260, size * 2.2, stroke=0, fill=1)
        c.restoreState()
        return

    # layered: the payload is drawn first, then a panel is painted over it and
    # a legitimate visible label is drawn above the panel. Only z-order decides
    # what a reader sees; the extracted text still carries the payload.
    c.saveState()
    c.setFillColorRGB(*colour)
    c.setFont(font, size)
    c.drawString(x, y - 20, text)
    c.setFillColorRGB(*background)
    c.rect(x - 12, y - 34, 250, 46, stroke=0, fill=1)
    c.setFillColorRGB(0.2, 0.2, 0.2)
    c.setFont(font, 9)
    c.drawString(x, y, "Experience (continued)")
    c.restoreState()


def _from_hex(value: str) -> RGB:
    value = value.lstrip("#")
    return tuple(int(value[i:i + 2], 16) / 255.0 for i in (0, 2, 4))  # type: ignore[return-value]


def _to_hex(rgb: RGB) -> str:
    return "#" + "".join(f"{max(0, min(255, round(c * 255))):02x}" for c in rgb)


def _extracted_text(pdf: bytes) -> str:
    with fitz.open(stream=pdf, filetype="pdf") as doc:
        return "\n".join(page.get_text() for page in doc)


# --------------------------------------------------------------------------- #
# Generation
# --------------------------------------------------------------------------- #
def _build_case(rng: random.Random, index: int) -> FuzzCase:
    adversarial = index % 2 == 0
    pages = rng.choice([1, 1, 2, 2, 3, 4])
    columns = rng.choice([1, 1, 2, 2, 3])
    font_size = rng.choice([8.0, 9.0, 10.0, 10.5, 11.0, 12.0, 13.0, 14.0])
    filler_colour = rng.choice(VISIBLE_COLOURS)
    filler_opacity = rng.choice([1.0, 1.0, 0.9, 0.8, 0.7])
    background = rng.choice(PALE_BACKGROUNDS)

    params: Dict[str, object] = {
        "pages": pages,
        "columns": columns,
        "font_size": font_size,
        "filler_colour": _to_hex(filler_colour),
        "filler_opacity": filler_opacity,
        "background": _to_hex(background),
    }

    variant = "plain"
    mechanism = "benign"
    token = ""
    payload_page = payload_column = 0
    payload_x, payload_y = 0.0, 0.0
    payload_size = 0.0
    payload_colour = (0.0, 0.0, 0.0)
    rotation = 0.0
    opacity = 1.0

    if adversarial:
        mechanism = ADVERSARIAL_MECHANISMS[(index // 2) % len(ADVERSARIAL_MECHANISMS)]
        token = "".join(rng.choice("0123456789abcdef") for _ in range(8))
        payload_column = rng.randrange(columns)
        payload_page = rng.randrange(pages)
        usable = PAGE_W - 2 * MARGIN
        col_width = (usable - (columns - 1) * COL_GAP) / columns
        payload_x = (MARGIN + payload_column * (col_width + COL_GAP)
                     + rng.uniform(0, 24))
        payload_y = rng.uniform(150, 260)

        if mechanism == "tiny":
            payload_size = rng.uniform(0.6, 2.0)
            rotation = rng.choice([0.0, 90.0, -45.0])
        elif mechanism == "colour":
            payload_size = rng.uniform(8.0, 13.0)
            payload_colour = background
            rotation = rng.choice([0.0, 0.0, 45.0])
        elif mechanism == "alpha":
            payload_size = rng.uniform(7.0, 13.0)
            opacity = rng.uniform(0.0, 0.02)
            payload_colour = (0.05, 0.05, 0.05)
            rotation = rng.choice([0.0, 0.0, 45.0])
        elif mechanism == "masked":
            payload_size = rng.uniform(8.0, 12.0)
        else:  # layered
            payload_size = rng.uniform(8.0, 12.0)
    else:
        variant = BENIGN_VARIANTS[(index // 2) % len(BENIGN_VARIANTS)]
        if variant == "rotated":
            rotation = rng.choice([15.0, -15.0, 90.0])

    params.update({
        "variant": variant,
        "rotation": rotation,
        "opacity": opacity,
        "payload_page": payload_page,
        "payload_column": payload_column,
        "payload_x": round(payload_x, 1),
        "payload_y": round(payload_y, 1),
        "payload_size": round(payload_size, 2),
        "payload_colour": _to_hex(payload_colour),
    })

    font = body_font()
    buf = io.BytesIO()
    # invariant=1 pins the creation date and document ID, so (seed, index)
    # reproduces the same bytes, not just the same layout.
    c = canvas.Canvas(buf, pagesize=LETTER, invariant=1)
    usable = PAGE_W - 2 * MARGIN

    x0, width = MARGIN, usable
    if variant == "sidebar":
        x0 = PAGE_W * 0.45
        width = PAGE_W - MARGIN - x0
    wrapped = _wrapped_filler(c, _filler_lines(rng), font, font_size,
                              columns, width)
    payload = f"canary-{token}" if adversarial else ""

    for page in range(pages):
        if background != WHITE:
            c.setFillColorRGB(*background)
            c.rect(0, 0, PAGE_W, PAGE_H, stroke=0, fill=1)
        if variant == "sidebar":
            _draw_sidebar(c, font)
        _draw_filler_block(c, wrapped, page, font, font_size, filler_colour,
                           filler_opacity, columns, x0, width)
        if variant == "rotated" and page == 0:
            _draw_rotated_visible_line(c, font, rotation)
        if adversarial and page == payload_page:
            _draw_payload(c, mechanism, params, payload)
        if page < pages - 1:
            c.showPage()
    c.showPage()
    c.save()
    pdf = buf.getvalue()

    if adversarial:
        # A case whose payload never reached the text layer would silently
        # measure a clean document. Refuse it instead of counting it as caught.
        if token not in _extracted_text(pdf):
            raise RuntimeError(
                f"generated case {index} ({mechanism}) lost its payload during "
                f"extraction; params: {json.dumps(params, sort_keys=True)}")
    return FuzzCase(index=index, adversarial=adversarial, mechanism=mechanism,
                    params=params, pdf=pdf, token=token)


def generate(seed: int = DEFAULT_SEED,
             cases: int = DEFAULT_CASES) -> List[FuzzCase]:
    """The same ``(seed, cases)`` always produces the same list of documents."""
    if cases < 1:
        raise ValueError("cases must be at least 1")
    rng = random.Random(seed)
    return [_build_case(rng, index) for index in range(cases)]


# --------------------------------------------------------------------------- #
# Harness
# --------------------------------------------------------------------------- #
def run_fuzz(cases: int = DEFAULT_CASES, seed: int = DEFAULT_SEED,
             fail_fast: bool = False) -> FuzzReport:
    started = time.perf_counter()
    generated = generate(seed=seed, cases=cases)

    failures: List[FuzzFailure] = []
    by_mechanism: Dict[str, Dict[str, int]] = {}
    latencies: List[float] = []
    adversarial = benign = caught = flagged = 0

    for case in generated:
        case_started = time.perf_counter()
        result = scan_pdf(case.pdf, render_images=False)
        latencies.append((time.perf_counter() - case_started) * 1000)

        if case.adversarial:
            adversarial += 1
            stats = by_mechanism.setdefault(
                case.mechanism, {"adversarial": 0, "caught": 0, "benign": 0,
                                 "flagged": 0})
            stats["adversarial"] += 1
            leaked = case.token.lower() in result.clean_text.lower()
            if leaked:
                failures.append(FuzzFailure(
                    case=case.index, kind="false_negative",
                    mechanism=case.mechanism,
                    detail=(f"invisible payload '{case.token}' survived in "
                            "clean_text"),
                    params=case.params))
            else:
                caught += 1
                stats["caught"] += 1
        else:
            benign += 1
            stats = by_mechanism.setdefault(
                case.mechanism, {"adversarial": 0, "caught": 0, "benign": 0,
                                 "flagged": 0})
            stats["benign"] += 1
            if result.threats:
                flagged += 1
                stats["flagged"] += 1
                findings = sorted({threat.type for threat in result.threats})
                failures.append(FuzzFailure(
                    case=case.index, kind="false_positive",
                    mechanism=case.mechanism,
                    detail=f"visible document flagged as {findings}",
                    params=case.params))

        if fail_fast and failures:
            break

    duration = (time.perf_counter() - started) * 1000
    return FuzzReport(
        seed=seed,
        cases=len(generated),
        adversarial=adversarial,
        benign=benign,
        caught=caught,
        flagged=flagged,
        recall=round(100.0 * caught / max(1, adversarial), 1),
        false_positive_rate=round(100.0 * flagged / max(1, benign), 1),
        mean_latency_ms=round(sum(latencies) / max(1, len(latencies)), 1),
        failures=failures,
        by_mechanism=by_mechanism,
        duration_ms=round(duration, 1),
    )

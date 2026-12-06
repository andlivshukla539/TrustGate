"""The ``trustgate`` command: gate PDFs and text from a shell or a CI job.

    trustgate scan resume.pdf                 # one summary line + findings
    trustgate scan inbound/ --json            # one JSON object per document
    trustgate scan inbound/ --fail-on high    # exit 1 when anything trips
    trustgate gate --text "..."               # print the sanitized text

Exit codes are the contract: 0 clean (or below the threshold), 1 at least one
document tripped, 2 an input could not be read or parsed. A pipeline can
quarantine uploads on code 1 without parsing any output.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Iterable, List, Optional, Sequence

from . import __version__, gate_pdf, gate_text
from .detector import NoTextLayerError
from .fuzz import DEFAULT_CASES, DEFAULT_SEED, run_fuzz
from .models import SanitizedResult

SEVERITY_RANK = {"low": 0, "medium": 1, "high": 2, "critical": 3}
EXIT_CLEAN, EXIT_FINDINGS, EXIT_ERROR = 0, 1, 2
MAX_LINES_PER_DOC = 4


def _expand(paths: Iterable[str]) -> List[Path]:
    """Files as given; a directory contributes its PDFs, recursively."""
    found: List[Path] = []
    for raw in paths:
        path = Path(raw)
        found.extend(sorted(p for p in path.rglob("*.pdf") if p.is_file())
                     if path.is_dir() else [path])
    return found


def _trips(result: SanitizedResult, threshold: str) -> bool:
    if threshold == "none":
        return False
    floor = SEVERITY_RANK[threshold]
    return any(SEVERITY_RANK.get(threat.severity, 0) >= floor
               for threat in result.threats)


def _counts(result: SanitizedResult) -> str:
    tally: dict[str, int] = {}
    for threat in result.threats:
        tally[threat.type] = tally.get(threat.type, 0) + 1
    return ", ".join(f"{name} {count}" for name, count in sorted(tally.items()))


def _report(filename: str, result: SanitizedResult, *, as_json: bool) -> None:
    if as_json:
        print(json.dumps({
            "filename": filename,
            "pages": result.pages,
            "verdict": result.verdict,
            "risk_score": result.risk_score,
            "threats": [threat.model_dump(exclude={"bbox"})
                        for threat in result.threats],
            "redactions": len(result.redactions),
        }))
        return
    findings = _counts(result) or "clean"
    print(f"{filename}  {result.pages}p  {result.verdict}  "
          f"risk {result.risk_score:g}  {findings}")
    for threat in result.threats[:MAX_LINES_PER_DOC]:
        print(f"  {threat.severity:<8} {threat.type:<10} p{threat.page + 1}  "
              f"{threat.message}")
    hidden = len(result.threats) - MAX_LINES_PER_DOC
    if hidden > 0:
        print(f"  ... {hidden} more; --json lists every finding")


def _scan(args: argparse.Namespace) -> int:
    status = EXIT_CLEAN
    documents = _expand(args.paths)
    if not documents:
        print("trustgate: no PDFs matched", file=sys.stderr)
        return EXIT_ERROR
    for path in documents:
        try:
            result = gate_pdf(path.read_bytes(), render_images=args.images)
        except FileNotFoundError:
            print(f"trustgate: no such file: {path}", file=sys.stderr)
            status = EXIT_ERROR
            continue
        except (NoTextLayerError, ValueError, OSError) as exc:
            print(f"trustgate: {path}: {exc}", file=sys.stderr)
            status = EXIT_ERROR
            continue
        _report(str(path), result, as_json=args.json)
        if _trips(result, args.fail_on):
            status = EXIT_FINDINGS if status == EXIT_CLEAN else status
    return status


def _gate(args: argparse.Namespace) -> int:
    if args.text is not None:
        text = args.text
    elif args.text_option is not None:
        text = args.text_option
    else:
        text = sys.stdin.read()
    if not text.strip():
        print("trustgate: empty input", file=sys.stderr)
        return EXIT_ERROR
    result = gate_text(text)
    if args.json:
        _report(args.filename, result, as_json=True)
    else:
        print(result.clean_text)
    return EXIT_FINDINGS if _trips(result, args.fail_on) else EXIT_CLEAN


def _fuzz(args: argparse.Namespace) -> int:
    try:
        report = run_fuzz(cases=args.cases, seed=args.seed,
                          fail_fast=args.fail_fast)
    except (RuntimeError, ValueError) as exc:
        print(f"trustgate: fuzz: {exc}", file=sys.stderr)
        return EXIT_ERROR
    if args.json:
        print(json.dumps(report.as_dict(), indent=2))
    else:
        print(report.summary())
    return EXIT_CLEAN if report.passed else EXIT_FINDINGS


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="trustgate",
        description="Deterministic gate for untrusted PDFs and text. "
                    "Runs before any model reads the document.")
    parser.add_argument("--version", action="version",
                        version=f"trustgate {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)

    scan = commands.add_parser("scan", help="gate PDF files or directories")
    scan.add_argument("paths", nargs="+", help="PDF files or directories of PDFs")
    scan.add_argument("--json", action="store_true",
                      help="one JSON object per document instead of a summary")
    scan.add_argument("--fail-on", choices=["none", *SEVERITY_RANK], default="high",
                      help="exit 1 at or above this severity (default: high)")
    scan.add_argument("--images", action="store_true",
                      help="also render page previews (slower, larger output)")
    scan.set_defaults(handler=_scan)

    gate = commands.add_parser("gate", help="gate plain text from an argument or stdin")
    gate.add_argument("text", nargs="?", help="text to gate; stdin when omitted")
    gate.add_argument("--text", dest="text_option", metavar="TEXT",
                      help="the same text, as a flag (clearer in scripts)")
    gate.add_argument("--filename", default="stdin.txt",
                      help="name reported in --json output")
    gate.add_argument("--json", action="store_true", help="full result as JSON")
    gate.add_argument("--fail-on", choices=["none", *SEVERITY_RANK], default="none",
                      help="exit 1 at or above this severity (default: none)")
    gate.set_defaults(handler=_gate)

    fuzz = commands.add_parser(
        "fuzz", help="generated adversarial sweep: invisible payloads vs visible documents")
    fuzz.add_argument("--cases", type=int, default=DEFAULT_CASES,
                      help=f"how many documents to generate (default: {DEFAULT_CASES})")
    fuzz.add_argument("--seed", type=int, default=DEFAULT_SEED,
                      help=f"generator seed; the same seed replays the same cases "
                           f"(default: {DEFAULT_SEED})")
    fuzz.add_argument("--json", action="store_true", help="full report as JSON")
    fuzz.add_argument("--fail-fast", action="store_true",
                      help="stop at the first violated invariant")
    fuzz.set_defaults(handler=_fuzz)
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    return args.handler(args)


if __name__ == "__main__":
    raise SystemExit(main())

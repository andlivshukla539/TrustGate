"""The TS contract is a hand-written mirror of ``models.py``; this keeps it honest.

`packages/shared-types/index.ts` is edited by hand, and the web app trusts it.
Renaming a Pydantic field without touching the mirror would silently break the
page, so every interface is compared field-for-field with its model here.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

import models

TS_PATH = Path(__file__).resolve().parents[3] / "packages" / "shared-types" / "index.ts"

INTERFACE_RE = re.compile(r"export interface (\w+)(?:\s+extends\s+(\w+))?\s*\{")
FIELD_RE = re.compile(r"^ {2}(\w+)\??\s*:", re.MULTILINE)


def _parse_interfaces(source: str) -> dict[str, tuple[str | None, set[str]]]:
    parsed: dict[str, tuple[str | None, set[str]]] = {}
    for match in INTERFACE_RE.finditer(source):
        name, parent = match.group(1), match.group(2)
        depth = 0
        body_start = source.index("{", match.start())
        for index in range(body_start, len(source)):
            char = source[index]
            if char == "{":
                depth += 1
            elif char == "}":
                depth -= 1
                if depth == 0:
                    body = source[body_start + 1:index]
                    parsed[name] = (parent, set(FIELD_RE.findall(body)))
                    break
    return parsed


def _declared_fields(parsed: dict[str, tuple[str | None, set[str]]], name: str) -> set[str]:
    fields: set[str] = set()
    cursor: str | None = name
    while cursor:
        parent, own = parsed[cursor]
        fields |= own
        cursor = parent
    return fields


def test_shared_types_match_the_pydantic_contract():
    source = TS_PATH.read_text(encoding="utf-8")
    parsed = _parse_interfaces(source)
    assert parsed, f"no interfaces parsed from {TS_PATH}"

    problems: list[str] = []
    for name, (parent, _) in parsed.items():
        model = getattr(models, name, None)
        if model is None or not hasattr(model, "model_fields"):
            problems.append(f"{name}: no Pydantic model")
            continue
        expected = set(model.model_fields)
        declared = _declared_fields(parsed, name)
        if declared != expected:
            missing = sorted(expected - declared)
            extra = sorted(declared - expected)
            problems.append(f"{name}: missing in TS {missing}, not in API {extra}")
    assert not problems, "\n".join(problems)


def test_every_response_model_is_exposed_to_the_web_app():
    source = TS_PATH.read_text(encoding="utf-8")
    parsed = _parse_interfaces(source)
    exposed = {name for name in parsed}
    # Response contracts the UI reads; a new one must not ship API-only.
    for name in ("ScanResponse", "ScoreResponse", "RankResponse", "DemoPool",
                 "BenchmarkEnvelope", "BenchmarkStatus", "DetectionSummary"):
        assert name in exposed, f"{name} is missing from the shared types"


def test_threat_taxonomy_type_is_exported():
    source = TS_PATH.read_text(encoding="utf-8")
    assert "export type ThreatTaxonomy" in source
    assert models.THREAT_TYPES, "the API taxonomy is empty"
    pytest.importorskip("fastapi")

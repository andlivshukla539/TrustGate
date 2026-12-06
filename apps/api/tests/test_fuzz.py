"""The fuzz harness: reproducibility, coverage, and both invariants."""
from __future__ import annotations

import hashlib
import json

import pytest

from trustgate import cli, fuzz
from trustgate.models import SanitizedResult, Threat


def _fingerprint(cases):
    return [(case.adversarial, case.mechanism,
             json.dumps(case.params, sort_keys=True),
             hashlib.sha256(case.pdf).hexdigest())
            for case in cases]


def test_default_sweep_has_full_recall_and_no_false_positives():
    report = fuzz.run_fuzz(cases=24)
    assert report.passed, report.summary()
    assert report.adversarial == 12 and report.benign == 12
    assert report.recall == 100.0
    assert report.false_positive_rate == 0.0
    assert report.caught == report.adversarial
    assert report.flagged == 0


def test_the_same_seed_replays_the_same_documents():
    first = _fingerprint(fuzz.generate(seed=11, cases=6))
    second = _fingerprint(fuzz.generate(seed=11, cases=6))
    assert first == second
    assert first != _fingerprint(fuzz.generate(seed=12, cases=6))


def test_every_mechanism_is_exercised():
    mechanisms = {case.mechanism for case in fuzz.generate(cases=32)
                  if case.adversarial}
    assert mechanisms == set(fuzz.ADVERSARIAL_MECHANISMS)


def test_generated_adversarial_payloads_reach_the_text_layer():
    for case in fuzz.generate(cases=16):
        if not case.adversarial:
            continue
        assert case.token in fuzz._extracted_text(case.pdf), case.params


def _fake_scan_leaking(monkeypatch):
    def scan(pdf, render_images=False):
        return SanitizedResult(clean_text=fuzz._extracted_text(pdf), pages=1)
    monkeypatch.setattr(fuzz, "scan_pdf", scan)


def _fake_scan_flagging_everything(monkeypatch):
    def scan(pdf, render_images=False):
        return SanitizedResult(
            clean_text="", pages=1,
            threats=[Threat(id="t", type="hidden_text", severity="high",
                            message="fake")])
    monkeypatch.setattr(fuzz, "scan_pdf", scan)


def test_a_missed_payload_is_reported_with_the_seed_and_parameters(monkeypatch):
    _fake_scan_leaking(monkeypatch)
    report = fuzz.run_fuzz(cases=6, seed=99)
    assert not report.passed
    assert report.recall < 100.0
    failure = report.failures[0]
    assert failure.kind == "false_negative"
    assert failure.case % 2 == 0  # adversarial indexes are even
    summary = report.summary()
    assert "seed 99" in summary
    assert f"case {failure.case}" in summary
    assert "params:" in summary
    assert "trustgate fuzz --seed 99 --cases 6" in summary


def test_a_visible_document_that_trips_a_check_is_a_false_positive(monkeypatch):
    _fake_scan_flagging_everything(monkeypatch)
    report = fuzz.run_fuzz(cases=6, seed=5)
    assert not report.passed
    assert report.false_positive_rate == 100.0
    assert {failure.kind for failure in report.failures} == {"false_positive"}
    assert all(failure.case % 2 == 1 for failure in report.failures)


def test_cli_fuzz_exits_zero_and_prints_the_counts(capsys):
    assert cli.main(["fuzz", "--cases", "8", "--seed", "3"]) == 0
    out = capsys.readouterr().out
    assert "recall 100.0% (4/4)" in out
    assert "PASS" in out


def test_cli_fuzz_exits_one_when_an_invariant_fails(monkeypatch, capsys):
    failing = fuzz.FuzzReport(
        seed=42, cases=2, adversarial=1, benign=1, caught=0, flagged=0,
        recall=0.0, false_positive_rate=0.0, mean_latency_ms=1.0,
        failures=[fuzz.FuzzFailure(case=0, kind="false_negative",
                                   mechanism="alpha", detail="payload survived",
                                   params={"opacity": 0.01})])
    monkeypatch.setattr(cli, "run_fuzz", lambda **kwargs: failing)
    assert cli.main(["fuzz"]) == 1
    out = capsys.readouterr().out
    assert "FAIL" in out and "seed 42" in out


def test_cli_fuzz_reports_a_generator_error_as_exit_two(monkeypatch, capsys):
    def boom(**kwargs):
        raise RuntimeError("payload lost")
    monkeypatch.setattr(cli, "run_fuzz", boom)
    assert cli.main(["fuzz", "--cases", "2"]) == 2
    assert "payload lost" in capsys.readouterr().err

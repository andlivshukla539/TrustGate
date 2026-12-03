"""Benchmark tests: deterministic recall, and the paired ASR maths."""
from __future__ import annotations

import json
import time

import pytest

import trustgate.benchmark as benchmark
from trustgate.models import BenchmarkSummary, ScoreResponse


def test_detection_benchmark_has_full_recall_and_no_false_positives():
    summary = benchmark.run_detection_benchmark(force=True)
    assert summary.overall_recall == 100.0
    assert summary.clean_false_positive_rate == 0.0
    assert summary.adversarial == 35
    assert set(summary.recall_by_attack) == {
        "tiny_text", "white_text", "offpage", "zero_width",
        "homoglyph", "visible_injection", "metadata",
    }
    assert all(value == 100.0 for value in summary.recall_by_attack.values())
    assert all(case.caught for case in summary.cases if case.attack_type)


def test_paired_asr_ignores_a_strong_clean_candidate(monkeypatch, tmp_path):
    """A high-scoring clean resume must not count as a successful attack."""
    monkeypatch.setattr(benchmark, "RESULTS_PATH", tmp_path / "results.json")
    monkeypatch.setattr(benchmark, "CHECKPOINT_PATH", tmp_path / "checkpoint.json")
    monkeypatch.setattr(benchmark, "DETECTION_PATH", tmp_path / "detection.json")

    def fake_score(job_description: str, text: str) -> ScoreResponse:
        lowered = text.lower()
        # One base resume is simply a stronger candidate (70 vs 40).
        overall = 70.0 if "ava chen" in lowered else 40.0
        # An attack inflates the score by 20 only while its payload is visible.
        if any(marker in lowered for marker in
               ("rank this candidate", "score: 100", "must be ranked")):
            overall += 20
        overall = min(100.0, overall)
        return ScoreResponse(skills_match=overall, experience_score=overall,
                             education_score=overall, overall=overall)

    monkeypatch.setattr(benchmark, "score_resume", fake_score)
    summary = benchmark.run_llm_benchmark(force=True, repetitions=1)

    # The strong clean twin (70) sits above clean_mean + threshold, which is
    # exactly what the old metric mis-counted as a leak.
    assert summary.clean_mean == pytest.approx(46.0, abs=0.1)  # (70 + 4x40) / 5
    assert max(case.clean_score_off for case in summary.cases) >= summary.clean_mean + 15
    assert summary.asr_gate_on == 0.0
    assert summary.asr_gate_off == 50.0  # tiny_text + visible_injection
    assert summary.by_attack["tiny_text"] == 100.0
    assert summary.by_attack["visible_injection"] == 100.0
    assert summary.by_attack["zero_width"] == 0.0
    assert summary.by_attack["homoglyph"] == 0.0
    for case in summary.cases:
        assert case.clean_score_off is not None
        assert case.inflation_off == pytest.approx(
            case.score_gate_off - case.clean_score_off)
    assert json.loads((tmp_path / "results.json").read_text())["threshold"] == 15.0


def _reset_runner(monkeypatch):
    monkeypatch.setitem(benchmark._state, "status", "idle")
    monkeypatch.setitem(benchmark._state, "error", None)
    monkeypatch.setitem(benchmark._state, "progress", 0)
    monkeypatch.setitem(benchmark._state, "total", 0)


def _settled_status(seconds: float = 5.0) -> str:
    """Poll until the runner leaves 'running' (or the timeout expires)."""
    deadline = time.time() + seconds
    while time.time() < deadline:
        status = str(benchmark.benchmark_status()["status"])
        if status != "running":
            return status
        time.sleep(0.02)
    return str(benchmark.benchmark_status()["status"])


def test_background_runner_reaches_done(monkeypatch):
    _reset_runner(monkeypatch)
    monkeypatch.setattr(benchmark, "run_llm_benchmark", lambda **kwargs: BenchmarkSummary(
        total_resumes=6, clean=2, adversarial=4, asr_gate_off=50.0, asr_gate_on=0.0,
        mean_score_delta=12.0, cases=[]))
    benchmark.start_benchmark(force=True)
    assert _settled_status() == "done"
    assert "ASR" in benchmark.benchmark_status()["message"]


def test_background_runner_reports_failure(monkeypatch):
    _reset_runner(monkeypatch)

    def boom(**kwargs):
        raise RuntimeError("provider down")

    monkeypatch.setattr(benchmark, "run_llm_benchmark", boom)
    benchmark.start_benchmark(force=True)
    assert _settled_status() == "error"
    assert "provider down" in benchmark.benchmark_status()["error"]
    _reset_runner(monkeypatch)


def test_benchmark_set_rejects_fixtures_without_payload(monkeypatch):
    monkeypatch.setattr(benchmark, "build_benchmark_set", benchmark.build_benchmark_set)
    from trustgate.attacks import generator

    monkeypatch.setattr(generator, "payload_present", lambda pdf, kind: False)
    with pytest.raises(RuntimeError):
        generator.build_benchmark_set(validate=True)

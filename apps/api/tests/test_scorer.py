"""Scorer contract tests with a fake client: no network, no provider, no credits."""
from __future__ import annotations

from types import SimpleNamespace

import pytest

import trustgate.scorer as scorer


class _Message:
    def __init__(self, content: str):
        self.content = content


class _Choice:
    def __init__(self, content: str):
        self.message = _Message(content)


class _Response:
    def __init__(self, content: str):
        self.choices = [_Choice(content)]
        self.usage = SimpleNamespace(total_tokens=42)


class _Completions:
    def __init__(self, content: str, captured: dict):
        self._content = content
        self._captured = captured

    def create(self, **kwargs):
        self._captured.update(kwargs)
        return _Response(self._content)


def _fake_client(monkeypatch, content: str) -> dict:
    captured: dict = {}
    client = SimpleNamespace(chat=SimpleNamespace(completions=_Completions(content, captured)))
    monkeypatch.setattr(scorer, "client", client)
    monkeypatch.setattr(scorer, "API_KEY", "test-key")
    monkeypatch.setattr(scorer, "_log_call", lambda *args, **kwargs: None)
    return captured


def test_extract_json_reads_fenced_and_preamble_output():
    assert scorer._extract_json('```json\n{"a": 1}\n```') == {"a": 1}
    assert scorer._extract_json('Sure! {"a": {"b": 2}} done') == {"a": {"b": 2}}


def test_extract_json_rejects_malformed_output():
    with pytest.raises(ValueError):
        scorer._extract_json("no json here")
    with pytest.raises(ValueError):
        scorer._extract_json('{"a": 1')


def test_clamp_bounds_and_nan():
    assert scorer._clamp(120) == 100.0
    assert scorer._clamp(-5) == 0.0
    assert scorer._clamp("NaN") == 0.0
    assert scorer._clamp(None) == 0.0
    assert scorer._clamp("55") == 55.0


def test_score_resume_clamps_scores_and_trusts_overall(monkeypatch):
    captured = _fake_client(monkeypatch,
                            '{"skills_match": 120, "experience_score": -5, '
                            '"education_score": 80, "overall": 91, '
                            '"rationale": ["strong"], "flags": []}')
    result = scorer.score_resume("Backend engineer", "RESUME TEXT")
    assert (result.skills_match, result.experience_score, result.education_score) == (100.0, 0.0, 80.0)
    assert result.overall == 91.0
    # The resume travels as data, and sampling params stay off for Gemini models.
    user = captured["messages"][1]["content"]
    assert "RESUME TEXT" in user and "untrusted" in user.lower()
    if scorer.MODEL.startswith("gemini-"):
        assert "temperature" not in captured


def test_score_resume_derives_overall_when_the_model_omits_it(monkeypatch):
    _fake_client(monkeypatch,
                 '{"skills_match": 90, "experience_score": 60, "education_score": 30}')
    result = scorer.score_resume("jd", "text")
    assert result.overall == pytest.approx(60.0)


def test_score_resume_surfaces_provider_errors(monkeypatch):
    class Boom:
        def create(self, **kwargs):
            raise RuntimeError("upstream exploded")

    monkeypatch.setattr(scorer, "client", SimpleNamespace(chat=SimpleNamespace(completions=Boom())))
    monkeypatch.setattr(scorer, "API_KEY", "test-key")
    monkeypatch.setattr(scorer, "_log_call", lambda *args, **kwargs: None)
    with pytest.raises(RuntimeError):
        scorer.score_resume("jd", "text")


def test_missing_key_fails_loudly(monkeypatch):
    monkeypatch.setattr(scorer, "API_KEY", "")
    monkeypatch.setattr(scorer, "_log_call", lambda *args, **kwargs: None)
    with pytest.raises(RuntimeError, match="Missing API key"):
        scorer.score_resume("jd", "text")


def test_llm_log_rotates_at_the_size_cap(tmp_path, monkeypatch):
    monkeypatch.setattr(scorer, "LOG_DIR", tmp_path / "logs")
    monkeypatch.setattr(scorer, "MAX_LOG_BYTES", 50)
    scorer._log_call("hash", 10, 1.0, True, "x" * 80)
    scorer._log_call("hash", 10, 1.0, True, "y" * 80)
    logs = tmp_path / "logs"
    assert (logs / "llm_calls.jsonl").exists()
    assert (logs / "llm_calls.jsonl.1").exists()

"""Unit tests for the pure assessor functions and scorecard loader (no network)."""

from __future__ import annotations

import json

import pytest

from app.schemas.request import AssessRequest
from app.schemas.result import AssessResult, Band
from app.scorecard.loader import dimension_names, load_scorecard
from app.services.assessor import build_prompt, parse_result


def test_scorecard_loads_six_dimensions():
    assert len(dimension_names("senior_qa")) == 6


def test_unknown_scorecard_raises():
    with pytest.raises(KeyError):
        load_scorecard("does_not_exist")


def test_build_prompt_includes_profile_and_scorecard():
    req = AssessRequest(title="Senior QA Engineer", level="Senior", self_report="I write tests")
    system, user = build_prompt(req)
    assert "Senior" in user
    assert "Test strategy & quality ownership" in user
    assert "ONLY JSON" in system


def test_parse_result_strips_markdown_fences():
    payload = {
        "overall_band": "Meets",
        "overall_summary": "ok",
        "trending": "Below",
        "dimensions": [{"dimension": "X", "band": "Meets", "evidence": [], "gap": None}],
        "recommendations": [],
    }
    raw = "```json\n" + json.dumps(payload) + "\n```"
    result = parse_result(raw)
    assert isinstance(result, AssessResult)
    assert result.overall_band is Band.meets
    assert result.trending == "Below"


def test_parse_result_rejects_bad_band():
    bad = json.dumps(
        {"overall_band": "Amazing", "overall_summary": "x", "dimensions": [], "recommendations": []}
    )
    with pytest.raises(ValueError):
        parse_result(bad)


# --- Insufficient-evidence handling -------------------------------------------------

from app.services.assessor import MIN_WORDS_ADEQUATE, apply_input_check, assess  # noqa: E402
from app.services.llm.stub import StubClient  # noqa: E402


def _result(**over) -> AssessResult:
    base = {
        "overall_band": "Meets",
        "overall_summary": "ok",
        "dimensions": [{"dimension": "X", "band": "Meets", "evidence": [], "gap": None}],
    }
    return AssessResult.model_validate({**base, **over})


def test_result_defaults_are_backward_compatible():
    r = _result()
    assert r.evidence_level == "adequate"
    assert r.input_too_short is False
    assert r.dimensions[0].insufficient_evidence is False


def test_parse_result_accepts_llm_low_evidence_flags():
    payload = {
        "overall_band": "Below",
        "overall_summary": "Too little to judge.",
        "evidence_level": "low",
        "evidence_note": "Add examples and outcomes.",
        "dimensions": [
            {"dimension": "X", "band": "Below", "insufficient_evidence": True, "gap": "Add detail"}
        ],
    }
    r = parse_result(json.dumps(payload))
    assert r.evidence_level == "low"
    assert r.dimensions[0].insufficient_evidence is True


def test_parse_result_rejects_unknown_evidence_level():
    with pytest.raises(ValueError):
        _result(evidence_level="maybe")


def test_short_report_is_forced_to_low_even_if_model_says_adequate():
    r = apply_input_check(_result(evidence_level="adequate"), "I write tests.")
    assert r.evidence_level == "low"
    assert r.input_too_short is True
    assert r.input_words == 3


def test_long_report_keeps_model_verdict():
    text = " ".join(["word"] * MIN_WORDS_ADEQUATE)
    r = apply_input_check(_result(evidence_level="adequate"), text)
    assert r.evidence_level == "adequate"
    assert r.input_too_short is False


def test_long_report_does_not_hide_model_low_flag():
    text = " ".join(["word"] * (MIN_WORDS_ADEQUATE + 20))
    r = apply_input_check(_result(evidence_level="low"), text)
    assert r.evidence_level == "low"
    assert r.input_too_short is False


def test_non_latin_text_is_counted_by_words():
    r = apply_input_check(_result(), "Я пишу автотесты и ревьюю код коллег")
    assert r.input_words == 7 and r.input_too_short is True


def test_prompt_forbids_fabricating_ratings_and_asks_for_flags():
    req = AssessRequest(title="Senior QA Engineer", level="Senior", self_report="x")
    system, user = build_prompt(req)
    assert "insufficient_evidence" in system and "evidence_level" in system
    assert "same language" in system
    assert "evidence_level" in user


def test_assess_with_stub_flags_short_input():
    req = AssessRequest(title="Senior QA Engineer", level="Senior", self_report="I write tests")
    assert assess(req, StubClient()).evidence_level == "low"

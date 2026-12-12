"""Unit tests for the pure assessor functions and scorecard loader (no network)."""

from __future__ import annotations

import json

import pytest

from app.schemas.request import AssessRequest
from app.schemas.result import AssessResult, Band
from app.scorecard.loader import dimension_names, load_scorecard
from app.services.assessor import LANGUAGE_NAMES, build_prompt, parse_result
from app.services.llm.stub import StubClient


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


# --- Output language ---------------------------------------------------------------------


def _req(language: str = "en") -> AssessRequest:
    return AssessRequest(
        scorecard_role="senior_qa",
        title="Senior QA Engineer",
        level="Senior",
        self_report="I wrote a risk-based test strategy.",
        language=language,
    )


def test_english_prompt_has_no_language_override():
    _, user = build_prompt(_req("en"), role="senior_qa")
    assert "OUTPUT LANGUAGE" not in user


@pytest.mark.parametrize("lang", [code for code in LANGUAGE_NAMES if code != "en"])
def test_prompt_asks_for_the_chosen_language(lang):
    _, user = build_prompt(_req(lang), role="senior_qa")
    assert f"OUTPUT LANGUAGE: {LANGUAGE_NAMES[lang]}" in user
    # Parsed enum values must stay English or the response fails validation.
    assert '"Below", "Meets", "Exceeds"' in user


@pytest.mark.parametrize("lang", list(LANGUAGE_NAMES))
def test_language_rules_do_not_break_dimension_extraction(lang):
    """The stub (and parsers) read dimension names from the SCORECARD section only."""
    _, user = build_prompt(_req(lang), role="senior_qa")
    result = parse_result(StubClient().complete_json("", user))
    assert len(result.dimensions) == 6

"""Observability must work AND must never leak user content."""

from __future__ import annotations

import json
import logging

import httpx
import pytest
from fastapi.testclient import TestClient

from app import observability
from app.main import create_app
from app.observability import JsonFormatter, estimate_cost_usd, metrics
from app.services.llm.gemini import GeminiClient
from app.services.llm.openai import OpenAIClient
from app.settings import get_settings

SECRET_TEXT = "SUPER-SECRET-SELF-REPORT-TEXT-12345 " + "padding " * 30


@pytest.fixture
def obs_client(monkeypatch):
    monkeypatch.setenv("METRICS_TOKEN", "t0ken")
    get_settings.cache_clear()
    yield TestClient(create_app())
    get_settings.cache_clear()


def test_metrics_disabled_without_token(client):
    assert client.get("/api/metrics").status_code == 404


def test_metrics_rejects_wrong_token(obs_client):
    assert obs_client.get("/api/metrics").status_code == 404
    r = obs_client.get("/api/metrics", headers={"Authorization": "Bearer nope"})
    assert r.status_code == 404


def test_metrics_counts_requests_and_daily_cap(obs_client):
    obs_client.get("/api/health")
    r = obs_client.get("/api/metrics", headers={"Authorization": "Bearer t0ken"})
    assert r.status_code == 200
    body = r.json()
    assert any(k.startswith("GET /api/health 200") for k in body["requests"])
    assert body["daily_cap"]["cap"] == get_settings().assess_daily_cap
    assert "uptime_seconds" in body


def test_request_id_header_and_no_user_content_in_logs(client, caplog):
    caplog.set_level(logging.INFO)
    r = client.post(
        "/api/assess?email=leak@example.com",
        json={"self_report": SECRET_TEXT, "scorecard_role": "senior_qa"},
    )
    assert r.status_code == 200
    assert r.headers["X-Request-ID"]
    formatter = JsonFormatter()
    rendered = "\n".join(formatter.format(rec) for rec in caplog.records if rec.name == "request")
    assert "request" in rendered
    assert SECRET_TEXT not in rendered
    assert "leak@example.com" not in rendered
    assert "testclient" not in rendered  # no client IP


def test_json_formatter_emits_valid_json_without_exception_message():
    try:
        raise ValueError(SECRET_TEXT)
    except ValueError:
        import sys

        rec = logging.LogRecord("x", logging.ERROR, __file__, 1, "boom", None, sys.exc_info())
    out = json.loads(JsonFormatter().format(rec))
    assert out["exc_type"] == "ValueError"
    assert SECRET_TEXT not in json.dumps(out)


def test_unmatched_paths_are_bucketed(client):
    client.get("/api/does-not-exist-with-pii-jane.doe")
    assert not any("jane.doe" in k for k in metrics.snapshot()["requests"])


def test_cost_estimate():
    assert estimate_cost_usd("gpt-4o-mini", 1_000_000, 1_000_000) == pytest.approx(0.75)
    assert estimate_cost_usd("unknown-model", 10, 10) is None


def _mock_post(monkeypatch, module, payload, status=200):
    def fake(*a, **k):
        return httpx.Response(status, json=payload, request=httpx.Request("POST", "http://x"))

    monkeypatch.setattr(module.httpx, "post", fake)


def test_openai_usage_recorded(monkeypatch):
    from app.services.llm import openai as mod

    before = metrics.snapshot()["llm"]["tokens_in"]
    _mock_post(
        monkeypatch,
        mod,
        {
            "choices": [{"message": {"content": "{}"}}],
            "usage": {"prompt_tokens": 100, "completion_tokens": 50},
        },
    )
    OpenAIClient("k").complete_json("s", "u")
    snap = metrics.snapshot()["llm"]
    assert snap["tokens_in"] == before + 100
    assert "openai:gpt-4o-mini:ok" in snap["calls"]


def test_gemini_usage_recorded(monkeypatch):
    from app.services.llm import gemini as mod

    before = metrics.snapshot()["llm"]["tokens_out"]
    _mock_post(
        monkeypatch,
        mod,
        {
            "candidates": [{"content": {"parts": [{"text": "{}"}]}}],
            "usageMetadata": {"promptTokenCount": 10, "candidatesTokenCount": 7},
        },
    )
    GeminiClient("k", "gemini-2.5-flash").complete_json("s", "u")
    assert metrics.snapshot()["llm"]["tokens_out"] == before + 7


def test_llm_http_error_counted(monkeypatch):
    from app.services.llm import gemini as mod

    _mock_post(monkeypatch, mod, {"error": SECRET_TEXT}, status=429)
    with pytest.raises(httpx.HTTPStatusError):
        GeminiClient("k", "gemini-2.5-flash").complete_json("s", "u")
    assert "gemini:gemini-2.5-flash:http_429" in metrics.snapshot()["llm"]["calls"]


def test_sentry_scrubber_strips_user_data():
    event = {"request": {"data": SECRET_TEXT}, "user": {"ip": "1.2.3.4"}, "message": "m"}
    cleaned = observability._scrub_sentry_event(event, {})
    assert "request" not in cleaned and "user" not in cleaned


def test_sentry_disabled_without_dsn():
    assert observability.init_sentry() is False

"""Small, previously untested paths: admin CLI, Gemini client, growth step parsing, LLM factory."""

from __future__ import annotations

import json

import httpx
import pytest

from app import admin
from app.main import create_app
from app.services.growth import suggest_steps
from app.services.llm import gemini as gemini_mod
from app.services.llm import get_llm_client
from app.services.llm.gemini import GeminiClient
from app.settings import get_settings

# ---- admin CLI ------------------------------------------------------------------------------


@pytest.fixture
def account(sign_in):
    sign_in(create_app(), "cli@example.com")
    return "cli@example.com"


def test_cli_set_plan_dump_and_erase(account, capsys):
    assert admin.main(["set-plan", account, "paid"]) == 0
    assert "now paid" in capsys.readouterr().out

    assert admin.main(["dump", account]) == 0
    dumped = json.loads(capsys.readouterr().out)
    assert json.dumps(dumped).count(account) >= 1

    assert admin.main(["erase", account]) == 0
    assert "Erased" in capsys.readouterr().out
    assert admin.main(["dump", account]) == 1


@pytest.mark.parametrize(
    "cmd",
    [
        ["set-plan", "nobody@example.com", "paid"],
        ["dump", "nobody@example.com"],
        ["erase", "nobody@example.com"],
    ],
)
def test_cli_reports_an_unknown_account_with_exit_code_1(cmd, capsys):
    assert admin.main(cmd) == 1
    assert "No account" in capsys.readouterr().err


# ---- Gemini client --------------------------------------------------------------------------


def _gemini_resp(status: int, body: dict) -> httpx.Response:
    return httpx.Response(status, json=body, request=httpx.Request("POST", "https://x.test"))


def test_gemini_returns_text_and_never_sends_the_key_in_the_body(monkeypatch):
    seen = {}

    def fake_post(url, params=None, json=None, timeout=None):
        seen.update(url=url, params=params, body=json)
        return _gemini_resp(
            200,
            {"candidates": [{"content": {"parts": [{"text": '{"ok": 1}'}]}}]},
        )

    monkeypatch.setattr(httpx, "post", fake_post)
    assert GeminiClient("secret-key", "m").complete_json("sys", "user") == '{"ok": 1}'
    assert seen["body"]["generationConfig"]["responseMimeType"] == "application/json"
    assert "secret-key" not in str(seen["body"])


def test_gemini_http_errors_are_raised(monkeypatch):
    monkeypatch.setattr(httpx, "post", lambda *a, **k: _gemini_resp(429, {"error": "quota"}))
    with pytest.raises(httpx.HTTPStatusError):
        GeminiClient("k", "m").complete_json("s", "u")


def test_gemini_timeout_is_raised(monkeypatch):
    def slow(*a, **k):
        raise httpx.ReadTimeout("slow")

    monkeypatch.setattr(httpx, "post", slow)
    with pytest.raises(httpx.ReadTimeout):
        GeminiClient("k", "m").complete_json("s", "u")


def test_gemini_module_has_a_base_url():
    assert gemini_mod._BASE.startswith("https://")


# ---- growth step parsing --------------------------------------------------------------------


class _Fixed:
    def __init__(self, text: str):
        self.text = text

    def complete_json(self, system, user, temperature=0.3):
        return self.text


def test_steps_accept_a_fenced_json_block():
    raw = '```json\n{"steps": ["Write the runbook", "Run a brown-bag"]}\n```'
    assert suggest_steps(_Fixed(raw), "p") == ["Write the runbook", "Run a brown-bag"]


def test_steps_are_trimmed_capped_and_limited_to_three():
    long = "x" * 500
    raw = json.dumps({"steps": [long, "a", "b", "c", "d"]})
    steps = suggest_steps(_Fixed(raw), "p")
    assert len(steps) == 3 and len(steps[0]) == 300


@pytest.mark.parametrize("raw", ['{"steps": []}', '{"steps": ["a","b","c","d","e","f"]}', "{}"])
def test_steps_with_a_bad_count_are_rejected(raw):
    with pytest.raises(ValueError):
        suggest_steps(_Fixed(raw), "p")


def test_steps_with_invalid_json_are_rejected():
    with pytest.raises(json.JSONDecodeError):
        suggest_steps(_Fixed("not json"), "p")


# ---- LLM factory ----------------------------------------------------------------------------


@pytest.fixture
def provider(monkeypatch):
    def _set(name: str):
        monkeypatch.setattr(get_settings(), "llm_provider", name)

    return _set


def test_factory_selects_gemini(provider):
    provider("gemini")
    assert isinstance(get_llm_client(), GeminiClient)


def test_factory_refuses_groq_and_unknown_providers(provider):
    provider("groq")
    with pytest.raises(NotImplementedError):
        get_llm_client()
    provider("mystery")
    with pytest.raises(ValueError, match="Unknown llm_provider"):
        get_llm_client()

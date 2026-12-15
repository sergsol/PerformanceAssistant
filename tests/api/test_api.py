"""API + auth + data-isolation tests. LLM is stubbed (see conftest)."""

from __future__ import annotations

import pytest

OK_TEXT = (
    "I wrote the test strategy before any code, presented the contract-testing pattern "
    "to three squads and caught breaking changes before staging."
    " Two risk areas with zero coverage were identified and closed."
    " I also mentored two junior testers, reviewed their pull requests and ran a weekly "
    "quality sync with the product owner, which cut escaped defects by a third over the quarter. "
    "I documented the release checklist and the rollback plan for the payments team."
)


def test_api_assess_returns_valid_result(registered_client):
    resp = registered_client.post(
        "/api/assess",
        json={"self_report": OK_TEXT},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["overall_band"] in {"Below", "Meets", "Exceeds"}
    assert len(body["dimensions"]) == 6


def test_core_judgment_execution_only_is_not_exceeds(registered_client):
    """The whole point: tests + bugs alone must never read as Exceeds."""
    resp = registered_client.post(
        "/api/assess",
        json={"self_report": OK_TEXT},
    )
    body = resp.json()
    assert body["overall_band"] != "Exceeds"
    assert body["trending"] == "Below"


def test_empty_self_report_rejected(registered_client):
    resp = registered_client.post(
        "/api/assess",
        json={"self_report": ""},
    )
    assert resp.status_code == 422


def test_home_requires_login(client):
    resp = client.get("/api/profile", follow_redirects=False)
    assert resp.status_code == 401
    assert resp.json()["detail"] == "Login required"


def test_wrong_password_rejected(client):
    client.post(
        "/api/auth/register",
        json={"email": "u@x.com", "password": "correcthorse"},
    )
    resp = client.post(
        "/api/auth/login",
        json={"email": "u@x.com", "password": "wrongpassword"},
    )
    assert resp.status_code == 401


def test_duplicate_registration_conflicts(client):
    client.post(
        "/api/auth/register",
        json={"email": "dup@x.com", "password": "password123"},
    )
    resp = client.post(
        "/api/auth/register",
        json={"email": "dup@x.com", "password": "password456"},
    )
    assert resp.status_code == 409


def test_duplicate_registration_is_case_insensitive(client):
    client.post(
        "/api/auth/register",
        json={"email": "Case@X.com", "password": "password123"},
    )
    resp = client.post(
        "/api/auth/register",
        json={"email": "  case@x.COM ", "password": "password456"},
    )
    assert resp.status_code == 409


def test_login_email_is_case_insensitive(client):
    client.post(
        "/api/auth/register",
        json={"email": "mixed@x.com", "password": "password123"},
    )
    resp = client.post(
        "/api/auth/login",
        json={"email": "MIXED@x.com", "password": "password123"},
    )
    assert resp.status_code == 200


def test_register_rejects_invalid_email(client):
    resp = client.post(
        "/api/auth/register",
        json={"email": "not-an-email", "password": "password123"},
    )
    assert resp.status_code == 422


def test_register_rejects_short_password(client):
    resp = client.post(
        "/api/auth/register",
        json={"email": "short@x.com", "password": "short"},
    )
    assert resp.status_code == 422


def test_history_persists_after_assess(registered_client):
    registered_client.post(
        "/api/assess",
        json={"self_report": OK_TEXT},
    )
    resp = registered_client.get("/api/history")
    assert resp.status_code == 200
    items = resp.json()
    assert len(items) >= 1
    assert items[0]["overall_band"] in {"Below", "Meets", "Exceeds"}


def test_data_isolation_between_users(client):
    # User A registers, sets profile, creates an assessment.
    client.post(
        "/api/auth/register",
        json={"email": "a@x.com", "password": "password123"},
    )
    # Login as A
    resp = client.post(
        "/api/auth/login",
        json={"email": "a@x.com", "password": "password123"},
    )
    a_token = resp.json()["access_token"]
    client.headers["Authorization"] = f"Bearer {a_token}"

    client.post(
        "/api/profile",
        json={
            "display_name": "A",
            "title": "Senior QA Engineer",
            "level": "Senior",
            "company": "",
            "tech_context": "",
        },
    )
    client.post(
        "/api/assess",
        json={"self_report": OK_TEXT},
    )

    # User B registers fresh; their history must be empty (cannot see A's).
    client.post(
        "/api/auth/register",
        json={"email": "b@x.com", "password": "password456"},
    )
    resp = client.post(
        "/api/auth/login",
        json={"email": "b@x.com", "password": "password456"},
    )
    b_token = resp.json()["access_token"]
    client.headers["Authorization"] = f"Bearer {b_token}"

    client.post(
        "/api/profile",
        json={
            "display_name": "B",
            "title": "Senior QA Engineer",
            "level": "Senior",
            "company": "",
            "tech_context": "",
        },
    )
    resp = client.get("/api/history")
    assert resp.status_code == 200
    assert resp.json() == []


# --- Login-free flow ---------------------------------------------------------


def test_assess_works_without_an_account(client):
    resp = client.post(
        "/api/assess",
        json={"self_report": OK_TEXT, "scorecard_role": "senior_prodm"},
    )
    assert resp.status_code == 200
    names = [d["dimension"] for d in resp.json()["dimensions"]]
    assert "Discovery & customer insight" in names
    assert len(names) == 6


def test_anonymous_assess_defaults_to_senior_qa(client):
    resp = client.post("/api/assess", json={"self_report": OK_TEXT})
    assert resp.status_code == 200
    assert resp.json()["dimensions"][0]["dimension"] == "Technical execution & automation"


def test_anonymous_assess_is_not_saved_anywhere(client):
    client.post("/api/assess", json={"self_report": OK_TEXT, "scorecard_role": "mid_qa"})
    # History is account-only and an anonymous caller has none.
    assert client.get("/api/history").status_code == 401


def test_unknown_role_rejected(client):
    resp = client.post("/api/assess", json={"self_report": OK_TEXT, "scorecard_role": "wizard"})
    assert resp.status_code == 422


def test_overlong_self_report_rejected(client):
    resp = client.post("/api/assess", json={"self_report": "a" * 8001})
    assert resp.status_code == 422


def test_assess_is_rate_limited_per_client(monkeypatch):
    from fastapi.testclient import TestClient

    from app.main import create_app
    from app.settings import get_settings

    monkeypatch.setattr(get_settings(), "assess_rate_limit_per_hour", 2)
    limited = TestClient(create_app())
    body = {"self_report": OK_TEXT}
    assert limited.post("/api/assess", json=body).status_code == 200
    assert limited.post("/api/assess", json=body).status_code == 200
    assert limited.post("/api/assess", json=body).status_code == 429


# --- export / compare with a previous result (stateless) ---------------------


def _previous_payload(**over):
    base = {
        "overall_band": "Below",
        "overall_summary": "before",
        "dimensions": [{"dimension": "Core judgment", "band": "Below", "evidence": [], "gap": "x"}],
        "recommendations": ["Do a thing"],
    }
    return {**base, **over}


def test_assess_without_previous_has_no_comparison(client):
    resp = client.post("/api/assess", json={"self_report": OK_TEXT})
    assert resp.status_code == 200
    assert resp.json()["comparison"] is None


def test_assess_with_previous_returns_comparison(client):
    resp = client.post(
        "/api/assess",
        json={"self_report": OK_TEXT, "previous_result": _previous_payload()},
    )
    assert resp.status_code == 200
    cmp = resp.json()["comparison"]
    assert cmp["overall_previous"] == "Below"
    assert len(cmp["dimensions"]) >= 1
    assert "Do a thing" in cmp["dropped_recommendations"]


@pytest.mark.parametrize(
    "bad",
    [
        {"overall_band": "Superb"},
        {"overall_summary": "x" * 5000},
        {"recommendations": ["r"] * 100},
        {"dimensions": "nope"},
    ],
)
def test_assess_rejects_malformed_previous(client, bad):
    resp = client.post(
        "/api/assess",
        json={"self_report": OK_TEXT, "previous_result": _previous_payload(**bad)},
    )
    assert resp.status_code == 422


def test_previous_result_is_not_persisted(client, registered_client):
    from sqlmodel import Session, select

    from app.db.models import Assessment
    from app.db.session import engine

    marker = "UNIQUE-MARKER-9f3a"
    registered_client.post(
        "/api/assess",
        json={
            "self_report": OK_TEXT,
            "previous_result": _previous_payload(overall_summary=marker),
        },
    )
    with Session(engine) as s:
        rows = s.exec(select(Assessment)).all()
    assert all(marker not in r.result_json and marker not in r.self_report for r in rows)


def test_moderate_self_report_returns_low_evidence_warning(client):
    r = client.post("/api/assess", json={"self_report": OK_TEXT})
    assert r.status_code == 200
    body = r.json()
    assert body["evidence_level"] == "low"
    assert body["input_too_short"] is True
    assert body["input_words"] == len(OK_TEXT.split())


def test_self_report_below_hard_minimum_is_rejected_before_llm(client, monkeypatch):
    def boom(*a, **k):
        raise AssertionError("LLM must not be called for too-short input")

    monkeypatch.setattr("app.routes.api.assess", boom)
    for text in ["I write tests and report bugs.", "   " + "a" * 100 + "   ", ""]:
        r = client.post("/api/assess", json={"self_report": text})
        assert r.status_code == 422, text
    r = client.post("/api/assess", json={"self_report": "I write tests."})
    assert "too short" in r.json()["detail"]


def test_self_report_at_hard_minimum_is_accepted(client):
    r = client.post("/api/assess", json={"self_report": "a" * 400})
    assert r.status_code == 200


def test_detailed_self_report_has_no_warning(client):
    text = " ".join(["I designed the risk-based test strategy and presented metrics."] * 16)
    r = client.post("/api/assess", json={"self_report": text})
    assert r.status_code == 200
    body = r.json()
    assert body["evidence_level"] == "adequate"
    assert body["input_too_short"] is False

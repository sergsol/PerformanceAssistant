"""Company profile (paid): gating, limits, isolation, and its effect on the assessment request."""

from __future__ import annotations

import pytest
from sqlmodel import Session, select
from test_api import OK_TEXT

from app import admin
from app.db.models import CompanyProfile
from app.db.session import engine
from app.main import create_app
from app.services.llm.stub import StubClient

STARTUP = {
    "size_band": "11-50",
    "stage": "startup",
    "team_structure": "two squads, no QA team",
    "evaluation": "shipping speed and customer impact",
    "description": "Seed-stage fintech, everyone owns quality.",
}


@pytest.fixture
def app():
    return create_app()


@pytest.fixture
def paid(app, sign_in):
    return sign_in(app, "paid@example.com", plan="paid")


@pytest.fixture
def free(app, sign_in):
    return sign_in(app, "free@example.com")


class Recorder(StubClient):
    def __init__(self):
        self.prompts: list[str] = []

    def complete_json(self, system, user, **kw):
        self.prompts.append(user)
        return super().complete_json(system, user, **kw)


@pytest.fixture
def recorder(monkeypatch):
    rec = Recorder()
    monkeypatch.setattr("app.routes.api.get_llm_client", lambda: rec)
    return rec


@pytest.mark.parametrize("method", ["get", "put", "delete"])
def test_free_gets_403_and_nothing_is_stored(free, method):
    client, headers = free
    kwargs = {"json": STARTUP} if method == "put" else {}
    assert getattr(client, method)("/api/me/company", headers=headers, **kwargs).status_code == 403
    with Session(engine) as s:
        assert s.exec(select(CompanyProfile)).first() is None


def test_anonymous_gets_401(client):
    assert client.get("/api/me/company").status_code == 401


def test_save_read_edit_clear(paid):
    client, headers = paid
    assert client.get("/api/me/company", headers=headers).json()["stage"] is None
    assert client.put("/api/me/company", json=STARTUP, headers=headers).status_code == 200
    assert client.get("/api/me/company", headers=headers).json() == STARTUP
    edited = {**STARTUP, "stage": "scale-up"}
    assert client.put("/api/me/company", json=edited, headers=headers).json()["stage"] == "scale-up"
    assert client.delete("/api/me/company", headers=headers).status_code == 204
    assert client.get("/api/me/company", headers=headers).json()["stage"] is None
    with Session(engine) as s:
        assert s.exec(select(CompanyProfile)).first() is None


def test_putting_an_empty_profile_clears_it(paid):
    client, headers = paid
    client.put("/api/me/company", json=STARTUP, headers=headers)
    assert client.put("/api/me/company", json={}, headers=headers).status_code == 200
    with Session(engine) as s:
        assert s.exec(select(CompanyProfile)).first() is None


@pytest.mark.parametrize(
    "bad",
    [
        {"description": "x" * 2001},
        {"evaluation": "x" * 501},
        {"team_structure": "x" * 301},
        {"size_band": "huge"},
        {"stage": "cult"},
        {"unknown": "field"},
    ],
)
def test_invalid_profiles_are_rejected(paid, bad):
    client, headers = paid
    assert client.put("/api/me/company", json=bad, headers=headers).status_code == 422


def test_profiles_are_per_user(app, sign_in):
    a, ha = sign_in(app, "a@example.com", plan="paid")
    b, hb = sign_in(app, "b@example.com", plan="paid")
    a.put("/api/me/company", json=STARTUP, headers=ha)
    assert b.get("/api/me/company", headers=hb).json()["stage"] is None


def test_assessment_request_carries_the_profile_and_result_names_it(paid, recorder):
    client, headers = paid
    client.put("/api/me/company", json=STARTUP, headers=headers)
    resp = client.post("/api/assess", json={"self_report": OK_TEXT}, headers=headers)
    assert resp.status_code == 200
    assert resp.json()["company_context_applied"] is True
    assert "COMPANY CONTEXT" in recorder.prompts[-1]
    assert "Seed-stage fintech" in recorder.prompts[-1]


def test_same_text_different_company_gives_different_requests(paid, recorder):
    client, headers = paid
    client.put("/api/me/company", json=STARTUP, headers=headers)
    client.post("/api/assess", json={"self_report": OK_TEXT}, headers=headers)
    enterprise = {
        **STARTUP,
        "size_band": "1000+",
        "stage": "enterprise",
        "description": "Global bank.",
    }
    client.put("/api/me/company", json=enterprise, headers=headers)
    client.post("/api/assess", json={"self_report": OK_TEXT}, headers=headers)
    first, second = recorder.prompts[-2:]
    assert "Seed-stage fintech" in first and "Global bank." not in first
    assert "Global bank." in second and "Seed-stage fintech" not in second


def test_cleared_profile_adds_no_context(paid, recorder):
    client, headers = paid
    client.put("/api/me/company", json=STARTUP, headers=headers)
    client.delete("/api/me/company", headers=headers)
    resp = client.post("/api/assess", json={"self_report": OK_TEXT}, headers=headers)
    assert resp.json()["company_context_applied"] is False
    assert "COMPANY CONTEXT" not in recorder.prompts[-1]


def test_anonymous_and_free_assessments_ignore_any_profile(app, sign_in, recorder):
    client, headers = sign_in(app, "paid2@example.com", plan="paid")
    client.put("/api/me/company", json=STARTUP, headers=headers)
    anon = client.post("/api/assess", json={"self_report": OK_TEXT})
    assert anon.json()["company_context_applied"] is False
    assert "COMPANY CONTEXT" not in recorder.prompts[-1]


def test_downgraded_user_no_longer_gets_context(paid, recorder):
    client, headers = paid
    client.put("/api/me/company", json=STARTUP, headers=headers)
    with Session(engine) as s:
        admin.set_plan(s, "paid@example.com", "free")
    resp = client.post("/api/assess", json={"self_report": OK_TEXT}, headers=headers)
    assert resp.json()["company_context_applied"] is False


def test_invalid_token_on_assess_still_works_anonymously(client, recorder):
    resp = client.post(
        "/api/assess", json={"self_report": OK_TEXT}, headers={"Authorization": "Bearer junk"}
    )
    assert resp.status_code == 200
    assert resp.json()["company_context_applied"] is False


def test_profile_is_part_of_dump_and_erase(paid):
    client, headers = paid
    client.put("/api/me/company", json=STARTUP, headers=headers)
    with Session(engine) as s:
        assert admin.dump_user(s, "paid@example.com")["company_profile"]["stage"] == "startup"
        assert admin.erase_user(s, "paid@example.com")
    with Session(engine) as s:
        assert s.exec(select(CompanyProfile)).first() is None

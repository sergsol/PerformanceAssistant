"""Achievements log (paid): gating, consent, limits, isolation, prompt cadence, privacy."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

import pytest
from sqlalchemy import text
from sqlmodel import Session, select

from app import admin
from app.db.models import Achievement, UserPrefs
from app.db.session import engine
from app.main import create_app

BASE = "/api/me/achievements"
ENTRY = {
    "text": "Cut regression time by automating the checkout suite",
    "dimension": "Technical execution & automation",
    "impact_what": "regression run time",
    "impact_before": "2 days",
    "impact_after": "3 hours",
}


@pytest.fixture
def app():
    return create_app()


@pytest.fixture
def paid(app, sign_in):
    return sign_in(app, "paid@example.com", plan="paid")


@pytest.fixture
def consented(paid):
    client, headers = paid
    assert client.post(f"{BASE}/consent", headers=headers).status_code == 200
    return client, headers


def _count() -> int:
    with engine.connect() as conn:
        return conn.execute(text("SELECT COUNT(*) FROM achievements")).scalar()


ROUTES = [
    ("get", BASE),
    ("post", BASE),
    ("get", f"{BASE}/state"),
    ("post", f"{BASE}/consent"),
    ("post", f"{BASE}/prompt/dismiss"),
    ("put", f"{BASE}/00000000-0000-0000-0000-000000000001"),
    ("delete", f"{BASE}/00000000-0000-0000-0000-000000000001"),
]


@pytest.mark.parametrize(("method", "path"), ROUTES)
def test_free_gets_403_and_nothing_is_stored(app, sign_in, method, path):
    client, headers = sign_in(app, "free@example.com")
    kwargs = {"json": ENTRY} if method in ("post", "put") else {}
    assert getattr(client, method)(path, headers=headers, **kwargs).status_code == 403
    assert _count() == 0
    with Session(engine) as s:
        assert s.exec(select(UserPrefs)).first() is None


@pytest.mark.parametrize(("method", "path"), ROUTES)
def test_anonymous_gets_401(client, method, path):
    assert getattr(client, method)(path).status_code == 401


def test_cannot_save_before_consent(paid):
    client, headers = paid
    assert client.get(f"{BASE}/state", headers=headers).json() == {
        "consented": False,
        "prompt_due": False,
    }
    assert client.post(BASE, json=ENTRY, headers=headers).status_code == 403
    assert _count() == 0


def test_consent_then_add_list_edit_delete(consented):
    client, headers = consented
    created = client.post(BASE, json=ENTRY, headers=headers)
    assert created.status_code == 201
    body = created.json()
    assert body["has_impact"] is True and body["occurred_on"] == date.today().isoformat()
    other = client.post(
        BASE, json={"text": "Wrote test cases", "occurred_on": "2026-01-02"}, headers=headers
    ).json()
    assert other["has_impact"] is False
    listed = client.get(BASE, headers=headers).json()
    assert [e["id"] for e in listed] == [body["id"], other["id"]]  # newest first
    edited = client.put(
        f"{BASE}/{other['id']}", json={"text": "Wrote risk-based tests"}, headers=headers
    )
    assert edited.json()["text"] == "Wrote risk-based tests"
    assert edited.json()["occurred_on"] == "2026-01-02"
    assert client.delete(f"{BASE}/{other['id']}", headers=headers).status_code == 204
    assert len(client.get(BASE, headers=headers).json()) == 1


def test_date_filter(consented):
    client, headers = consented
    for d in ("2026-01-10", "2026-03-10"):
        client.post(BASE, json={"text": "x", "occurred_on": d}, headers=headers)
    got = client.get(BASE, params={"date_from": "2026-02-01"}, headers=headers).json()
    assert [e["occurred_on"] for e in got] == ["2026-03-10"]


@pytest.mark.parametrize(
    "over",
    [
        {"text": ""},
        {"text": "   "},
        {"text": "x" * 1001},
        {"impact_what": "x" * 301},
        {"impact_before": "x" * 101},
        {"occurred_on": (date.today() + timedelta(days=1)).isoformat()},
        {"occurred_on": "1999-12-31"},
        {"unknown": "field"},
    ],
)
def test_invalid_entries_are_rejected(consented, over):
    client, headers = consented
    assert client.post(BASE, json={**ENTRY, **over}, headers=headers).status_code == 422
    assert _count() == 0


def test_entry_limit(consented, monkeypatch):
    monkeypatch.setattr("app.routes.api_achievements.MAX_ENTRIES_PER_USER", 2)
    client, headers = consented
    assert client.post(BASE, json=ENTRY, headers=headers).status_code == 201
    assert client.post(BASE, json=ENTRY, headers=headers).status_code == 201
    assert client.post(BASE, json=ENTRY, headers=headers).status_code == 409
    assert _count() == 2


@pytest.mark.parametrize("method", ["put", "delete"])
def test_other_users_entry_looks_missing_and_is_untouched(app, sign_in, consented, method):
    owner, owner_h = consented
    rid = owner.post(BASE, json=ENTRY, headers=owner_h).json()["id"]
    other, other_h = sign_in(app, "other@example.com", plan="paid")
    other.post(f"{BASE}/consent", headers=other_h)
    kwargs = {"json": {"text": "hacked"}} if method == "put" else {}
    resp = getattr(other, method)(f"{BASE}/{rid}", headers=other_h, **kwargs)
    assert resp.status_code == 404
    assert other.get(BASE, headers=other_h).json() == []
    assert owner.get(BASE, headers=owner_h).json()[0]["text"] == ENTRY["text"]


def test_prompt_is_due_without_a_recent_entry_and_dismissal_lasts_30_days(consented):
    client, headers = consented
    assert client.get(f"{BASE}/state", headers=headers).json()["prompt_due"] is True
    assert client.post(f"{BASE}/prompt/dismiss", headers=headers).status_code == 204
    assert client.get(f"{BASE}/state", headers=headers).json()["prompt_due"] is False
    with Session(engine) as s:
        prefs = s.exec(select(UserPrefs)).one()
        prefs.prompt_dismissed_at = datetime.now(UTC) - timedelta(days=31)
        s.add(prefs)
        s.commit()
    assert client.get(f"{BASE}/state", headers=headers).json()["prompt_due"] is True


def test_prompt_is_not_due_after_a_recent_entry(consented):
    client, headers = consented
    client.post(BASE, json=ENTRY, headers=headers)
    assert client.get(f"{BASE}/state", headers=headers).json()["prompt_due"] is False


def test_old_entries_do_not_silence_the_prompt(consented):
    client, headers = consented
    old = (date.today() - timedelta(days=45)).isoformat()
    client.post(BASE, json={**ENTRY, "occurred_on": old}, headers=headers)
    assert client.get(f"{BASE}/state", headers=headers).json()["prompt_due"] is True


def test_assess_stays_stateless_and_never_reads_entries(consented, monkeypatch):
    client, headers = consented
    client.post(BASE, json=ENTRY, headers=headers)
    seen = []
    from app.services.llm.stub import StubClient

    class Rec(StubClient):
        def complete_json(self, system, user, **kw):
            seen.append(user)
            return super().complete_json(system, user, **kw)

    monkeypatch.setattr("app.routes.api.get_llm_client", lambda: Rec())
    from test_api import OK_TEXT

    assert (
        client.post("/api/assess", json={"self_report": OK_TEXT}, headers=headers).status_code
        == 200
    )
    assert "automating the checkout suite" not in seen[-1]
    assert _count() == 1


def test_dump_and_erase_include_achievements(consented):
    client, headers = consented
    client.post(BASE, json=ENTRY, headers=headers)
    with Session(engine) as s:
        data = admin.dump_user(s, "paid@example.com")
        assert data["achievements"][0]["impact_after"] == "3 hours"
        assert data["achievements_consent_at"]
        assert admin.erase_user(s, "paid@example.com")
    assert _count() == 0
    with Session(engine) as s:
        assert s.exec(select(UserPrefs)).first() is None
        assert s.exec(select(Achievement)).first() is None


def test_scorecard_dimensions_endpoint(client):
    names = client.get("/api/scorecards/senior_qa/dimensions").json()
    assert "Mentorship" in names and len(names) == 6
    assert client.get("/api/scorecards/wizard/dimensions").status_code == 404

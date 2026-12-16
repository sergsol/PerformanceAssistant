"""Growth plan (paid): gating, target level, goals, computed gap view, stateless suggestions."""

from __future__ import annotations

from datetime import date, timedelta

import pytest
from sqlalchemy import text
from sqlmodel import Session, select

from app import admin
from app.db.models import GrowthGoal, UserPrefs
from app.db.session import engine
from app.main import create_app
from app.services.llm.stub import StubClient

G = "/api/me/growth"
A = "/api/me/achievements"
DIM = "Mentorship"


def _result(**band_over):
    dims = [
        {"dimension": "Mentorship", "band": "Below", "evidence": [], "gap": "No mentoring shown."},
        {"dimension": "Autonomy & scope", "band": "Meets", "evidence": [], "gap": None},
    ]
    return {
        "overall_band": "Meets",
        "overall_summary": "ok",
        "trending": None,
        "dimensions": dims,
        "recommendations": [],
    }


@pytest.fixture
def app():
    return create_app()


@pytest.fixture
def paid(app, sign_in):
    return sign_in(app, "paid@example.com", plan="paid")


def _count(table: str) -> int:
    with engine.connect() as conn:
        return conn.execute(text(f"SELECT COUNT(*) FROM {table}")).scalar()


def _target(client, headers, role="senior_qa"):
    r = client.put(f"{G}/target", json={"target_role": role}, headers=headers)
    assert r.status_code == 200, r.text
    return r.json()


ROUTES = [
    ("get", G),
    ("put", f"{G}/target"),
    ("post", f"{G}/goals"),
    ("patch", f"{G}/goals/00000000-0000-0000-0000-000000000001"),
    ("delete", f"{G}/goals/00000000-0000-0000-0000-000000000001"),
    ("post", f"{G}/suggestions"),
]


@pytest.mark.parametrize(("method", "path"), ROUTES)
def test_free_gets_403_and_nothing_is_stored(app, sign_in, method, path):
    client, headers = sign_in(app, "free@example.com")
    kwargs = {"json": {"target_role": "senior_qa"}} if method in ("put", "post", "patch") else {}
    assert getattr(client, method)(path, headers=headers, **kwargs).status_code == 403
    assert _count("growth_goals") == 0 and _count("user_prefs") == 0


@pytest.mark.parametrize(("method", "path"), ROUTES)
def test_anonymous_gets_401(client, method, path):
    assert getattr(client, method)(path).status_code == 401


def test_without_a_target_the_view_is_empty(paid):
    client, headers = paid
    body = client.get(G, headers=headers).json()
    assert body["target_role"] is None and body["dimensions"] == []


def test_unknown_target_is_rejected(paid):
    client, headers = paid
    assert (
        client.put(f"{G}/target", json={"target_role": "wizard"}, headers=headers).status_code
        == 422
    )


def test_gap_view_combines_assessment_target_and_evidence(paid):
    client, headers = paid
    client.post(
        "/api/me/assessments",
        json={"result": _result(), "scorecard_role": "senior_qa"},
        headers=headers,
    )
    client.post(f"{A}/consent", headers=headers)
    client.post(A, json={"text": "Mentored two juniors", "dimension": DIM}, headers=headers)
    client.post(
        A,
        json={"text": "Cut run time", "dimension": DIM, "impact_what": "run time"},
        headers=headers,
    )
    old = (date.today() - timedelta(days=120)).isoformat()
    client.post(
        A,
        json={"text": "Old", "dimension": "Autonomy & scope", "occurred_on": old},
        headers=headers,
    )

    view = _target(client, headers)
    assert view["target_title"] == "Senior QA Engineer" and view["assessment_date"]
    by = {d["name"]: d for d in view["dimensions"]}
    assert len(by) == 6
    m = by[DIM]
    assert m["current_band"] == "Below" and m["target_expectation"]
    assert m["entries_90d"] == 2 and m["entries_without_impact_90d"] == 1
    assert m["evidence_missing"] is False
    assert by["Autonomy & scope"]["evidence_missing"] is True  # only an old entry
    assert by["Autonomy & scope"]["current_band"] == "Meets"
    assert by["Business & risk impact"]["current_band"] is None


def test_gap_view_without_consent_shows_no_entries(paid):
    client, headers = paid
    view = _target(client, headers)
    assert view["consented"] is False
    assert all(d["entries"] == [] and d["evidence_missing"] for d in view["dimensions"])


def test_goals_progress_done_and_delete(paid):
    client, headers = paid
    client.post(f"{A}/consent", headers=headers)
    _target(client, headers)
    goal = client.post(
        f"{G}/goals", json={"dimension": DIM, "text": "Mentor one junior"}, headers=headers
    )
    assert goal.status_code == 201
    gid = goal.json()["id"]
    client.post(A, json={"text": "Paired with a junior", "dimension": DIM}, headers=headers)
    view = client.get(G, headers=headers).json()
    mentor = next(d for d in view["dimensions"] if d["name"] == DIM)
    assert mentor["goals"][0]["progress_entries"] == 1
    done = client.patch(f"{G}/goals/{gid}", json={"status": "done"}, headers=headers)
    assert done.json()["status"] == "done"
    assert (
        client.patch(f"{G}/goals/{gid}", json={"status": "weird"}, headers=headers).status_code
        == 422
    )
    assert client.delete(f"{G}/goals/{gid}", headers=headers).status_code == 204
    assert _count("growth_goals") == 0


def test_goal_needs_a_target_and_a_known_dimension(paid):
    client, headers = paid
    assert (
        client.post(f"{G}/goals", json={"dimension": DIM, "text": "x"}, headers=headers).status_code
        == 409
    )
    _target(client, headers)
    assert (
        client.post(
            f"{G}/goals", json={"dimension": "Nope", "text": "x"}, headers=headers
        ).status_code
        == 422
    )
    assert (
        client.post(f"{G}/goals", json={"dimension": DIM, "text": " "}, headers=headers).status_code
        == 422
    )
    assert (
        client.post(
            f"{G}/goals", json={"dimension": DIM, "text": "x" * 301}, headers=headers
        ).status_code
        == 422
    )
    assert _count("growth_goals") == 0


def test_goal_limit(paid, monkeypatch):
    monkeypatch.setattr("app.routes.api_growth.MAX_GOALS_PER_USER", 1)
    client, headers = paid
    _target(client, headers)
    assert (
        client.post(f"{G}/goals", json={"dimension": DIM, "text": "a"}, headers=headers).status_code
        == 201
    )
    assert (
        client.post(f"{G}/goals", json={"dimension": DIM, "text": "b"}, headers=headers).status_code
        == 409
    )


def test_changing_the_target_clears_goals(paid):
    client, headers = paid
    _target(client, headers)
    client.post(f"{G}/goals", json={"dimension": DIM, "text": "a"}, headers=headers)
    _target(client, headers, "staff_qa")
    assert _count("growth_goals") == 0
    _target(client, headers, "staff_qa")  # same target again changes nothing
    client.post(f"{G}/goals", json={"dimension": DIM, "text": "a"}, headers=headers)
    _target(client, headers, "staff_qa")
    assert _count("growth_goals") == 1


@pytest.mark.parametrize("method", ["patch", "delete"])
def test_other_users_goal_looks_missing(app, sign_in, paid, method):
    owner, oh = paid
    _target(owner, oh)
    gid = owner.post(f"{G}/goals", json={"dimension": DIM, "text": "mine"}, headers=oh).json()["id"]
    other, xh = sign_in(app, "other@example.com", plan="paid")
    kwargs = {"json": {"status": "done"}} if method == "patch" else {}
    assert getattr(other, method)(f"{G}/goals/{gid}", headers=xh, **kwargs).status_code == 404
    assert _count("growth_goals") == 1


class Rec(StubClient):
    def __init__(self):
        self.prompts: list[str] = []

    def complete_json(self, system, user, **kw):
        self.prompts.append(user)
        return super().complete_json(system, user, **kw)


@pytest.fixture
def rec(monkeypatch):
    r = Rec()
    monkeypatch.setattr("app.routes.api_growth.get_llm_client", lambda: r)
    return r


def test_suggestions_send_only_chosen_entries_and_write_nothing(paid, rec):
    client, headers = paid
    client.post(f"{A}/consent", headers=headers)
    chosen = client.post(
        A, json={"text": "Chosen entry about pairing", "dimension": DIM}, headers=headers
    ).json()
    client.post(A, json={"text": "Secret unchosen entry", "dimension": DIM}, headers=headers)
    _target(client, headers)
    before = (_count("achievements"), _count("growth_goals"), _count("assessments"))
    resp = client.post(
        f"{G}/suggestions", json={"dimension": DIM, "entry_ids": [chosen["id"]]}, headers=headers
    )
    assert resp.status_code == 200 and 2 <= len(resp.json()["steps"]) <= 3
    assert "Chosen entry about pairing" in rec.prompts[-1]
    assert "Secret unchosen entry" not in rec.prompts[-1]
    assert (_count("achievements"), _count("growth_goals"), _count("assessments")) == before


def test_suggestions_need_a_target_and_known_dimension_and_own_entries(app, sign_in, paid, rec):
    client, headers = paid
    assert (
        client.post(f"{G}/suggestions", json={"dimension": DIM}, headers=headers).status_code == 409
    )
    _target(client, headers)
    assert (
        client.post(f"{G}/suggestions", json={"dimension": "Nope"}, headers=headers).status_code
        == 422
    )
    other, xh = sign_in(app, "other@example.com", plan="paid")
    other.post(f"{A}/consent", headers=xh)
    eid = other.post(A, json={"text": "theirs", "dimension": DIM}, headers=xh).json()["id"]
    client.post(f"{A}/consent", headers=headers)
    r = client.post(
        f"{G}/suggestions", json={"dimension": DIM, "entry_ids": [eid]}, headers=headers
    )
    assert r.status_code == 404
    assert rec.prompts == []


def test_a_model_failure_returns_a_clean_error(paid, monkeypatch):
    class Bad(StubClient):
        def complete_json(self, *a, **k):
            return "not json"

    client, headers = paid
    _target(client, headers)
    monkeypatch.setattr("app.routes.api_growth.get_llm_client", lambda: Bad())
    assert (
        client.post(f"{G}/suggestions", json={"dimension": DIM}, headers=headers).status_code == 500
    )


def test_dump_and_erase_include_growth(paid):
    client, headers = paid
    _target(client, headers)
    client.post(f"{G}/goals", json={"dimension": DIM, "text": "Mentor one junior"}, headers=headers)
    with Session(engine) as s:
        data = admin.dump_user(s, "paid@example.com")
        assert data["growth"]["target_role"] == "senior_qa"
        assert data["growth"]["goals"][0]["text"] == "Mentor one junior"
        assert admin.erase_user(s, "paid@example.com")
    with Session(engine) as s:
        assert s.exec(select(GrowthGoal)).first() is None
        assert s.exec(select(UserPrefs)).first() is None

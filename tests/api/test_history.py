"""Saved results for paid accounts: entitlement gate, limits, privacy, isolation."""

from __future__ import annotations

import json
from datetime import date, timedelta

import pytest
from sqlalchemy import text
from sqlmodel import Session

from app.admin import set_plan
from app.db.models import User
from app.db.session import engine
from app.main import create_app
from tests.conftest import sign_in

QUOTE = "UNIQUE-QUOTE-from-the-self-report-5d2c"


def _result(band="Meets", **over):
    body = {
        "overall_band": band,
        "overall_summary": "Solid execution, thin on influence.",
        "trending": None,
        "dimensions": [
            {
                "dimension": "Technical execution",
                "band": band,
                "evidence": [QUOTE],
                "gap": "Lead more",
            },
            {"dimension": "Influence", "band": "Below", "evidence": [], "gap": None},
        ],
        "recommendations": ["Run a quality sync"],
    }
    body.update(over)
    return body


def _save(client, headers, **over):
    payload = {"result": _result(), "scorecard_role": "senior_qa"}
    payload.update(over)
    return client.post("/api/me/assessments", json=payload, headers=headers)


@pytest.fixture
def app():
    return create_app()


@pytest.fixture
def paid(app):
    return sign_in(app, "paid@example.com", plan="paid")


@pytest.fixture
def free(app):
    return sign_in(app, "free@example.com")


# ---- entitlement ---------------------------------------------------------------

ROUTES = [
    ("get", "/api/me/assessments"),
    ("post", "/api/me/assessments"),
    ("get", "/api/me/assessments/00000000-0000-0000-0000-000000000001"),
    ("patch", "/api/me/assessments/00000000-0000-0000-0000-000000000001"),
    ("delete", "/api/me/assessments/00000000-0000-0000-0000-000000000001"),
]


@pytest.mark.parametrize(("method", "path"), ROUTES)
def test_free_account_gets_403_and_nothing_is_stored(free, method, path):
    client, headers = free
    resp = getattr(client, method)(
        path, headers=headers, **({"json": {}} if method != "get" and method != "delete" else {})
    )
    assert resp.status_code == 403
    with engine.connect() as conn:
        assert conn.execute(text("SELECT COUNT(*) FROM assessments")).scalar() == 0


@pytest.mark.parametrize(("method", "path"), ROUTES)
def test_anonymous_gets_401(client, method, path):
    assert getattr(client, method)(path).status_code == 401


def test_upgrading_the_plan_unlocks_history(app, free):
    client, headers = free
    assert _save(client, headers).status_code == 403
    with Session(engine) as s:
        assert set_plan(s, "free@example.com", "paid")
    assert _save(client, headers).status_code == 201


def test_set_plan_unknown_email_returns_false():
    with Session(engine) as s:
        assert set_plan(s, "nobody@example.com", "paid") is False
        assert s.query(User).count() == 0


# ---- save / list ----------------------------------------------------------------


def test_save_returns_record_with_default_date(paid):
    client, headers = paid
    resp = _save(client, headers, label="After Q3 review")
    assert resp.status_code == 201
    body = resp.json()
    assert body["taken_at"] == date.today().isoformat()
    assert body["label"] == "After Q3 review"
    assert body["source"] == "live" and body["overall_band"] == "Meets"


def test_evidence_quotes_are_not_stored(paid):
    client, headers = paid
    assert QUOTE in json.dumps(_result())
    assert _save(client, headers).status_code == 201
    with engine.connect() as conn:
        rows = conn.execute(text("SELECT * FROM assessments")).fetchall()
    assert rows and all(QUOTE not in repr(r) for r in rows)
    listed = client.get("/api/me/assessments", headers=headers).json()
    assert all(d["evidence"] == [] for d in listed[0]["result"]["dimensions"])


def test_list_is_newest_first_and_filters(paid):
    client, headers = paid
    _save(client, headers, taken_at="2026-01-10", result=_result("Below"))
    _save(client, headers, taken_at="2026-06-10", result=_result("Meets"))
    _save(client, headers, taken_at="2026-03-10", scorecard_role="mid_qa")
    rows = client.get("/api/me/assessments", headers=headers).json()
    assert [r["taken_at"] for r in rows] == ["2026-06-10", "2026-03-10", "2026-01-10"]
    only_senior = client.get("/api/me/assessments?role=senior_qa", headers=headers).json()
    assert len(only_senior) == 2
    window = client.get(
        "/api/me/assessments?date_from=2026-02-01&date_to=2026-04-01", headers=headers
    ).json()
    assert [r["taken_at"] for r in window] == ["2026-03-10"]


def test_patch_label_and_date_then_delete(paid):
    client, headers = paid
    rid = _save(client, headers).json()["id"]
    patched = client.patch(
        f"/api/me/assessments/{rid}",
        json={"label": "Mid-year", "taken_at": "2026-05-05"},
        headers=headers,
    ).json()
    assert patched["label"] == "Mid-year" and patched["taken_at"] == "2026-05-05"
    assert client.delete(f"/api/me/assessments/{rid}", headers=headers).status_code == 204
    assert client.get("/api/me/assessments", headers=headers).json() == []
    assert client.get(f"/api/me/assessments/{rid}", headers=headers).status_code == 404


# ---- validation and limits -------------------------------------------------------------


def test_record_limit_returns_409_and_stores_nothing_more(paid, monkeypatch):
    monkeypatch.setattr("app.routes.api_history.MAX_RECORDS_PER_USER", 2)
    client, headers = paid
    assert _save(client, headers).status_code == 201
    assert _save(client, headers).status_code == 201
    assert _save(client, headers).status_code == 409
    assert len(client.get("/api/me/assessments", headers=headers).json()) == 2


def test_oversized_result_is_rejected(paid):
    client, headers = paid
    big = _result(recommendations=["x" * 2000] * 30)
    assert _save(client, headers, result=big).status_code == 413


@pytest.mark.parametrize(
    "over",
    [
        {"scorecard_role": "wizard"},
        {"taken_at": (date.today() + timedelta(days=1)).isoformat()},
        {"taken_at": "1999-12-31"},
        {"result": {"overall_band": "Great"}},
        {"label": "x" * 121},
    ],
)
def test_invalid_save_is_rejected_and_stores_nothing(paid, over):
    client, headers = paid
    assert _save(client, headers, **over).status_code == 422
    with engine.connect() as conn:
        assert conn.execute(text("SELECT COUNT(*) FROM assessments")).scalar() == 0


# ---- isolation ---------------------------------------------------------------------------


@pytest.mark.parametrize("method", ["get", "patch", "delete"])
def test_other_users_record_looks_missing_and_is_untouched(app, paid, method):
    owner, owner_h = paid
    rid = _save(owner, owner_h, label="mine").json()["id"]
    other, other_h = sign_in(app, "other@example.com", plan="paid")
    kwargs = {"json": {"label": "hacked"}} if method == "patch" else {}
    resp = getattr(other, method)(f"/api/me/assessments/{rid}", headers=other_h, **kwargs)
    assert resp.status_code == 404
    assert other.get("/api/me/assessments", headers=other_h).json() == []
    kept = owner.get(f"/api/me/assessments/{rid}", headers=owner_h).json()
    assert kept["label"] == "mine"


def test_assess_still_writes_nothing_for_a_paid_user(paid):
    client, headers = paid
    text_ = "word " * 100
    resp = client.post("/api/assess", json={"self_report": text_}, headers=headers)
    assert resp.status_code == 200
    with engine.connect() as conn:
        assert conn.execute(text("SELECT COUNT(*) FROM assessments")).scalar() == 0

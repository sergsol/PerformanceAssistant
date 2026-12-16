"""Data-access and erasure requests handled manually by the owner (app.admin dump / erase)."""

from __future__ import annotations

import json

import pytest
from sqlalchemy import func
from sqlmodel import Session, select

from app import admin
from app.db.models import Assessment, Identity, MagicLink, RefreshToken, User
from app.db.session import engine
from app.main import create_app


@pytest.fixture
def app():
    return create_app()


def _save(client, headers, label):
    result = {
        "overall_band": "Meets",
        "overall_summary": "ok",
        "trending": None,
        "dimensions": [{"dimension": "Autonomy", "band": "Meets", "evidence": [], "gap": None}],
        "recommendations": [],
    }
    r = client.post(
        "/api/me/assessments",
        json={"result": result, "scorecard_role": "senior_qa", "label": label},
        headers=headers,
    )
    assert r.status_code == 201, r.text


def _count(session, model):
    return session.exec(select(func.count()).select_from(model)).one()


def test_dump_contains_only_that_users_data(app, sign_in):
    a, ha = sign_in(app, "a@example.com", plan="paid")
    b, hb = sign_in(app, "b@example.com", plan="paid")
    _save(a, ha, "mine")
    _save(b, hb, "theirs")
    with Session(engine) as s:
        data = admin.dump_user(s, "A@Example.com")
    text = json.dumps(data)
    assert data["account"]["email"] == "a@example.com"
    assert [x["label"] for x in data["saved_assessments"]] == ["mine"]
    assert "b@example.com" not in text and "theirs" not in text
    assert "token_hash" not in text


def test_dump_unknown_email_returns_none():
    with Session(engine) as s:
        assert admin.dump_user(s, "nobody@example.com") is None


def test_erase_removes_every_row_of_that_user_only(app, sign_in):
    a, ha = sign_in(app, "a@example.com", plan="paid")
    b, hb = sign_in(app, "b@example.com", plan="paid")
    _save(a, ha, "mine")
    _save(b, hb, "theirs")
    with Session(engine) as s:
        assert admin.erase_user(s, "a@example.com") is True
    with Session(engine) as s:
        assert s.exec(select(User).where(User.email == "a@example.com")).first() is None
        assert [u.email for u in s.exec(select(User)).all()] == ["b@example.com"]
        assert _count(s, Assessment) == 1
        assert s.exec(select(MagicLink).where(MagicLink.email == "a@example.com")).first() is None
        remaining = {i.user_id for i in s.exec(select(Identity)).all()}
        assert len(remaining) == 1
        assert {t.user_id for t in s.exec(select(RefreshToken)).all()} == remaining


def test_erased_user_cannot_use_old_session(app, sign_in):
    a, ha = sign_in(app, "a@example.com", plan="paid")
    with Session(engine) as s:
        admin.erase_user(s, "a@example.com")
    assert a.get("/api/me", headers=ha).status_code == 401
    assert (
        a.post("/api/auth/refresh", headers={"Origin": "http://localhost:5173"}).status_code == 401
    )


def test_erase_unknown_email_returns_false():
    with Session(engine) as s:
        assert admin.erase_user(s, "nobody@example.com") is False


def test_cli_dump_and_erase(app, sign_in, capsys):
    sign_in(app, "a@example.com")
    assert admin.main(["dump", "a@example.com"]) == 0
    assert json.loads(capsys.readouterr().out)["account"]["email"] == "a@example.com"
    assert admin.main(["erase", "a@example.com"]) == 0
    assert admin.main(["erase", "a@example.com"]) == 1

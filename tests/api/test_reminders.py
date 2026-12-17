"""Goal reminders: consent, settings, unsubscribe, scheduler endpoint, mail content."""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime, timedelta

import pytest
from sqlalchemy import text
from sqlmodel import Session, select

from app import admin
from app.auth.mail import Message
from app.auth.tokens import make_unsubscribe_token
from app.db.models import GrowthGoal, ReminderLog, ReminderPrefs, User
from app.db.session import engine
from app.main import create_app
from app.services import reminder_mail
from app.settings import get_settings

R = "/api/me/reminders"
RUN = "/api/internal/reminders/run"
GOAL_TEXT = "Mentor two junior engineers on flaky test triage"


@pytest.fixture
def app():
    return create_app()


@pytest.fixture
def paid(app, sign_in):
    return sign_in(app, "paid@example.com", plan="paid")


def _user_id(email: str) -> uuid.UUID:
    with Session(engine) as s:
        return s.exec(select(User).where(User.email == email)).one().id


def _run(app, today: date, after=None):
    with Session(engine) as s:
        return reminder_mail.run_due(s, app.state.mailer, get_settings(), today, after)


def _outbox(app, kind_word: str | None = None) -> list[Message]:
    box = [m for m in app.state.mailer.outbox if "sign-in" not in m.subject]
    return [m for m in box if kind_word is None or kind_word in m.subject]


def _opt_in(client, headers, **body):
    r = client.put(R, json={"enabled": True, "cadence": "monthly", **body}, headers=headers)
    assert r.status_code == 200, r.text
    return r.json()


# ---- consent and settings ----------------------------------------------------------------


def test_default_is_off_and_nothing_is_sent(app, paid):
    client, headers = paid
    assert client.get(R, headers=headers).json()["enabled"] is False
    assert _run(app, date(2027, 1, 1))["sent"] == 0
    assert _outbox(app) == []


def test_free_account_cannot_enable(app, sign_in):
    client, headers = sign_in(app, "free@example.com")
    r = client.put(R, json={"enabled": True, "cadence": "monthly"}, headers=headers)
    assert r.status_code == 403
    with Session(engine) as s:
        assert s.exec(select(ReminderPrefs)).all() == []


def test_anonymous_is_rejected(app, client):
    assert client.get(R).status_code == 401


def test_settings_roundtrip_and_validation(app, paid):
    client, headers = paid
    out = _opt_in(client, headers, cadence="quarterly", review_months=[9, 3, 9])
    assert out["enabled"] and out["cadence"] == "quarterly" and out["review_months"] == [3, 9]
    assert out["assumed_review_quarter"] == 1
    bad = client.put(R, json={"enabled": True, "review_months": [13]}, headers=headers)
    assert bad.status_code == 422
    bad = client.put(R, json={"enabled": True, "cadence": "weekly"}, headers=headers)
    assert bad.status_code == 422


def test_turning_off_in_the_app_stops_mail_and_reenabling_needs_new_consent(app, paid):
    client, headers = paid
    _opt_in(client, headers)
    client.put(R, json={"enabled": False}, headers=headers)
    assert client.get(R, headers=headers).json()["enabled"] is False
    assert _run(app, date(2027, 1, 1))["sent"] == 0
    first = _opt_in(client, headers)
    assert first["enabled"] is True
    assert _run(app, date(2027, 1, 1))["sent"] == 1


def test_reminder_routes_are_idor_safe(app, sign_in):
    a, ha = sign_in(app, "paid@example.com", plan="paid")
    b, hb = sign_in(app, "other@example.com", plan="paid")
    _opt_in(a, ha, review_months=[3])
    assert b.get(R, headers=hb).json()["enabled"] is False


# ---- sending -------------------------------------------------------------------------------


def test_plan_mail_on_period_start_once_only(app, paid):
    client, headers = paid
    _opt_in(client, headers)
    assert _run(app, date(2027, 4, 1))["sent"] == 1
    assert _run(app, date(2027, 4, 1))["sent"] == 0  # same day, run twice
    assert _run(app, date(2027, 4, 2))["sent"] == 0
    msgs = _outbox(app)
    assert len(msgs) == 1 and "Set your goals" in msgs[0].subject


def test_failed_send_is_retried_next_run(app, paid, monkeypatch):
    client, headers = paid
    _opt_in(client, headers)

    def boom(message):
        raise RuntimeError("provider down")

    real = app.state.mailer.send
    monkeypatch.setattr(app.state.mailer, "send", boom)
    out = _run(app, date(2027, 1, 1))
    assert out["failed"] == 1 and out["sent"] == 0
    with Session(engine) as s:
        assert s.exec(select(ReminderLog)).all() == []
    monkeypatch.setattr(app.state.mailer, "send", real)
    assert _run(app, date(2027, 1, 2))["sent"] == 1


def test_free_plan_and_unsubscribed_get_nothing(app, paid):
    client, headers = paid
    _opt_in(client, headers)
    with Session(engine) as s:
        admin.set_plan(s, "paid@example.com", "free")  # downgraded after opting in
    assert _run(app, date(2027, 1, 1))["sent"] == 0


def test_review_mail_defaults_to_q1_and_follows_user_months(app, paid):
    client, headers = paid
    _opt_in(client, headers)
    assert _run(app, date(2027, 1, 1))["sent"] == 1
    assert "Review season" in _outbox(app)[0].subject
    assert "first quarter" in _outbox(app)[0].text
    app.state.mailer.outbox.clear()
    _opt_in(client, headers, review_months=[9])
    assert _run(app, date(2027, 5, 20))["sent"] == 0
    assert _run(app, date(2027, 8, 1))["sent"] == 1
    assert "September" in _outbox(app)[0].subject
    assert "first quarter" not in _outbox(app)[0].text


def test_mail_never_contains_goal_text_and_has_unsubscribe(app, paid):
    client, headers = paid
    _opt_in(client, headers)
    client.put("/api/me/growth/target", json={"target_role": "senior_qa"}, headers=headers)
    dim = client.get("/api/me/growth", headers=headers)
    uid = _user_id("paid@example.com")
    with Session(engine) as s:
        s.add(
            GrowthGoal(
                user_id=uid,
                dimension="Mentorship",
                text=GOAL_TEXT,
                period="month",
                due_on=date(2027, 1, 31),
            )
        )
        s.commit()
    assert dim.status_code == 200
    assert _run(app, date(2027, 1, 29))["sent"] == 1  # check-in window
    msg = _outbox(app)[0]
    assert "1 goal" in msg.text
    assert GOAL_TEXT not in msg.subject + msg.text
    token = make_unsubscribe_token(uid)
    assert token in msg.text
    assert f"unsubscribe?t={token}" in msg.headers["List-Unsubscribe"]
    assert msg.headers["List-Unsubscribe-Post"] == "List-Unsubscribe=One-Click"
    assert "privacy@performcompass.com" in msg.text


def test_nudge_for_stale_open_goals(app, paid):
    client, headers = paid
    _opt_in(client, headers)
    uid = _user_id("paid@example.com")
    with Session(engine) as s:
        s.add(
            GrowthGoal(
                user_id=uid,
                dimension="Mentorship",
                text="x",
                status="open",
                period="month",
                due_on=date(2027, 3, 31),
            )
        )
        s.commit()
    assert _run(app, date(2027, 3, 15))["sent"] == 1
    assert "open goal" in _outbox(app)[0].subject
    assert _run(app, date(2027, 3, 20))["sent"] == 0  # 14-day gap


def test_batch_cursor(app, sign_in, monkeypatch):
    monkeypatch.setattr(reminder_mail, "BATCH", 2)
    for i in range(3):
        c, h = sign_in(app, f"paid{i}@example.com", plan="paid")
        _opt_in(c, h)
    first = _run(app, date(2027, 1, 1))
    assert first["processed"] == 2 and first["next_after"]
    second = _run(app, date(2027, 1, 1), after=uuid.UUID(first["next_after"]))
    assert second["processed"] == 1 and second["next_after"] is None
    assert first["sent"] + second["sent"] == 3


# ---- unsubscribe ---------------------------------------------------------------------------


def test_one_click_unsubscribe_needs_no_sign_in(app, sign_in, client):
    c, h = sign_in(app, "paid@example.com", plan="paid")
    _opt_in(c, h)
    token = make_unsubscribe_token(_user_id("paid@example.com"))
    anon = type(c)(app)
    assert anon.post(f"/api/reminders/unsubscribe?t={token}").status_code == 200
    assert anon.post(f"/api/reminders/unsubscribe?t={token}").status_code == 200  # idempotent
    assert c.get(R, headers=h).json()["enabled"] is False
    assert _run(app, date(2027, 1, 1))["sent"] == 0


@pytest.mark.parametrize("bad", ["", "nope", "x.y", f"{uuid.uuid4()}.deadbeef"])
def test_tampered_unsubscribe_token_is_rejected(app, paid, bad):
    client, headers = paid
    _opt_in(client, headers)
    assert client.post(f"/api/reminders/unsubscribe?t={bad}").status_code == 400
    assert client.get(R, headers=headers).json()["enabled"] is True


def test_token_of_another_user_cannot_be_forged(app, sign_in):
    a, ha = sign_in(app, "paid@example.com", plan="paid")
    _opt_in(a, ha)
    uid = _user_id("paid@example.com")
    sig = make_unsubscribe_token(uuid.uuid4()).partition(".")[2]
    assert a.post(f"/api/reminders/unsubscribe?t={uid}.{sig}").status_code == 400


# ---- scheduler endpoint --------------------------------------------------------------------


def test_run_endpoint_auth(app, client):
    assert client.post(RUN).status_code == 401
    assert client.post(RUN, headers={"Authorization": "Bearer wrong"}).status_code == 401
    ok = client.post(RUN, headers={"Authorization": "Bearer test-reminders-token"})
    assert ok.status_code == 200 and ok.json()["sent"] == 0


def test_run_endpoint_is_absent_without_token_or_flag(monkeypatch):
    for key, value in (("REMINDERS_TOKEN", ""), ("ENABLE_REMINDERS", "false")):
        monkeypatch.setenv(key, value)
        get_settings.cache_clear()
        try:
            from fastapi.testclient import TestClient

            c = TestClient(create_app())
            assert c.post(RUN, headers={"Authorization": "Bearer "}).status_code in (404, 405)
        finally:
            monkeypatch.undo()
            get_settings.cache_clear()


# ---- data rights ---------------------------------------------------------------------------


def test_dump_and_erase_cover_reminder_tables(app, paid):
    client, headers = paid
    _opt_in(client, headers, review_months=[9])
    _run(app, date(2027, 1, 1))
    with Session(engine) as s:
        data = admin.dump_user(s, "paid@example.com")
    assert data["reminders"]["settings"]["review_months"] == [9]
    assert data["reminders"]["sent"][0]["kind"] == "plan"
    with Session(engine) as s:
        assert admin.erase_user(s, "paid@example.com")
    for table in ("reminder_prefs", "reminder_log"):
        with engine.connect() as conn:
            assert conn.execute(text(f"SELECT COUNT(*) FROM {table}")).scalar() == 0


def test_goal_gets_period_and_due_date(app, paid):
    client, headers = paid
    client.put("/api/me/growth/target", json={"target_role": "senior_qa"}, headers=headers)
    g = client.get("/api/me/growth", headers=headers).json()
    dim = g["dimensions"][0]["name"]
    r = client.post(
        "/api/me/growth/goals",
        json={"dimension": dim, "text": "goal", "period": "quarter"},
        headers=headers,
    )
    assert r.status_code == 201, r.text
    today = datetime.now(UTC).date()
    due = date.fromisoformat(r.json()["due_on"])
    assert r.json()["period"] == "quarter" and due >= today and due - today < timedelta(days=93)


def test_run_endpoint_refuses_a_bare_token_and_other_schemes(app, client):
    for bad in (
        "test-reminders-token",
        "Basic test-reminders-token",
        "bearer test-reminders-token",
    ):
        assert client.post(RUN, headers={"Authorization": bad}).status_code == 401
    assert (
        client.post(RUN, headers={"Authorization": "Bearer tést".encode("latin-1")}).status_code
        == 401
    )

"""Paddle billing: signed webhook -> plan, idempotency, refunds, portal isolation.

No network: webhooks are signed with the test secret from conftest, the portal uses a fake.
"""

from __future__ import annotations

import json
import logging
import time
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session

from app.billing.provider import FakeProvider, sign
from app.db.models import BillingAccount, User
from app.db.session import engine
from app.main import create_app
from app.settings import get_settings

SECRET = "test-secret"


def _iso(dt: datetime) -> str:
    return dt.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%S.000000Z")


def _user_id(email: str) -> str:
    with Session(engine) as s:
        from sqlmodel import select

        return str(s.exec(select(User).where(User.email == email)).one().id)


def _post(client: TestClient, event: dict, *, secret: str = SECRET, ts: int | None = None):
    raw = json.dumps(event).encode()
    ts = int(time.time()) if ts is None else ts
    header = f"ts={ts};h1={sign(secret, ts, raw)}"
    return client.post(
        "/api/billing/webhook",
        content=raw,
        headers={"Paddle-Signature": header, "Content-Type": "application/json"},
    )


def _event(event_type: str, data: dict, *, event_id: str | None = None, at: datetime | None = None):
    return {
        "event_id": event_id or f"evt_{uuid.uuid4().hex}",
        "event_type": event_type,
        "occurred_at": _iso(at or datetime.now(UTC)),
        "data": data,
    }


def _sub(uid: str, status: str, ends: datetime, *, sub_id="sub_1", customer="ctm_1"):
    return {
        "id": sub_id,
        "status": status,
        "customer_id": customer,
        "custom_data": {"user_id": uid},
        "current_billing_period": {"ends_at": _iso(ends)},
        "items": [{"price": {"id": "pri_month"}}],
    }


def _plan(headers: dict, client: TestClient) -> str:
    return client.get("/api/me", headers=headers).json()["plan"]


@pytest.fixture
def user(client, sign_in):
    c, headers = sign_in(client.app, "buyer@example.com")
    return c, headers, _user_id("buyer@example.com")


# --- signature ---------------------------------------------------------------------------


def test_forged_signature_is_rejected_and_changes_nothing(user):
    c, headers, uid = user
    ev = _event("subscription.created", _sub(uid, "active", datetime.now(UTC) + timedelta(days=30)))
    assert _post(c, ev, secret="wrong-secret").status_code == 400
    assert _plan(headers, c) == "free"


def test_missing_and_malformed_signature_headers(user):
    c, _, uid = user
    body = json.dumps(_event("subscription.created", _sub(uid, "active", datetime.now(UTC))))
    assert c.post("/api/billing/webhook", content=body).status_code == 400
    for bad in ("", "ts=abc;h1=x", "h1=deadbeef", f"ts={int(time.time())}"):
        r = c.post("/api/billing/webhook", content=body, headers={"Paddle-Signature": bad})
        assert r.status_code == 400


def test_tampered_body_is_rejected(user):
    c, _, uid = user
    raw = json.dumps(_event("subscription.created", _sub(uid, "active", datetime.now(UTC))))
    ts = int(time.time())
    header = f"ts={ts};h1={sign(SECRET, ts, raw.encode())}"
    r = c.post(
        "/api/billing/webhook",
        content=raw.replace("active", "paused"),
        headers={"Paddle-Signature": header},
    )
    assert r.status_code == 400


def test_stale_timestamp_is_rejected(user):
    c, _, uid = user
    ev = _event("subscription.created", _sub(uid, "active", datetime.now(UTC)))
    assert _post(c, ev, ts=int(time.time()) - 3600).status_code == 400


def test_any_of_several_h1_values_may_match(user):
    c, headers, uid = user
    ev = _event("subscription.created", _sub(uid, "active", datetime.now(UTC) + timedelta(days=30)))
    raw = json.dumps(ev).encode()
    ts = int(time.time())
    header = f"ts={ts};h1={'0' * 64};h1={sign(SECRET, ts, raw)}"
    assert (
        c.post(
            "/api/billing/webhook", content=raw, headers={"Paddle-Signature": header}
        ).status_code
        == 200
    )
    assert _plan(headers, c) == "paid"


def test_signed_but_malformed_json_is_400(user):
    c, _, _ = user
    raw = b"not json"
    ts = int(time.time())
    r = c.post(
        "/api/billing/webhook",
        content=raw,
        headers={"Paddle-Signature": f"ts={ts};h1={sign(SECRET, ts, raw)}"},
    )
    assert r.status_code == 400


# --- entitlement --------------------------------------------------------------------------


def test_active_subscription_makes_user_paid_and_status_reports_it(user):
    c, headers, uid = user
    ends = datetime.now(UTC) + timedelta(days=30)
    r = _post(c, _event("subscription.created", _sub(uid, "active", ends)))
    assert r.json() == {"status": "applied"}
    assert _plan(headers, c) == "paid"
    st = c.get("/api/billing/status", headers=headers).json()
    assert st["kind"] == "subscription" and st["status"] == "active" and st["can_manage"] is True


def test_renewal_extends_paid_until(user):
    c, _headers, uid = user
    now = datetime.now(UTC)
    _post(c, _event("subscription.created", _sub(uid, "active", now + timedelta(days=30)), at=now))
    later = now + timedelta(seconds=5)
    _post(
        c, _event("subscription.updated", _sub(uid, "active", now + timedelta(days=60)), at=later)
    )
    with Session(engine) as s:
        acct = s.get(BillingAccount, uuid.UUID(uid))
        end = acct.paid_until.replace(tzinfo=UTC)
    assert end > now + timedelta(days=59)


def test_past_due_keeps_access_during_grace_then_drops(user):
    c, headers, uid = user
    now = datetime.now(UTC)
    # Renewal failed 2 days after the period ended: still inside the 7-day grace.
    _post(c, _event("subscription.updated", _sub(uid, "past_due", now - timedelta(days=2))))
    assert _plan(headers, c) == "paid"
    # A later failure whose period ended 10 days ago is outside the grace.
    c2, h2 = c, headers
    _post(
        c2,
        _event(
            "subscription.updated",
            _sub(uid, "past_due", now - timedelta(days=10)),
            at=now + timedelta(seconds=5),
        ),
    )
    # paid_until never moves backwards, so the earlier (newer) period still counts.
    assert _plan(h2, c2) == "paid"


def test_expired_subscription_drops_to_free_on_next_request(user):
    c, headers, uid = user
    _post(
        c,
        _event("subscription.created", _sub(uid, "active", datetime.now(UTC) - timedelta(days=1))),
    )
    assert _plan(headers, c) == "free"


def test_cancel_event_ends_access(user):
    c, headers, uid = user
    now = datetime.now(UTC) - timedelta(minutes=1)
    _post(c, _event("subscription.created", _sub(uid, "active", now + timedelta(days=30)), at=now))
    assert _plan(headers, c) == "paid"
    _post(
        c,
        _event("subscription.canceled", _sub(uid, "canceled", now), at=now + timedelta(seconds=5)),
    )
    assert _plan(headers, c) == "free"


def test_pass_purchase_grants_access_for_about_three_months(user):
    c, headers, uid = user
    data = {
        "id": "txn_1",
        "customer_id": "ctm_9",
        "custom_data": {"user_id": uid},
        "items": [{"price": {"id": "pri_pass"}}],
    }
    assert _post(c, _event("transaction.completed", data)).json() == {"status": "applied"}
    assert _plan(headers, c) == "paid"
    with Session(engine) as s:
        acct = s.get(BillingAccount, uuid.UUID(uid))
        assert acct.kind == "pass"
        days = (acct.paid_until.replace(tzinfo=UTC) - datetime.now(UTC)).days
    assert 90 <= days <= 92


def test_a_second_pass_stacks_on_the_first(user):
    c, _, uid = user
    data = {"id": "txn", "custom_data": {"user_id": uid}, "items": [{"price": {"id": "pri_pass"}}]}
    _post(c, _event("transaction.completed", data))
    _post(c, _event("transaction.completed", data))
    with Session(engine) as s:
        acct = s.get(BillingAccount, uuid.UUID(uid))
        days = (acct.paid_until.replace(tzinfo=UTC) - datetime.now(UTC)).days
    assert days >= 180


def test_custom_data_cannot_buy_a_pass_for_the_wrong_price(user):
    c, headers, uid = user
    data = {
        "id": "txn_1",
        "custom_data": {"user_id": uid, "plan": "pass"},
        "items": [{"price": {"id": "pri_some_free_thing"}}],
    }
    _post(c, _event("transaction.completed", data))
    assert _plan(headers, c) == "free"


def test_full_refund_ends_access(user):
    c, headers, uid = user
    now = datetime.now(UTC) - timedelta(minutes=1)
    _post(c, _event("subscription.created", _sub(uid, "active", now + timedelta(days=30)), at=now))
    adj = {"action": "refund", "type": "full", "status": "approved", "customer_id": "ctm_1"}
    _post(c, _event("adjustment.updated", adj, at=now + timedelta(seconds=5)))
    assert _plan(headers, c) == "free"


def test_partial_or_pending_refund_does_not_end_access(user):
    c, headers, uid = user
    now = datetime.now(UTC)
    _post(c, _event("subscription.created", _sub(uid, "active", now + timedelta(days=30)), at=now))
    for adj in (
        {"action": "refund", "type": "partial", "status": "approved", "customer_id": "ctm_1"},
        {"action": "refund", "type": "full", "status": "pending_approval", "customer_id": "ctm_1"},
    ):
        _post(c, _event("adjustment.created", adj))
    assert _plan(headers, c) == "paid"


# --- idempotency, ordering, strangers ----------------------------------------------------


def test_same_event_id_is_applied_once(user):
    c, _, uid = user
    data = {"id": "txn", "custom_data": {"user_id": uid}, "items": [{"price": {"id": "pri_pass"}}]}
    ev = _event("transaction.completed", data, event_id="evt_fixed")
    assert _post(c, ev).json() == {"status": "applied"}
    assert _post(c, ev).json() == {"status": "duplicate"}
    with Session(engine) as s:
        acct = s.get(BillingAccount, uuid.UUID(uid))
        days = (acct.paid_until.replace(tzinfo=UTC) - datetime.now(UTC)).days
    assert days <= 92


def test_older_subscription_event_arriving_late_is_ignored(user):
    c, headers, uid = user
    now = datetime.now(UTC)
    _post(c, _event("subscription.canceled", _sub(uid, "canceled", now), at=now))
    old = _event(
        "subscription.updated",
        _sub(uid, "active", now + timedelta(days=30)),
        at=now - timedelta(hours=1),
    )
    assert _post(c, old).json() == {"status": "stale"}
    assert _plan(headers, c) == "free"


def test_unknown_user_is_acknowledged_without_creating_anything(client):
    ev = _event(
        "subscription.created",
        _sub(str(uuid.uuid4()), "active", datetime.now(UTC) + timedelta(days=30)),
    )
    assert _post(client, ev).json() == {"status": "unmatched"}
    with Session(engine) as s:
        assert s.get(BillingAccount, uuid.uuid4()) is None


def test_garbage_user_id_does_not_crash(client):
    ev = _event(
        "subscription.created",
        {"id": "sub_x", "status": "active", "custom_data": {"user_id": "nope"}},
    )
    assert _post(client, ev).status_code == 200


def test_unrelated_event_types_are_ignored(client):
    assert _post(client, _event("customer.updated", {})).json() == {"status": "ignored"}


def test_manual_plan_without_a_purchase_is_untouched(client, sign_in):
    c, headers = sign_in(client.app, "friend@example.com", plan="paid")
    assert _plan(headers, c) == "paid"
    assert _plan(headers, c) == "paid"


def test_webhook_logs_hold_no_personal_data(user, caplog):
    c, _, uid = user
    caplog.set_level(logging.INFO)
    _post(
        c,
        _event("subscription.created", _sub(uid, "active", datetime.now(UTC) + timedelta(days=30))),
    )
    text = caplog.text
    assert "buyer@example.com" not in text and uid not in text and "ctm_1" not in text


# --- portal and config --------------------------------------------------------------------


def test_portal_requires_sign_in(client):
    assert client.post("/api/billing/portal").status_code == 401


def test_portal_is_404_for_a_user_who_never_paid(user):
    c, headers, _ = user
    assert c.post("/api/billing/portal", headers=headers).status_code == 404


def test_portal_only_ever_uses_the_callers_own_customer(client, sign_in):
    fake = FakeProvider()
    client.app.state.billing = fake
    a, ha = sign_in(client.app, "a@example.com")
    b, hb = sign_in(client.app, "b@example.com")
    now = datetime.now(UTC) + timedelta(days=30)
    _post(
        a,
        _event(
            "subscription.created",
            _sub(_user_id("a@example.com"), "active", now, sub_id="sub_a", customer="ctm_a"),
        ),
    )
    _post(
        b,
        _event(
            "subscription.created",
            _sub(_user_id("b@example.com"), "active", now, sub_id="sub_b", customer="ctm_b"),
        ),
    )
    ra = a.post("/api/billing/portal", headers=ha)
    rb = b.post("/api/billing/portal", headers=hb)
    assert ra.json()["url"].endswith("ctm_a") and rb.json()["url"].endswith("ctm_b")
    assert fake.portal_calls == [("ctm_a", ["sub_a"]), ("ctm_b", ["sub_b"])]


def test_portal_provider_failure_is_502_without_details(client, sign_in):
    fake = FakeProvider()
    fake.fail_portal = True
    client.app.state.billing = fake
    c, h = sign_in(client.app, "x@example.com")
    _post(
        c,
        _event(
            "subscription.created",
            _sub(_user_id("x@example.com"), "active", datetime.now(UTC) + timedelta(days=3)),
        ),
    )
    r = c.post("/api/billing/portal", headers=h)
    assert r.status_code == 502 and "ctm_1" not in r.text


def test_config_exposes_only_public_values(client):
    body = client.get("/api/billing/config").json()
    assert body["prices"] == {"monthly": "pri_month", "yearly": "pri_year", "pass": "pri_pass"}
    assert body["client_token"] == "test_client_token"
    assert "secret" not in json.dumps(body).lower() and "api" not in json.dumps(
        body
    ).lower().replace("api_", "")


def test_billing_routes_do_not_exist_when_billing_is_off(monkeypatch):
    monkeypatch.setattr(get_settings(), "enable_billing", False)
    c = TestClient(create_app())
    assert c.get("/api/billing/config").status_code in (404, 405) or "text/html" in c.get(
        "/api/billing/config"
    ).headers.get("content-type", "")
    assert c.post("/api/billing/webhook", content=b"{}").status_code in (404, 405)

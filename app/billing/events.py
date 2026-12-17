"""Turns verified Paddle events into entitlement state. Pure data in, DB rows out; no network.

Rules: only webhook data grants access; price ids come from settings, never from the event's
custom data; every event id is processed once; stale subscription events are ignored.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from app.billing.access import PAID, refresh_plan
from app.db.models import BillingAccount, BillingEvent, User
from app.settings import Settings


def _parse(value: str | None) -> datetime | None:
    if not value:
        return None
    return aware(datetime.fromisoformat(value.replace("Z", "+00:00")))


def aware(dt: datetime | None) -> datetime | None:
    """SQLite returns naive datetimes; treat them as UTC."""
    if dt is not None and dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt


def _subscription_id(data: dict) -> str | None:
    if data.get("subscription_id"):
        return data["subscription_id"]
    return data["id"] if str(data.get("id", "")).startswith("sub_") else None


def _user_for(session: Session, data: dict) -> tuple[User | None, BillingAccount | None]:
    """The buyer: from the user id we put in checkout custom data, else from known provider ids."""
    raw = (data.get("custom_data") or {}).get("user_id")
    user = None
    if raw:
        try:
            user = session.get(User, uuid.UUID(str(raw)))
        except ValueError:
            user = None
    account = session.get(BillingAccount, user.id) if user else None
    if account is None:
        for column, value in (
            (BillingAccount.paddle_subscription_id, _subscription_id(data)),
            (BillingAccount.paddle_customer_id, data.get("customer_id")),
        ):
            if value:
                account = session.exec(select(BillingAccount).where(column == value)).first()
                if account:
                    user = session.get(User, account.user_id)
                    break
    return user, account


def _get_account(session: Session, user: User, account: BillingAccount | None) -> BillingAccount:
    if account is None:
        account = BillingAccount(user_id=user.id)
        session.add(account)
    return account


def _link_ids(account: BillingAccount, data: dict, is_subscription: bool) -> None:
    customer = data.get("customer_id")
    if customer:
        account.paddle_customer_id = customer
    sub = data.get("id") if is_subscription else data.get("subscription_id")
    if sub:
        account.paddle_subscription_id = sub


def handle_transaction_completed(
    session: Session, settings: Settings, data: dict, when: datetime
) -> str:
    prices = {
        (item.get("price") or {}).get("id") or item.get("price_id")
        for item in data.get("items") or []
    }
    user, account = _user_for(session, data)
    if user is None:
        return "unmatched"
    account = _get_account(session, user, account)
    _link_ids(account, data, is_subscription=False)
    if settings.paddle_price_pass and settings.paddle_price_pass in prices:
        base = max(when, aware(account.paid_until) or when)
        account.paid_until = base + timedelta(days=settings.billing_pass_days)
        account.grace_until = None
        account.kind = "pass"
        account.status = "active"
    account.updated_at = when
    refresh_plan(session, user)
    return "applied"


def handle_subscription(session: Session, settings: Settings, data: dict, when: datetime) -> str:
    user, account = _user_for(session, data)
    if user is None:
        return "unmatched"
    account = _get_account(session, user, account)
    last = aware(account.last_event_at)
    if last is not None and when < last:
        return "stale"
    _link_ids(account, data, is_subscription=True)
    status = data.get("status", "")
    period_end = _parse((data.get("current_billing_period") or {}).get("ends_at"))
    account.kind = "subscription"
    account.status = status
    if status in ("active", "trialing"):
        account.paid_until = period_end or account.paid_until
        account.grace_until = None
    elif status == "past_due":
        account.paid_until = max(
            filter(None, [aware(account.paid_until), period_end]), default=when
        )
        account.grace_until = account.paid_until + timedelta(days=settings.billing_grace_days)
    elif status == "paused":
        account.grace_until = None
    elif status == "canceled":
        account.paid_until = when
        account.grace_until = None
    account.last_event_at = when
    account.updated_at = when
    refresh_plan(session, user)
    return "applied"


def handle_adjustment(session: Session, settings: Settings, data: dict, when: datetime) -> str:
    if data.get("action") not in ("refund", "chargeback") or data.get("type") != "full":
        return "ignored"
    if data.get("status") != "approved":
        return "ignored"
    user, account = _user_for(session, data)
    if user is None or account is None:
        return "unmatched"
    account.paid_until = when
    account.grace_until = None
    account.status = "refunded"
    account.updated_at = when
    refresh_plan(session, user)
    return "applied"


def process_event(session: Session, settings: Settings, event: dict) -> str:
    """Apply one verified event once. Returns applied | duplicate | stale | unmatched | ignored."""
    event_id = str(event.get("event_id", ""))
    event_type = str(event.get("event_type", ""))
    when = _parse(event.get("occurred_at")) or datetime.now(UTC)
    if not event_id or not event_type:
        raise ValueError("event without id or type")
    if session.get(BillingEvent, event_id) is not None:
        return "duplicate"
    session.add(BillingEvent(event_id=event_id, event_type=event_type, occurred_at=when))
    data = event.get("data") or {}
    if event_type == "transaction.completed":
        outcome = handle_transaction_completed(session, settings, data, when)
    elif event_type.startswith("subscription."):
        outcome = handle_subscription(session, settings, data, when)
    elif event_type in ("adjustment.created", "adjustment.updated"):
        outcome = handle_adjustment(session, settings, data, when)
    else:
        outcome = "ignored"
    try:
        session.commit()
    except IntegrityError:  # a parallel delivery of the same event won the race
        session.rollback()
        return "duplicate"
    return outcome


__all__ = ["PAID", "aware", "process_event"]

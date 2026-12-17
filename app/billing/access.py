"""Derives the plan from billing state. Kept free of web imports so auth code can use it."""

from __future__ import annotations

from datetime import UTC, datetime

from sqlmodel import Session

from app.db.models import BillingAccount, User

PAID = "paid"


def access_until(account: BillingAccount) -> datetime | None:
    """Last moment of access: the grace date after a failed renewal, else paid_until."""
    end = account.grace_until or account.paid_until
    if end is not None and end.tzinfo is None:
        end = end.replace(tzinfo=UTC)
    return end


def refresh_plan(session: Session, user: User, now: datetime | None = None) -> bool:
    """Make `user.plan` match the purchase. Users with no billing record keep a manual plan.

    Returns True if the plan changed. Does not commit.
    """
    account = session.get(BillingAccount, user.id)
    if account is None:
        return False
    end = access_until(account)
    want = PAID if end is not None and (now or datetime.now(UTC)) < end else "free"
    if user.plan == want:
        return False
    user.plan = want
    session.add(user)
    return True

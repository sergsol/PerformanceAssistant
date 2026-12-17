"""Database models for the optional signed-in tier.

Privacy boundary (deliberate): we store the email, sign-in identifiers, session
tokens (hashed) and the results a paid user chose to save. We never store the
self-assessment text, IP addresses, user agents, names or photos. The anonymous
`/api/assess` path writes nothing.
"""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime

from sqlalchemy import JSON, Column, DateTime, Index, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlmodel import Field, SQLModel


def _utcnow() -> datetime:
    return datetime.now(UTC)


def _ts(**kw) -> Column:
    return Column(DateTime(timezone=True), **kw)


class User(SQLModel, table=True):
    __tablename__ = "users"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    # Always stored lower-cased (see normalize_email) so the unique index is case-insensitive.
    email: str = Field(index=True, unique=True, max_length=320)
    plan: str = Field(default="free", max_length=32)
    terms_version: str | None = Field(default=None, max_length=32)
    created_at: datetime = Field(default_factory=_utcnow, sa_column=_ts(nullable=False))
    last_login_at: datetime | None = Field(default=None, sa_column=_ts())


class Identity(SQLModel, table=True):
    """One way of signing in. A user may have several (Google and email)."""

    __tablename__ = "identities"
    __table_args__ = (UniqueConstraint("provider", "subject", name="uq_identity_provider_subject"),)

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    user_id: uuid.UUID = Field(foreign_key="users.id", index=True, ondelete="CASCADE")
    provider: str = Field(max_length=16)  # 'google' | 'email'
    subject: str = Field(max_length=320)


class MagicLink(SQLModel, table=True):
    """Single-use email sign-in token. Only its hash is stored; lives 15 minutes."""

    __tablename__ = "magic_links"

    token_hash: str = Field(primary_key=True, max_length=64)
    email: str = Field(index=True, max_length=320)
    expires_at: datetime = Field(sa_column=_ts(nullable=False))
    used_at: datetime | None = Field(default=None, sa_column=_ts())


class RefreshToken(SQLModel, table=True):
    """Server-side refresh tokens, rotated on use; a family is revoked on reuse."""

    __tablename__ = "refresh_tokens"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    user_id: uuid.UUID = Field(foreign_key="users.id", index=True, ondelete="CASCADE")
    family_id: uuid.UUID = Field(index=True)
    token_hash: str = Field(unique=True, max_length=64)
    expires_at: datetime = Field(sa_column=_ts(nullable=False))
    revoked_at: datetime | None = Field(default=None, sa_column=_ts())
    created_at: datetime = Field(default_factory=_utcnow, sa_column=_ts(nullable=False))


class Assessment(SQLModel, table=True):
    """A result the user explicitly saved. Holds the result only, never the input text."""

    __tablename__ = "assessments"
    __table_args__ = (Index("ix_assessments_user_taken", "user_id", "taken_at"),)

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    user_id: uuid.UUID = Field(foreign_key="users.id", ondelete="CASCADE")
    taken_at: date
    scorecard_role: str = Field(max_length=64)
    overall_band: str = Field(max_length=16)
    schema_version: int = Field(default=1)
    result: dict = Field(
        sa_column=Column(JSON().with_variant(JSONB(), "postgresql"), nullable=False)
    )
    source: str = Field(default="live", max_length=16)
    label: str | None = Field(default=None, max_length=120)
    created_at: datetime = Field(default_factory=_utcnow, sa_column=_ts(nullable=False))


def normalize_email(email: str) -> str:
    return email.strip().lower()


class CompanyProfile(SQLModel, table=True):
    """One optional description of the user's company (paid plan). Free text goes to the AI
    provider as context in assessments and is never logged."""

    __tablename__ = "company_profiles"

    user_id: uuid.UUID = Field(foreign_key="users.id", primary_key=True, ondelete="CASCADE")
    size_band: str | None = Field(default=None, max_length=32)
    stage: str | None = Field(default=None, max_length=32)
    team_structure: str | None = Field(default=None, max_length=300)
    evaluation: str | None = Field(default=None, max_length=500)
    description: str | None = Field(default=None, max_length=2000)
    updated_at: datetime = Field(default_factory=_utcnow, sa_column=_ts(nullable=False))


class UserPrefs(SQLModel, table=True):
    """Per-user flags: consent to store achievements, and when the prompt was dismissed."""

    __tablename__ = "user_prefs"

    user_id: uuid.UUID = Field(foreign_key="users.id", primary_key=True, ondelete="CASCADE")
    achievements_consent_at: datetime | None = Field(default=None, sa_column=_ts())
    prompt_dismissed_at: datetime | None = Field(default=None, sa_column=_ts())
    target_role: str | None = Field(default=None, max_length=64)


class Achievement(SQLModel, table=True):
    """What a paid user did and what changed because of it. Written by the user, only after
    they accepted storage; never sent to the AI unless they insert it into a self-assessment."""

    __tablename__ = "achievements"
    __table_args__ = (Index("ix_achievements_user_date", "user_id", "occurred_on"),)

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    user_id: uuid.UUID = Field(foreign_key="users.id", ondelete="CASCADE")
    occurred_on: date
    text: str = Field(max_length=1000)
    dimension: str | None = Field(default=None, max_length=120)
    impact_what: str | None = Field(default=None, max_length=300)
    impact_before: str | None = Field(default=None, max_length=100)
    impact_after: str | None = Field(default=None, max_length=100)
    created_at: datetime = Field(default_factory=_utcnow, sa_column=_ts(nullable=False))


class GrowthGoal(SQLModel, table=True):
    """A step the user adopted for one scorecard dimension of their target level."""

    __tablename__ = "growth_goals"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    user_id: uuid.UUID = Field(foreign_key="users.id", index=True, ondelete="CASCADE")
    dimension: str = Field(max_length=120)
    text: str = Field(max_length=300)
    status: str = Field(default="open", max_length=16)  # 'open' | 'done'
    period: str | None = Field(default=None, max_length=8)  # 'month' / 'quarter' / None
    due_on: date | None = Field(default=None)  # last day of the period
    created_at: datetime = Field(default_factory=_utcnow, sa_column=_ts(nullable=False))


class ReminderPrefs(SQLModel, table=True):
    """Opt-in to reminder mail. No row, or `unsubscribed_at` set, means never send."""

    __tablename__ = "reminder_prefs"

    user_id: uuid.UUID = Field(foreign_key="users.id", primary_key=True, ondelete="CASCADE")
    cadence: str = Field(max_length=16)  # 'monthly' | 'quarterly'
    consent_at: datetime = Field(sa_column=_ts(nullable=False))
    # Months (1-12) when the user's company runs performance reviews, e.g. [3, 9].
    # None = the user does not know; the app then assumes the first quarter.
    review_months: list[int] | None = Field(default=None, sa_column=Column(JSON, nullable=True))
    unsubscribed_at: datetime | None = Field(default=None, sa_column=_ts())


class ReminderLog(SQLModel, table=True):
    """Which reminder kinds were sent and when; holds no mail content. Makes sends idempotent."""

    __tablename__ = "reminder_log"
    __table_args__ = (UniqueConstraint("user_id", "kind", "period_key", name="uq_reminder_once"),)

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    user_id: uuid.UUID = Field(foreign_key="users.id", index=True, ondelete="CASCADE")
    kind: str = Field(max_length=16)  # 'plan' | 'checkin' | 'nudge'
    period_key: str = Field(max_length=16)  # e.g. 2026-12, 2026-Q4, or the nudge date
    sent_at: datetime = Field(default_factory=_utcnow, sa_column=_ts(nullable=False))


class BillingAccount(SQLModel, table=True):
    """What the payment provider told us about one user's purchase. No card or address data."""

    __tablename__ = "billing_accounts"

    user_id: uuid.UUID = Field(foreign_key="users.id", primary_key=True, ondelete="CASCADE")
    paddle_customer_id: str | None = Field(default=None, index=True, max_length=64)
    paddle_subscription_id: str | None = Field(default=None, index=True, max_length=64)
    kind: str = Field(default="subscription", max_length=16)  # 'subscription' | 'pass'
    status: str = Field(default="none", max_length=24)
    paid_until: datetime | None = Field(default=None, sa_column=_ts())
    grace_until: datetime | None = Field(default=None, sa_column=_ts())
    last_event_at: datetime | None = Field(default=None, sa_column=_ts())
    updated_at: datetime = Field(default_factory=_utcnow, sa_column=_ts(nullable=False))


class BillingEvent(SQLModel, table=True):
    """Provider events already processed (idempotency). The payload is deliberately not kept."""

    __tablename__ = "billing_events"

    event_id: str = Field(primary_key=True, max_length=64)
    event_type: str = Field(max_length=64)
    occurred_at: datetime = Field(sa_column=_ts(nullable=False))
    received_at: datetime = Field(default_factory=_utcnow, sa_column=_ts(nullable=False))

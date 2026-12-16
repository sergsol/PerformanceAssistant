"""Goal reminder settings (paid users), one-click unsubscribe, and the scheduler endpoint."""

from __future__ import annotations

import hmac
import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlmodel import Session, select

from app.auth.entitlements import require_achievements
from app.auth.tokens import make_unsubscribe_token, read_unsubscribe_token
from app.db.models import ReminderPrefs, User, normalize_email
from app.db.session import get_session
from app.services import reminder_mail
from app.settings import get_settings

router = APIRouter(tags=["reminders"])
# Included only when APP_ENV=test: lets UI tests open the unsubscribe page without a real mail.
test_router = APIRouter(prefix="/api", include_in_schema=False)


class ReminderSettings(BaseModel):
    enabled: bool
    cadence: str | None = None
    review_months: list[int] | None = None  # None = the user did not say
    assumed_review_quarter: int = 1  # shown as "we assume Q1" while review_months is empty


class ReminderSettingsIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    enabled: bool
    cadence: str = Field(default="monthly", pattern="^(monthly|quarterly)$")
    review_months: list[int] | None = Field(default=None, max_length=12)


def _view(prefs: ReminderPrefs | None) -> ReminderSettings:
    if prefs is None or prefs.unsubscribed_at is not None:
        return ReminderSettings(enabled=False)
    return ReminderSettings(
        enabled=True, cadence=prefs.cadence, review_months=prefs.review_months or None
    )


@router.get("/api/me/reminders", response_model=ReminderSettings)
def get_reminders(
    user: User = Depends(require_achievements), session: Session = Depends(get_session)
):
    return _view(session.get(ReminderPrefs, user.id))


@router.put("/api/me/reminders", response_model=ReminderSettings)
def put_reminders(
    body: ReminderSettingsIn,
    user: User = Depends(require_achievements),
    session: Session = Depends(get_session),
):
    months = sorted(set(body.review_months)) if body.review_months else None
    if months and not all(1 <= m <= 12 for m in months):
        raise HTTPException(status_code=422, detail="Months must be between 1 and 12")
    prefs = session.get(ReminderPrefs, user.id)
    now = datetime.now(UTC)
    if not body.enabled:
        if prefs is not None:
            prefs.unsubscribed_at = now
            session.add(prefs)
            session.commit()
        return ReminderSettings(enabled=False)
    if prefs is None:
        prefs = ReminderPrefs(user_id=user.id, cadence=body.cadence, consent_at=now)
    elif prefs.unsubscribed_at is not None:
        prefs.consent_at, prefs.unsubscribed_at = now, None  # a fresh, explicit opt-in
    prefs.cadence = body.cadence
    prefs.review_months = months
    session.add(prefs)
    session.commit()
    return _view(prefs)


@router.post("/api/reminders/unsubscribe")
def unsubscribe(t: str = "", session: Session = Depends(get_session)):
    """No sign-in: the signed token in the mail is the proof. Also serves RFC 8058 one-click."""
    user_id = read_unsubscribe_token(t)
    if user_id is None:
        raise HTTPException(status_code=400, detail="Invalid link")
    prefs = session.get(ReminderPrefs, user_id)
    if prefs is not None and prefs.unsubscribed_at is None:
        prefs.unsubscribed_at = datetime.now(UTC)
        session.add(prefs)
        session.commit()
    return {"status": "unsubscribed"}


@router.post("/api/internal/reminders/run", include_in_schema=False)
def run_reminders(
    request: Request, after: uuid.UUID | None = None, session: Session = Depends(get_session)
):
    """Called once a day by a scheduled workflow. Off (404) without a token configured."""
    settings = get_settings()
    token = settings.reminders_token
    if not token:
        raise HTTPException(status_code=404, detail="Not found")
    supplied = request.headers.get("authorization", "").removeprefix("Bearer ").strip()
    if not hmac.compare_digest(supplied, token):
        raise HTTPException(status_code=401, detail="Unauthorized")
    today = datetime.now(UTC).date()
    return reminder_mail.run_due(session, request.app.state.mailer, settings, today, after)


@test_router.get("/test/unsubscribe-token")
def test_unsubscribe_token(email: str, session: Session = Depends(get_session)):
    user = session.exec(select(User).where(User.email == normalize_email(email))).first()
    if user is None:
        raise HTTPException(status_code=404, detail="Not found")
    return {"token": make_unsubscribe_token(user.id)}

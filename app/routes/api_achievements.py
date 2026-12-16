"""Achievements log for paid accounts. Storage needs the user's explicit consent first."""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlmodel import Session, func, select

from app.auth.entitlements import require_achievements
from app.db.models import Achievement, User, UserPrefs
from app.db.session import get_session
from app.schemas.achievements import (
    MAX_ENTRIES_PER_USER,
    PROMPT_CADENCE_DAYS,
    AchievementIn,
    AchievementOut,
    AchievementsState,
)

router = APIRouter(prefix="/api/me/achievements", tags=["achievements"])


def _now() -> datetime:
    return datetime.now(UTC)


def _aware(dt: datetime | None) -> datetime | None:
    return dt if dt is None or dt.tzinfo else dt.replace(tzinfo=UTC)


def _out(row: Achievement) -> AchievementOut:
    return AchievementOut(
        id=row.id,
        occurred_on=row.occurred_on,
        text=row.text,
        dimension=row.dimension,
        impact_what=row.impact_what,
        impact_before=row.impact_before,
        impact_after=row.impact_after,
        has_impact=bool(row.impact_what or row.impact_before or row.impact_after),
        created_at=row.created_at,
    )


def _prefs(session: Session, user: User) -> UserPrefs:
    return session.get(UserPrefs, user.id) or UserPrefs(user_id=user.id)


def _require_consent(session: Session, user: User) -> None:
    if _prefs(session, user).achievements_consent_at is None:
        raise HTTPException(status_code=403, detail="Accept storage of achievements first.")


def _own(session: Session, user: User, entry_id: uuid.UUID) -> Achievement:
    row = session.get(Achievement, entry_id)
    if row is None or row.user_id != user.id:
        raise HTTPException(status_code=404, detail="Not found")
    return row


@router.get("/state", response_model=AchievementsState)
def state(user: User = Depends(require_achievements), session: Session = Depends(get_session)):
    prefs = _prefs(session, user)
    if prefs.achievements_consent_at is None:
        return AchievementsState(consented=False, prompt_due=False)
    cutoff = _now() - timedelta(days=PROMPT_CADENCE_DAYS)
    dismissed = _aware(prefs.prompt_dismissed_at)
    recent_entry = session.exec(
        select(func.count())
        .select_from(Achievement)
        .where(Achievement.user_id == user.id, Achievement.occurred_on >= cutoff.date())
    ).one()
    due = recent_entry == 0 and (dismissed is None or dismissed < cutoff)
    return AchievementsState(consented=True, prompt_due=due)


@router.post("/consent", response_model=AchievementsState)
def consent(user: User = Depends(require_achievements), session: Session = Depends(get_session)):
    prefs = _prefs(session, user)
    if prefs.achievements_consent_at is None:
        prefs.achievements_consent_at = _now()
        session.add(prefs)
        session.commit()
    return state(user, session)


@router.post("/prompt/dismiss", status_code=204)
def dismiss_prompt(
    user: User = Depends(require_achievements), session: Session = Depends(get_session)
):
    _require_consent(session, user)
    prefs = _prefs(session, user)
    prefs.prompt_dismissed_at = _now()
    session.add(prefs)
    session.commit()
    return Response(status_code=204)


@router.get("", response_model=list[AchievementOut])
def list_entries(
    date_from: date | None = None,
    date_to: date | None = None,
    user: User = Depends(require_achievements),
    session: Session = Depends(get_session),
):
    stmt = select(Achievement).where(Achievement.user_id == user.id)
    if date_from:
        stmt = stmt.where(Achievement.occurred_on >= date_from)
    if date_to:
        stmt = stmt.where(Achievement.occurred_on <= date_to)
    rows = session.exec(
        stmt.order_by(Achievement.occurred_on.desc(), Achievement.created_at.desc())
    ).all()
    return [_out(r) for r in rows]


@router.post("", response_model=AchievementOut, status_code=201)
def create_entry(
    body: AchievementIn,
    user: User = Depends(require_achievements),
    session: Session = Depends(get_session),
):
    _require_consent(session, user)
    count = session.exec(
        select(func.count()).select_from(Achievement).where(Achievement.user_id == user.id)
    ).one()
    if count >= MAX_ENTRIES_PER_USER:
        raise HTTPException(
            status_code=409, detail="Entry limit reached. Delete old entries first."
        )
    row = Achievement(
        user_id=user.id,
        occurred_on=body.occurred_on or date.today(),
        **body.model_dump(exclude={"occurred_on"}),
    )
    session.add(row)
    session.commit()
    session.refresh(row)
    return _out(row)


@router.put("/{entry_id}", response_model=AchievementOut)
def update_entry(
    entry_id: uuid.UUID,
    body: AchievementIn,
    user: User = Depends(require_achievements),
    session: Session = Depends(get_session),
):
    _require_consent(session, user)
    row = _own(session, user, entry_id)
    for k, v in body.model_dump(exclude={"occurred_on"}).items():
        setattr(row, k, v)
    if body.occurred_on:
        row.occurred_on = body.occurred_on
    session.add(row)
    session.commit()
    session.refresh(row)
    return _out(row)


@router.delete("/{entry_id}", status_code=204)
def delete_entry(
    entry_id: uuid.UUID,
    user: User = Depends(require_achievements),
    session: Session = Depends(get_session),
):
    row = _own(session, user, entry_id)
    session.delete(row)
    session.commit()
    return Response(status_code=204)

"""Growth plan for paid accounts: target level, adopted goals, and a computed gap view.

The gap view is computed on every request from the latest saved assessment and the log; only
the target level and the adopted goals are stored. Suggestions are stateless and run only when
the user asks for them."""

from __future__ import annotations

import logging
import uuid
from datetime import UTC, date, datetime, timedelta

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlmodel import Session, func, select

from app.auth.entitlements import require_achievements
from app.db.models import Achievement, Assessment, GrowthGoal, User, UserPrefs
from app.db.session import get_session
from app.routes.api import _check_rate_limit
from app.schemas.growth import (
    MAX_GOALS_PER_USER,
    DimensionView,
    EntryBrief,
    GoalIn,
    GoalOut,
    GoalPatch,
    GrowthView,
    Suggestions,
    SuggestRequest,
    TargetIn,
)
from app.scorecard.loader import load_scorecard
from app.services import growth as growth_service
from app.services import reminders as reminder_logic
from app.services.llm import get_llm_client

logger = logging.getLogger("growth")
router = APIRouter(prefix="/api/me/growth", tags=["growth"])
EVIDENCE_DAYS = 90


def _prefs(session: Session, user: User) -> UserPrefs:
    return session.get(UserPrefs, user.id) or UserPrefs(user_id=user.id)


def _aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


def _impact(a: Achievement) -> bool:
    return bool(a.impact_what or a.impact_before or a.impact_after)


def _latest_assessment(session: Session, user: User) -> Assessment | None:
    return session.exec(
        select(Assessment)
        .where(Assessment.user_id == user.id)
        .order_by(Assessment.taken_at.desc(), Assessment.created_at.desc())
    ).first()


def _own_goal(session: Session, user: User, goal_id: uuid.UUID) -> GrowthGoal:
    row = session.get(GrowthGoal, goal_id)
    if row is None or row.user_id != user.id:
        raise HTTPException(status_code=404, detail="Not found")
    return row


def _target_dimensions(target: str) -> list[dict]:
    return load_scorecard(target)["dimensions"]


@router.get("", response_model=GrowthView)
def get_growth(user: User = Depends(require_achievements), session: Session = Depends(get_session)):
    prefs = _prefs(session, user)
    consented = prefs.achievements_consent_at is not None
    target = prefs.target_role
    if not target:
        return GrowthView(
            target_role=None,
            target_title=None,
            assessment_date=None,
            consented=consented,
            dimensions=[],
        )
    card = load_scorecard(target)
    latest = _latest_assessment(session, user)
    bands = {}
    if latest is not None:
        bands = {d.get("dimension"): d.get("band") for d in latest.result.get("dimensions", [])}

    since = date.today() - timedelta(days=EVIDENCE_DAYS)
    entries = (
        session.exec(
            select(Achievement)
            .where(Achievement.user_id == user.id, Achievement.occurred_on >= since)
            .order_by(Achievement.occurred_on.desc(), Achievement.created_at.desc())
        ).all()
        if consented
        else []
    )
    goals = session.exec(
        select(GrowthGoal).where(GrowthGoal.user_id == user.id).order_by(GrowthGoal.created_at)
    ).all()
    all_entries = (
        session.exec(select(Achievement).where(Achievement.user_id == user.id)).all()
        if consented
        else []
    )

    views = []
    for dim in card["dimensions"]:
        name = dim["name"]
        mine = [e for e in entries if e.dimension == name]
        dim_goals = []
        for g in goals:
            if g.dimension != name:
                continue
            adopted = _aware(g.created_at)
            progress = sum(
                1 for e in all_entries if e.dimension == name and _aware(e.created_at) >= adopted
            )
            dim_goals.append(
                GoalOut(
                    id=g.id,
                    dimension=g.dimension,
                    text=g.text,
                    status=g.status,
                    created_at=g.created_at,
                    period=g.period,
                    due_on=g.due_on,
                    progress_entries=progress,
                )
            )
        views.append(
            DimensionView(
                name=name,
                current_band=bands.get(name),
                target_expectation=dim["meets"],
                evidence_missing=len(mine) == 0,
                entries_90d=len(mine),
                entries_without_impact_90d=sum(1 for e in mine if not _impact(e)),
                entries=[
                    EntryBrief(
                        id=e.id, occurred_on=e.occurred_on, text=e.text, has_impact=_impact(e)
                    )
                    for e in mine
                ],
                goals=dim_goals,
            )
        )
    return GrowthView(
        target_role=target,
        target_title=card["role"],
        assessment_date=latest.taken_at if latest else None,
        consented=consented,
        dimensions=views,
    )


@router.put("/target", response_model=GrowthView)
def set_target(
    body: TargetIn,
    user: User = Depends(require_achievements),
    session: Session = Depends(get_session),
):
    if body.target_role is not None:
        try:
            load_scorecard(body.target_role)
        except KeyError:
            raise HTTPException(status_code=422, detail="Unknown role/level") from None
    prefs = _prefs(session, user)
    changed = prefs.target_role != body.target_role
    prefs.target_role = body.target_role
    session.add(prefs)
    if changed:
        # Goals belong to the dimensions of one target level; a new target starts fresh.
        for g in session.exec(select(GrowthGoal).where(GrowthGoal.user_id == user.id)).all():
            session.delete(g)
    session.commit()
    return get_growth(user, session)


@router.post("/goals", response_model=GoalOut, status_code=201)
def add_goal(
    body: GoalIn,
    user: User = Depends(require_achievements),
    session: Session = Depends(get_session),
):
    target = _prefs(session, user).target_role
    if not target:
        raise HTTPException(status_code=409, detail="Choose a target level first.")
    if body.dimension not in {d["name"] for d in _target_dimensions(target)}:
        raise HTTPException(status_code=422, detail="Unknown dimension for the target level")
    count = session.exec(
        select(func.count()).select_from(GrowthGoal).where(GrowthGoal.user_id == user.id)
    ).one()
    if count >= MAX_GOALS_PER_USER:
        raise HTTPException(status_code=409, detail="Goal limit reached. Remove old goals first.")
    cadence = "quarterly" if body.period == "quarter" else "monthly"
    row = GrowthGoal(
        user_id=user.id,
        dimension=body.dimension,
        text=body.text,
        period=body.period,
        due_on=reminder_logic.period_bounds(cadence, datetime.now(UTC).date())[1],
    )
    session.add(row)
    session.commit()
    session.refresh(row)
    return GoalOut(
        id=row.id,
        dimension=row.dimension,
        text=row.text,
        status=row.status,
        created_at=row.created_at,
        period=row.period,
        due_on=row.due_on,
    )


@router.patch("/goals/{goal_id}", response_model=GoalOut)
def patch_goal(
    goal_id: uuid.UUID,
    body: GoalPatch,
    user: User = Depends(require_achievements),
    session: Session = Depends(get_session),
):
    row = _own_goal(session, user, goal_id)
    if body.text is not None:
        row.text = body.text.strip() or row.text
    if body.status is not None:
        row.status = body.status
    session.add(row)
    session.commit()
    session.refresh(row)
    return GoalOut(
        id=row.id,
        dimension=row.dimension,
        text=row.text,
        status=row.status,
        created_at=row.created_at,
        period=row.period,
        due_on=row.due_on,
    )


@router.delete("/goals/{goal_id}", status_code=204)
def delete_goal(
    goal_id: uuid.UUID,
    user: User = Depends(require_achievements),
    session: Session = Depends(get_session),
):
    session.delete(_own_goal(session, user, goal_id))
    session.commit()
    return Response(status_code=204)


@router.post("/suggestions", response_model=Suggestions)
def suggestions(
    body: SuggestRequest,
    request: Request,
    user: User = Depends(require_achievements),
    session: Session = Depends(get_session),
):
    """Button-triggered and stateless: nothing is written."""
    prefs = _prefs(session, user)
    target = prefs.target_role
    if not target:
        raise HTTPException(status_code=409, detail="Choose a target level first.")
    card = load_scorecard(target)
    dim = next((d for d in card["dimensions"] if d["name"] == body.dimension), None)
    if dim is None:
        raise HTTPException(status_code=422, detail="Unknown dimension for the target level")

    texts: list[str] = []
    if body.entry_ids:
        if prefs.achievements_consent_at is None:
            raise HTTPException(status_code=403, detail="Accept storage of achievements first.")
        for entry_id in body.entry_ids:
            row = session.get(Achievement, entry_id)
            if row is None or row.user_id != user.id:
                raise HTTPException(status_code=404, detail="Not found")
            effect = ", ".join(
                x for x in (row.impact_what, row.impact_before, row.impact_after) if x
            )
            texts.append(f"{row.text}" + (f" ({effect})" if effect else ""))

    current_band = None
    gap = None
    latest = _latest_assessment(session, user)
    if latest is not None:
        for d in latest.result.get("dimensions", []):
            if d.get("dimension") == body.dimension:
                current_band, gap = d.get("band"), d.get("gap")

    _check_rate_limit(request)
    prompt = growth_service.build_prompt(
        target_title=card["role"],
        dimension=body.dimension,
        expectation=dim["meets"],
        current_band=current_band,
        gap=gap,
        entries=texts,
    )
    try:
        steps = growth_service.suggest_steps(get_llm_client(), prompt)
    except httpx.HTTPStatusError as exc:
        logger.warning("LLM provider returned HTTP %s", exc.response.status_code)
        raise HTTPException(
            status_code=502, detail="The AI service is busy right now. Please try again."
        ) from None
    except Exception as exc:
        logger.warning("Suggestions failed: %s", type(exc).__name__)
        raise HTTPException(
            status_code=500, detail="Could not generate suggestions. Please try again."
        ) from None
    return Suggestions(steps=steps)

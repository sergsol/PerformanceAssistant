"""Saved results for paid accounts. Saving is an explicit call; /api/assess never writes."""

from __future__ import annotations

import json
import uuid
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlmodel import Session, func, select

from app.auth.entitlements import require_history
from app.db.models import Assessment, User
from app.db.session import get_session
from app.schemas.history import (
    MAX_RECORDS_PER_USER,
    MAX_RESULT_BYTES,
    SavedAssessment,
    SaveRequest,
    UpdateRequest,
    storable,
)
from app.scorecard.loader import load_scorecard

router = APIRouter(prefix="/api/me", tags=["history"])


def _out(row: Assessment) -> SavedAssessment:
    return SavedAssessment(
        id=row.id,
        taken_at=row.taken_at,
        scorecard_role=row.scorecard_role,
        overall_band=row.overall_band,
        label=row.label,
        source=row.source,
        created_at=row.created_at,
        result=row.result,
    )


def _own(session: Session, user: User, record_id: uuid.UUID) -> Assessment:
    row = session.get(Assessment, record_id)
    # Someone else's record looks exactly like a missing one.
    if row is None or row.user_id != user.id:
        raise HTTPException(status_code=404, detail="Not found")
    return row


@router.get("/assessments", response_model=list[SavedAssessment])
def list_assessments(
    role: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    limit: int = Query(default=200, ge=1, le=MAX_RECORDS_PER_USER),
    user: User = Depends(require_history),
    session: Session = Depends(get_session),
):
    stmt = select(Assessment).where(Assessment.user_id == user.id)
    if role:
        stmt = stmt.where(Assessment.scorecard_role == role)
    if date_from:
        stmt = stmt.where(Assessment.taken_at >= date_from)
    if date_to:
        stmt = stmt.where(Assessment.taken_at <= date_to)
    stmt = stmt.order_by(Assessment.taken_at.desc(), Assessment.created_at.desc()).limit(limit)
    return [_out(r) for r in session.exec(stmt)]


@router.post("/assessments", response_model=SavedAssessment, status_code=201)
def save_assessment(
    body: SaveRequest,
    user: User = Depends(require_history),
    session: Session = Depends(get_session),
):
    try:
        load_scorecard(body.scorecard_role)
    except KeyError:
        raise HTTPException(status_code=422, detail="Unknown role/level") from None
    data = storable(body.result)
    if len(json.dumps(data).encode()) > MAX_RESULT_BYTES:
        raise HTTPException(status_code=413, detail="Result is too large to save")
    count = session.exec(
        select(func.count()).select_from(Assessment).where(Assessment.user_id == user.id)
    ).one()
    if count >= MAX_RECORDS_PER_USER:
        raise HTTPException(status_code=409, detail="History is full (200 saved results)")
    row = Assessment(
        user_id=user.id,
        taken_at=body.taken_at or date.today(),
        scorecard_role=body.scorecard_role,
        overall_band=body.result.overall_band.value,
        result=data,
        label=body.label,
    )
    session.add(row)
    session.commit()
    session.refresh(row)
    return _out(row)


@router.get("/assessments/{record_id}", response_model=SavedAssessment)
def get_assessment(
    record_id: uuid.UUID,
    user: User = Depends(require_history),
    session: Session = Depends(get_session),
):
    return _out(_own(session, user, record_id))


@router.patch("/assessments/{record_id}", response_model=SavedAssessment)
def update_assessment(
    record_id: uuid.UUID,
    body: UpdateRequest,
    user: User = Depends(require_history),
    session: Session = Depends(get_session),
):
    row = _own(session, user, record_id)
    if "label" in body.model_fields_set:
        row.label = body.label
    if body.taken_at is not None:
        row.taken_at = body.taken_at
    session.add(row)
    session.commit()
    session.refresh(row)
    return _out(row)


@router.delete("/assessments/{record_id}", status_code=204)
def delete_assessment(
    record_id: uuid.UUID,
    user: User = Depends(require_history),
    session: Session = Depends(get_session),
):
    session.delete(_own(session, user, record_id))
    session.commit()
    return Response(status_code=204)

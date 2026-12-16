"""Company profile for paid accounts: one record per user, edit or clear any time."""

from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Response
from sqlmodel import Session

from app.auth.entitlements import require_company_profile
from app.db.models import CompanyProfile, User
from app.db.session import get_session
from app.schemas.company import CompanyProfileIn, CompanyProfileOut

router = APIRouter(prefix="/api/me", tags=["company"])

FIELDS = ("size_band", "stage", "team_structure", "evaluation", "description")


@router.get("/company", response_model=CompanyProfileOut)
def get_company(
    user: User = Depends(require_company_profile), session: Session = Depends(get_session)
):
    row = session.get(CompanyProfile, user.id)
    if row is None:
        return CompanyProfileOut()
    return CompanyProfileOut(**{f: getattr(row, f) for f in FIELDS})


@router.put("/company", response_model=CompanyProfileOut)
def put_company(
    body: CompanyProfileIn,
    user: User = Depends(require_company_profile),
    session: Session = Depends(get_session),
):
    row = session.get(CompanyProfile, user.id)
    if body.is_empty():
        if row is not None:
            session.delete(row)
            session.commit()
        return CompanyProfileOut()
    if row is None:
        row = CompanyProfile(user_id=user.id)
    for f in FIELDS:
        setattr(row, f, getattr(body, f))
    row.updated_at = datetime.now(UTC)
    session.add(row)
    session.commit()
    return CompanyProfileOut(**{f: getattr(row, f) for f in FIELDS})


@router.delete("/company", status_code=204)
def delete_company(
    user: User = Depends(require_company_profile), session: Session = Depends(get_session)
):
    row = session.get(CompanyProfile, user.id)
    if row is not None:
        session.delete(row)
        session.commit()
    return Response(status_code=204)

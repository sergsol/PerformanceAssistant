"""One place that decides what a plan may do. Payments come later; until then the owner
sets the plan with `python -m app.admin set-plan`."""

from __future__ import annotations

from fastapi import Depends, HTTPException, Request
from sqlmodel import Session

from app.auth.deps import get_current_user
from app.db.models import User
from app.db.session import get_session

PAID = "paid"


def can_save_history(user: User) -> bool:
    return user.plan == PAID


def require_history(user: User = Depends(get_current_user)) -> User:
    if not can_save_history(user):
        raise HTTPException(status_code=403, detail="History is part of the paid plan.")
    return user


def can_use_company_profile(user: User) -> bool:
    return user.plan == PAID


def require_company_profile(user: User = Depends(get_current_user)) -> User:
    if not can_use_company_profile(user):
        raise HTTPException(status_code=403, detail="The company profile is part of the paid plan.")
    return user


def require_achievements(user: User = Depends(get_current_user)) -> User:
    if user.plan != PAID:
        raise HTTPException(
            status_code=403, detail="The achievements log is part of the paid plan."
        )
    return user


def optional_user(request: Request, session: Session = Depends(get_session)) -> User | None:
    """The signed-in user if a valid access token is present, else None (never raises)."""
    try:
        return get_current_user(request, session)
    except HTTPException:
        return None

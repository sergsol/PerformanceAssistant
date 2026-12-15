"""One place that decides what a plan may do. Payments come later; until then the owner
sets the plan with `python -m app.admin set-plan`."""

from __future__ import annotations

from fastapi import Depends, HTTPException

from app.auth.deps import get_current_user
from app.db.models import User

PAID = "paid"


def can_save_history(user: User) -> bool:
    return user.plan == PAID


def require_history(user: User = Depends(get_current_user)) -> User:
    if not can_save_history(user):
        raise HTTPException(status_code=403, detail="History is part of the paid plan.")
    return user

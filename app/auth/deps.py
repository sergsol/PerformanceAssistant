from __future__ import annotations

import uuid

from fastapi import Depends, HTTPException, Request
from sqlmodel import Session

from app.auth.tokens import decode_access_token
from app.billing.access import refresh_plan
from app.db.models import User
from app.db.session import get_session


def get_current_user(request: Request, session: Session = Depends(get_session)) -> User:
    scheme, _, token = request.headers.get("authorization", "").partition(" ")
    # Only the Bearer scheme is accepted; a bare token in the header is refused.
    claims = decode_access_token(token.strip()) if scheme == "Bearer" and token.strip() else None
    if not claims:
        raise HTTPException(status_code=401, detail="Sign in required")
    try:
        user = session.get(User, uuid.UUID(claims["sub"]))
    except (KeyError, ValueError):
        user = None
    if user is None:
        raise HTTPException(status_code=401, detail="Sign in required")
    # A lapsed purchase drops the paid plan the next time the user is seen.
    if refresh_plan(session, user):
        session.commit()
    return user

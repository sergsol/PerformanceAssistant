from __future__ import annotations

import uuid

from fastapi import Depends, HTTPException, Request
from sqlmodel import Session

from app.auth.tokens import decode_access_token
from app.db.models import User
from app.db.session import get_session


def get_current_user(request: Request, session: Session = Depends(get_session)) -> User:
    token = request.headers.get("authorization", "").removeprefix("Bearer ").strip()
    claims = decode_access_token(token) if token else None
    if not claims:
        raise HTTPException(status_code=401, detail="Sign in required")
    try:
        user = session.get(User, uuid.UUID(claims["sub"]))
    except (KeyError, ValueError):
        user = None
    if user is None:
        raise HTTPException(status_code=401, detail="Sign in required")
    return user

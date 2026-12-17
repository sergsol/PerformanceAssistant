"""Optional sign-in: Google ID token or an emailed single-use link. No passwords."""

from __future__ import annotations

import logging
import re

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field
from sqlmodel import Session

from app.auth import service
from app.auth.deps import get_current_user
from app.auth.google import GoogleIdentity, verify_google_token
from app.auth.mail import Mailer, Message
from app.db.models import User, normalize_email
from app.db.session import get_session
from app.routes.api import client_ip
from app.settings import get_settings

logger = logging.getLogger("auth")
router = APIRouter(prefix="/api", tags=["auth"])
# Included only when APP_ENV=test; absent in production (see create_app and its test).
test_router = APIRouter(prefix="/api", include_in_schema=False)

COOKIE = "refresh_token"
EMAIL_RE = re.compile(r"^[^@\s]{1,64}@[^@\s]+\.[^@\s]{2,}$")


class GoogleBody(BaseModel):
    id_token: str = Field(min_length=10, max_length=4096)


class MagicRequestBody(BaseModel):
    email: str = Field(max_length=320)


class MagicVerifyBody(BaseModel):
    token: str = Field(min_length=10, max_length=200)


def get_google_verifier():
    return verify_google_token


def get_mailer(request: Request) -> Mailer:
    return request.app.state.mailer


def _user_json(user: User) -> dict:
    return {"email": user.email, "plan": user.plan}


def _set_cookie(response: Response, refresh: str) -> None:
    s = get_settings()
    response.set_cookie(
        COOKIE,
        refresh,
        max_age=s.refresh_token_ttl_days * 86400,
        httponly=True,
        secure=not s.debug and s.app_env != "test",
        samesite="lax",
        path="/api/auth",
    )


def _check_origin(request: Request) -> None:
    """Cookie-authenticated calls must come from our own site (CSRF defence)."""
    origin = request.headers.get("origin")
    if origin is None:
        return
    allowed = {o.strip() for o in get_settings().cors_origins.split(",") if o.strip()}
    if origin not in allowed:
        raise HTTPException(status_code=403, detail="Origin not allowed")


def _session_response(session: Session, user: User, response: Response) -> dict:
    access, refresh = service.issue_session(session, user)
    _set_cookie(response, refresh)
    return {"access_token": access, "user": _user_json(user)}


@router.post("/auth/google")
def auth_google(
    body: GoogleBody,
    response: Response,
    session: Session = Depends(get_session),
    verify=Depends(get_google_verifier),
):
    try:
        ident: GoogleIdentity = verify(body.id_token)
    except ValueError:
        raise HTTPException(status_code=401, detail="Google sign-in failed") from None
    if not ident.email_verified or not ident.email:
        raise HTTPException(status_code=401, detail="Google sign-in failed")
    user = service.find_or_create_user(session, "google", ident.subject, ident.email)
    return _session_response(session, user, response)


@router.post("/auth/magic/request", status_code=202)
def magic_request(
    body: MagicRequestBody,
    request: Request,
    session: Session = Depends(get_session),
    mailer: Mailer = Depends(get_mailer),
):
    email = normalize_email(body.email)
    if not EMAIL_RE.match(email):
        raise HTTPException(status_code=422, detail="Enter a valid email address")
    limiter = request.app.state.magic_limiter
    # Per-IP first: a flood of random addresses from one client must not create a new
    # per-address bucket for every request.
    if not limiter.allow(f"ip:{client_ip(request)}") or not limiter.allow(f"e:{email}"):
        raise HTTPException(status_code=429, detail="Too many requests. Try again later.")
    token = service.create_magic_link(session, email)
    link = f"{get_settings().frontend_url.rstrip('/')}/auth/confirm#token={token}"
    try:
        mailer.send(
            Message(
                to=email,
                subject="Your Perform Compass sign-in link",
                text=(
                    "Open this link to sign in. It works once and expires in "
                    f"{get_settings().magic_link_ttl_minutes} minutes:\n\n{link}\n\n"
                    "If you did not ask for it, ignore this email."
                ),
            )
        )
    except Exception as exc:  # never reveal delivery problems or addresses to the caller
        logger.warning("Magic link mail failed: %s", type(exc).__name__)
    # Identical answer for known and unknown addresses.
    return {"status": "sent"}


@router.post("/auth/magic/verify")
def magic_verify(
    body: MagicVerifyBody, response: Response, session: Session = Depends(get_session)
):
    email = service.consume_magic_link(session, body.token)
    if email is None:
        raise HTTPException(status_code=401, detail="This link is invalid or has expired")
    user = service.find_or_create_user(session, "email", email, email)
    return _session_response(session, user, response)


@router.post("/auth/refresh")
def auth_refresh(request: Request, response: Response, session: Session = Depends(get_session)):
    _check_origin(request)
    token = request.cookies.get(COOKIE)
    result = service.rotate_refresh(session, token) if token else None
    if result is None:
        response.delete_cookie(COOKIE, path="/api/auth")
        raise HTTPException(status_code=401, detail="Sign in required")
    user, access, refresh = result
    _set_cookie(response, refresh)
    return {"access_token": access, "user": _user_json(user)}


@router.post("/auth/logout", status_code=204)
def auth_logout(request: Request, response: Response, session: Session = Depends(get_session)):
    _check_origin(request)
    token = request.cookies.get(COOKIE)
    if token:
        service.revoke_by_token(session, token)
    response.delete_cookie(COOKIE, path="/api/auth")


@router.get("/me")
def me(user: User = Depends(get_current_user)):
    return _user_json(user)


@test_router.get("/test/outbox")
def test_outbox(request: Request):
    """Mail outbox for tests. Only exists when APP_ENV=test (see create_app)."""
    return [m.__dict__ for m in request.app.state.mailer.outbox]


class _SetPlan(BaseModel):
    email: str
    plan: str = Field(pattern="^(free|paid)$")


@test_router.post("/test/set-plan")
def test_set_plan(body: _SetPlan, session: Session = Depends(get_session)):
    """Lets UI tests switch an account to the paid plan. Only exists when APP_ENV=test."""
    from app.admin import set_plan

    if not set_plan(session, body.email, body.plan):
        raise HTTPException(status_code=404, detail="No such account")
    return {"status": "ok"}

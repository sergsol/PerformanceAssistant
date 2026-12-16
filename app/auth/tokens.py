"""Token helpers: random tokens, hashing, and short-lived access JWTs."""

from __future__ import annotations

import hashlib
import hmac
import secrets
import uuid
from datetime import UTC, datetime, timedelta

import jwt

from app.settings import get_settings

ALGORITHM = "HS256"


def new_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def create_access_token(user_id: uuid.UUID, auth_time: datetime) -> str:
    s = get_settings()
    now = datetime.now(UTC)
    payload = {
        "sub": str(user_id),
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=s.access_token_ttl_minutes)).timestamp()),
        "auth_time": int(auth_time.timestamp()),
    }
    return jwt.encode(payload, s.secret_key, algorithm=ALGORITHM)


def decode_access_token(token: str) -> dict | None:
    try:
        return jwt.decode(
            token,
            get_settings().secret_key,
            algorithms=[ALGORITHM],
            options={"require": ["exp", "iat", "sub"]},  # a token without an expiry is refused
        )
    except jwt.PyJWTError:
        return None


def make_unsubscribe_token(user_id: uuid.UUID) -> str:
    """Stateless, signed with SECRET_KEY. It can only switch reminders off for that user."""
    sig = hmac.new(
        get_settings().secret_key.encode(), f"unsubscribe|{user_id}".encode(), hashlib.sha256
    ).hexdigest()
    return f"{user_id}.{sig}"


def read_unsubscribe_token(token: str) -> uuid.UUID | None:
    uid_part, _, sig = token.partition(".")
    try:
        user_id = uuid.UUID(uid_part)
    except ValueError:
        return None
    expected = make_unsubscribe_token(user_id).partition(".")[2]
    return user_id if hmac.compare_digest(sig, expected) else None

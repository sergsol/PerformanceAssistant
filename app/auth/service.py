"""Sign-in and session logic. Routes stay thin; everything here is testable without HTTP."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import update
from sqlmodel import Session, select

from app.auth.tokens import create_access_token, hash_token, new_token
from app.db.models import Identity, MagicLink, RefreshToken, User, normalize_email
from app.settings import get_settings


def _now() -> datetime:
    return datetime.now(UTC)


def _aware(dt: datetime) -> datetime:
    # SQLite returns naive datetimes; treat them as UTC.
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


def create_magic_link(session: Session, email: str) -> str:
    token = new_token()
    ttl = timedelta(minutes=get_settings().magic_link_ttl_minutes)
    session.add(
        MagicLink(
            token_hash=hash_token(token), email=normalize_email(email), expires_at=_now() + ttl
        )
    )
    session.commit()
    return token


def consume_magic_link(session: Session, token: str) -> str | None:
    """Return the link's email if the token is valid, and mark it used. Single use.

    The claim is one conditional UPDATE, so two simultaneous requests with the same token cannot
    both succeed (a read-then-write check would let them).
    """
    token_hash = hash_token(token)
    link = session.get(MagicLink, token_hash)
    if link is None or link.used_at is not None or _aware(link.expires_at) <= _now():
        return None
    claimed = session.execute(
        update(MagicLink)
        .where(MagicLink.token_hash == token_hash, MagicLink.used_at.is_(None))
        .values(used_at=_now())
    )
    session.commit()
    if claimed.rowcount != 1:
        return None
    return link.email


def find_or_create_user(session: Session, provider: str, subject: str, email: str) -> User:
    email = normalize_email(email)
    identity = session.exec(
        select(Identity).where(Identity.provider == provider, Identity.subject == subject)
    ).first()
    if identity is not None:
        return session.get(User, identity.user_id)
    user = session.exec(select(User).where(User.email == email)).first()
    if user is None:
        user = User(email=email)
        session.add(user)
        session.flush()
    session.add(Identity(user_id=user.id, provider=provider, subject=subject))
    session.commit()
    session.refresh(user)
    return user


def issue_session(
    session: Session, user: User, family_id: uuid.UUID | None = None
) -> tuple[str, str]:
    """Create an access token and a fresh refresh token. Returns (access, refresh)."""
    s = get_settings()
    now = _now()
    refresh = new_token()
    session.add(
        RefreshToken(
            user_id=user.id,
            family_id=family_id or uuid.uuid4(),
            token_hash=hash_token(refresh),
            expires_at=now + timedelta(days=s.refresh_token_ttl_days),
        )
    )
    if family_id is None:
        user.last_login_at = now
        session.add(user)
    session.commit()
    return create_access_token(user.id, user.last_login_at or now), refresh


def rotate_refresh(session: Session, refresh: str) -> tuple[User, str, str] | None:
    """Exchange a refresh token for a new pair. Reusing a rotated token revokes its family."""
    row = session.exec(
        select(RefreshToken).where(RefreshToken.token_hash == hash_token(refresh))
    ).first()
    if row is None:
        return None
    if _aware(row.expires_at) <= _now():
        return None
    if row.revoked_at is not None:
        grace = timedelta(seconds=get_settings().refresh_reuse_grace_seconds)
        if _now() - _aware(row.revoked_at) > grace:
            revoke_family(session, row.family_id)  # replay of an old token: kill the family
            return None
        # Raced with a rotation we just did (two tabs, quick reload): allow it once more.
    else:
        row.revoked_at = _now()
        session.add(row)
    user = session.get(User, row.user_id)
    session.commit()
    access, new_refresh = issue_session(session, user, family_id=row.family_id)
    return user, access, new_refresh


def revoke_family(session: Session, family_id: uuid.UUID) -> None:
    # Stamped just past the reuse grace so a revoked family can never be used again,
    # unlike a token that was only rotated a moment ago.
    now = _now() - timedelta(seconds=get_settings().refresh_reuse_grace_seconds + 1)
    for row in session.exec(select(RefreshToken).where(RefreshToken.family_id == family_id)):
        if row.revoked_at is None:
            row.revoked_at = now
            session.add(row)
    session.commit()


def revoke_by_token(session: Session, refresh: str) -> None:
    row = session.exec(
        select(RefreshToken).where(RefreshToken.token_hash == hash_token(refresh))
    ).first()
    if row is not None:
        revoke_family(session, row.family_id)

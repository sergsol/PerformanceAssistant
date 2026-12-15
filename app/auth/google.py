"""Google ID-token verification, isolated so tests can override it."""

from __future__ import annotations

from dataclasses import dataclass

from app.settings import get_settings


@dataclass
class GoogleIdentity:
    subject: str
    email: str
    email_verified: bool


def verify_google_token(token: str) -> GoogleIdentity:
    """Raise ValueError when the token is invalid (signature, audience, expiry)."""
    from google.auth.transport import requests as g_requests
    from google.oauth2 import id_token

    client_id = get_settings().google_client_id
    if not client_id:
        raise ValueError("Google sign-in is not configured")
    info = id_token.verify_oauth2_token(token, g_requests.Request(), client_id)
    return GoogleIdentity(
        subject=info["sub"],
        email=info.get("email", ""),
        email_verified=bool(info.get("email_verified")),
    )

"""Strict parsing and checking of service tokens (metrics, scheduled reminders)."""

from __future__ import annotations

import hmac

from fastapi import Request


def bearer_token(request: Request) -> str:
    """The token from `Authorization: Bearer <token>`; empty when absent or another scheme."""
    scheme, _, token = request.headers.get("authorization", "").partition(" ")
    return token.strip() if scheme == "Bearer" else ""


def token_matches(request: Request, expected: str) -> bool:
    """Constant-time check of a service token. False when none is configured or supplied.

    Compared as bytes: `hmac.compare_digest` raises TypeError on non-ASCII str, which would
    turn a crafted header into a 500.
    """
    supplied = bearer_token(request)
    if not expected or not supplied:
        return False
    return hmac.compare_digest(supplied.encode(), expected.encode())

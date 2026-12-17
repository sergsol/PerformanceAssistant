"""Payment provider boundary. Paddle is the real one; the fake is for tests and local runs.

Signature check (documented by Paddle): the `Paddle-Signature` header is `ts=<unix>;h1=<hex>`;
h1 is HMAC-SHA256 over `<ts>:<raw body>` keyed with the notification destination's secret.
"""

from __future__ import annotations

import hashlib
import hmac
import time
from typing import Protocol

import httpx

from app.settings import Settings

API_BASE = {"sandbox": "https://sandbox-api.paddle.com", "production": "https://api.paddle.com"}


class BillingError(Exception):
    """The provider could not be reached or refused the request."""


class BillingProvider(Protocol):
    def verify_webhook(self, raw_body: bytes, signature_header: str | None) -> bool: ...

    def create_portal_session(self, customer_id: str, subscription_ids: list[str]) -> str: ...


def parse_signature(header: str) -> tuple[int, list[str]] | None:
    ts: int | None = None
    sigs: list[str] = []
    for part in header.split(";"):
        key, _, value = part.strip().partition("=")
        if key == "ts" and value.isdigit():
            ts = int(value)
        elif key == "h1" and value:
            sigs.append(value)
    if ts is None or not sigs:
        return None
    return ts, sigs


def sign(secret: str, ts: int, raw_body: bytes) -> str:
    """Compute h1; also used by tests to build valid payloads."""
    return hmac.new(secret.encode(), f"{ts}:".encode() + raw_body, hashlib.sha256).hexdigest()


def verify_signature(
    secret: str,
    raw_body: bytes,
    header: str | None,
    tolerance_seconds: int,
    now: float | None = None,
) -> bool:
    if not secret or not header:
        return False
    parsed = parse_signature(header)
    if parsed is None:
        return False
    ts, sigs = parsed
    if abs((now if now is not None else time.time()) - ts) > tolerance_seconds:
        return False
    expected = sign(secret, ts, raw_body)
    return any(hmac.compare_digest(expected, s) for s in sigs)


class PaddleProvider:
    def __init__(self, settings: Settings):
        self._s = settings

    def verify_webhook(self, raw_body: bytes, signature_header: str | None) -> bool:
        return verify_signature(
            self._s.paddle_webhook_secret,
            raw_body,
            signature_header,
            self._s.webhook_tolerance_seconds,
        )

    def create_portal_session(self, customer_id: str, subscription_ids: list[str]) -> str:
        base = API_BASE.get(self._s.paddle_env, API_BASE["sandbox"])
        url = f"{base}/customers/{customer_id}/portal-sessions"
        try:
            resp = httpx.post(
                url,
                json={"subscription_ids": subscription_ids[:25]},
                headers={"Authorization": f"Bearer {self._s.paddle_api_key}"},
                timeout=10,
            )
            resp.raise_for_status()
            return resp.json()["data"]["urls"]["general"]["overview"]
        except (httpx.HTTPError, KeyError, ValueError) as exc:
            # Never include the response body or ids in the error: they are personal data.
            raise BillingError(type(exc).__name__) from exc


class FakeProvider:
    """No network. Accepts signatures made with `secret`; returns a canned portal link."""

    def __init__(self, secret: str = "test-secret", tolerance_seconds: int = 300):
        self.secret = secret
        self.tolerance = tolerance_seconds
        self.portal_calls: list[tuple[str, list[str]]] = []
        self.fail_portal = False

    def verify_webhook(self, raw_body: bytes, signature_header: str | None) -> bool:
        return verify_signature(self.secret, raw_body, signature_header, self.tolerance)

    def create_portal_session(self, customer_id: str, subscription_ids: list[str]) -> str:
        self.portal_calls.append((customer_id, subscription_ids))
        if self.fail_portal:
            raise BillingError("fake failure")
        return f"https://portal.example.test/{customer_id}"


def build_provider(settings: Settings) -> BillingProvider:
    return PaddleProvider(settings)

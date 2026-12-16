"""Access-token and route-protection security checks.

Covers what a stolen, forged or stale bearer token must never do, and that no account route can
be reached without one. The route list is read from the mounted routers, so a new `/api/me/*`
endpoint is covered automatically (and fails here if someone forgets to protect it).
"""

from __future__ import annotations

import base64
import json
import uuid
from datetime import UTC, datetime, timedelta

import jwt
import pytest
from sqlmodel import Session

from app import admin
from app.db.session import engine
from app.main import create_app
from app.routes import api_achievements, api_auth, api_company, api_growth, api_history
from app.settings import get_settings

ME_ROUTERS = (api_history, api_growth, api_achievements, api_company, api_auth)


def _me_routes() -> list[tuple[str, str]]:
    found = {("GET", "/api/me")}
    for module in ME_ROUTERS:
        for route in module.router.routes:
            if route.path.startswith("/api/me/"):
                found |= {(m, route.path) for m in route.methods - {"HEAD", "OPTIONS"}}
    return sorted(found)


ROUTES = _me_routes()


@pytest.fixture
def app():
    return create_app()


def _url(path: str) -> str:
    return (
        path.replace("{record_id}", str(uuid.uuid4()))
        .replace("{goal_id}", str(uuid.uuid4()))
        .replace("{entry_id}", str(uuid.uuid4()))
    )


def _claims(sub: str | uuid.UUID, **over) -> dict:
    now = datetime.now(UTC)
    claims = {
        "sub": str(sub),
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=5)).timestamp()),
    }
    claims.update(over)
    return claims


def _b64(data: dict) -> str:
    raw = json.dumps(data, separators=(",", ":")).encode()
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def test_the_route_list_is_not_empty():
    assert len(ROUTES) >= 20


@pytest.mark.parametrize(("method", "path"), ROUTES)
def test_every_account_route_refuses_anonymous_callers(client, method, path):
    resp = client.request(method, _url(path), json={})
    assert resp.status_code == 401, f"{method} {path} -> {resp.status_code}"


@pytest.mark.parametrize(("method", "path"), ROUTES)
def test_every_account_route_refuses_a_garbage_token(client, method, path):
    resp = client.request(method, _url(path), json={}, headers={"Authorization": "Bearer nope"})
    assert resp.status_code == 401, f"{method} {path} -> {resp.status_code}"


def test_token_signed_with_another_key_is_refused(client, sign_in, app):
    _, headers = sign_in(app, "victim@example.com")
    sub = jwt.decode(headers["Authorization"].split()[1], options={"verify_signature": False})[
        "sub"
    ]
    forged = jwt.encode(_claims(sub), "attacker-key-attacker-key-attacker-key", algorithm="HS256")
    assert client.get("/api/me", headers={"Authorization": f"Bearer {forged}"}).status_code == 401


def test_alg_none_token_is_refused(client, sign_in, app):
    _, headers = sign_in(app, "victim@example.com")
    sub = jwt.decode(headers["Authorization"].split()[1], options={"verify_signature": False})[
        "sub"
    ]
    unsigned = f"{_b64({'alg': 'none', 'typ': 'JWT'})}.{_b64(_claims(sub))}."
    assert client.get("/api/me", headers={"Authorization": f"Bearer {unsigned}"}).status_code == 401


def test_token_with_a_different_algorithm_is_refused(client, sign_in, app):
    _, headers = sign_in(app, "victim@example.com")
    sub = jwt.decode(headers["Authorization"].split()[1], options={"verify_signature": False})[
        "sub"
    ]
    other_alg = jwt.encode(_claims(sub), get_settings().secret_key * 2, algorithm="HS512")
    assert (
        client.get("/api/me", headers={"Authorization": f"Bearer {other_alg}"}).status_code == 401
    )


def test_tampered_payload_is_refused(client, sign_in, app):
    _, headers = sign_in(app, "victim@example.com")
    token = headers["Authorization"].split()[1]
    head, _, sig = token.split(".")
    payload = _b64(_claims(uuid.uuid4()))
    tampered = f"{head}.{payload}.{sig}"
    assert client.get("/api/me", headers={"Authorization": f"Bearer {tampered}"}).status_code == 401


def test_token_without_expiry_is_refused(client, sign_in, app):
    _, headers = sign_in(app, "victim@example.com")
    sub = jwt.decode(headers["Authorization"].split()[1], options={"verify_signature": False})[
        "sub"
    ]
    no_exp = jwt.encode({"sub": sub, "iat": 1}, get_settings().secret_key, algorithm="HS256")
    assert client.get("/api/me", headers={"Authorization": f"Bearer {no_exp}"}).status_code == 401


@pytest.mark.parametrize("sub", ["not-a-uuid", "", "1", str(uuid.uuid4())])
def test_validly_signed_token_for_an_unknown_subject_is_refused(client, sub):
    token = jwt.encode(_claims(sub), get_settings().secret_key, algorithm="HS256")
    assert client.get("/api/me", headers={"Authorization": f"Bearer {token}"}).status_code == 401


def test_a_token_stops_working_once_the_account_is_erased(client, sign_in, app):
    c, headers = sign_in(app, "gone@example.com", plan="paid")
    assert c.get("/api/me", headers=headers).status_code == 200
    with Session(engine) as s:
        assert admin.erase_user(s, "gone@example.com")
    assert c.get("/api/me", headers=headers).status_code == 401
    assert c.get("/api/me/assessments", headers=headers).status_code == 401


def test_authorization_scheme_must_be_bearer(client, sign_in, app):
    _, headers = sign_in(app, "victim@example.com")
    token = headers["Authorization"].split()[1]
    for value in (token, f"Basic {token}", f"bearer {token}x"):
        assert client.get("/api/me", headers={"Authorization": value}).status_code == 401

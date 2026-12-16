"""Sign-in and sessions: Google, email magic link, rotation, rate limits. No external calls."""

from __future__ import annotations

import re
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.auth.google import GoogleIdentity
from app.db.models import Identity, MagicLink, RefreshToken, User
from app.db.session import engine
from app.main import create_app
from app.routes.api_auth import COOKIE, get_google_verifier
from app.settings import get_settings


def _token_from_outbox(client: TestClient, index: int = -1) -> str:
    outbox = client.get("/api/test/outbox").json()
    return re.search(r"#token=([\w-]+)", outbox[index]["text"]).group(1)


def _sign_in_by_email(client: TestClient, email: str = "a@example.com") -> dict:
    assert client.post("/api/auth/magic/request", json={"email": email}).status_code == 202
    resp = client.post("/api/auth/magic/verify", json={"token": _token_from_outbox(client)})
    assert resp.status_code == 200, resp.text
    return resp.json()


# ---- magic link ---------------------------------------------------------


def test_magic_link_signs_in_and_creates_account(client):
    body = _sign_in_by_email(client, "New.User@Example.com")
    assert body["user"] == {"email": "new.user@example.com", "plan": "free"}
    me = client.get("/api/me", headers={"Authorization": f"Bearer {body['access_token']}"})
    assert me.status_code == 200 and me.json()["email"] == "new.user@example.com"


def test_magic_link_is_single_use(client):
    client.post("/api/auth/magic/request", json={"email": "a@example.com"})
    token = _token_from_outbox(client)
    assert client.post("/api/auth/magic/verify", json={"token": token}).status_code == 200
    assert client.post("/api/auth/magic/verify", json={"token": token}).status_code == 401


def test_magic_link_expires(client):
    client.post("/api/auth/magic/request", json={"email": "a@example.com"})
    token = _token_from_outbox(client)
    with Session(engine) as s:
        link = s.exec(select(MagicLink)).one()
        link.expires_at = datetime.now(UTC) - timedelta(seconds=1)
        s.add(link)
        s.commit()
    assert client.post("/api/auth/magic/verify", json={"token": token}).status_code == 401


def test_magic_link_token_is_stored_only_as_hash(client):
    client.post("/api/auth/magic/request", json={"email": "a@example.com"})
    token = _token_from_outbox(client)
    with Session(engine) as s:
        assert all(token not in repr(row) for row in s.exec(select(MagicLink)))


def test_request_answer_is_identical_for_known_and_unknown_email(client):
    _sign_in_by_email(client, "known@example.com")
    known = client.post("/api/auth/magic/request", json={"email": "known@example.com"})
    unknown = client.post("/api/auth/magic/request", json={"email": "nobody@example.com"})
    assert (known.status_code, known.json()) == (unknown.status_code, unknown.json())
    assert known.status_code == 202


def test_request_is_rate_limited_per_address(client):
    codes = [
        client.post("/api/auth/magic/request", json={"email": "spam@example.com"}).status_code
        for _ in range(6)
    ]
    assert codes == [202] * 5 + [429]
    assert len(client.get("/api/test/outbox").json()) == 5


def test_request_is_rate_limited_per_ip(client):
    codes = [
        client.post("/api/auth/magic/request", json={"email": f"u{i}@example.com"}).status_code
        for i in range(6)
    ]
    assert codes[-1] == 429


@pytest.mark.parametrize("bad", ["", "nope", "a@b", "a b@example.com"])
def test_request_rejects_malformed_email(client, bad):
    assert client.post("/api/auth/magic/request", json={"email": bad}).status_code == 422


def test_link_points_at_the_frontend_with_token_in_the_fragment(client):
    client.post("/api/auth/magic/request", json={"email": "a@example.com"})
    text = client.get("/api/test/outbox").json()[0]["text"]
    assert "http://localhost:5173/auth/confirm#token=" in text


# ---- Google ---------------------------------------------------------------


@pytest.fixture
def google(client):
    state = {"identity": GoogleIdentity("g-123", "g@example.com", True), "error": False}

    def fake(_token: str) -> GoogleIdentity:
        if state["error"]:
            raise ValueError("bad token")
        return state["identity"]

    client.app.dependency_overrides[get_google_verifier] = lambda: fake
    return state


def test_google_valid_token_signs_in(client, google):
    resp = client.post("/api/auth/google", json={"id_token": "x" * 20})
    assert resp.status_code == 200
    assert resp.json()["user"]["email"] == "g@example.com"


def test_google_invalid_token_is_refused_and_creates_nothing(client, google):
    google["error"] = True
    assert client.post("/api/auth/google", json={"id_token": "x" * 20}).status_code == 401
    with Session(engine) as s:
        assert s.exec(select(User)).all() == []


def test_google_unverified_email_is_refused(client, google):
    google["identity"] = GoogleIdentity("g-1", "g@example.com", False)
    assert client.post("/api/auth/google", json={"id_token": "x" * 20}).status_code == 401


def test_same_email_via_google_and_link_is_one_account(client, google):
    client.post("/api/auth/google", json={"id_token": "x" * 20})
    _sign_in_by_email(client, "g@example.com")
    with Session(engine) as s:
        assert len(s.exec(select(User)).all()) == 1
        assert {i.provider for i in s.exec(select(Identity))} == {"google", "email"}


def test_google_not_configured_is_refused(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "google_client_id", "")
    assert client.post("/api/auth/google", json={"id_token": "x" * 20}).status_code == 401


# ---- sessions ---------------------------------------------------------------


def test_me_requires_a_valid_token(client):
    assert client.get("/api/me").status_code == 401
    assert client.get("/api/me", headers={"Authorization": "Bearer junk"}).status_code == 401


def test_expired_access_token_is_refused(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "access_token_ttl_minutes", -1)
    body = _sign_in_by_email(client)
    resp = client.get("/api/me", headers={"Authorization": f"Bearer {body['access_token']}"})
    assert resp.status_code == 401


def test_refresh_rotates_the_token(client):
    _sign_in_by_email(client)
    old = client.cookies.get(COOKIE)
    resp = client.post("/api/auth/refresh")
    assert resp.status_code == 200 and "access_token" in resp.json()
    assert client.cookies.get(COOKIE) != old


def test_reusing_a_rotated_refresh_token_revokes_the_family(client):
    _sign_in_by_email(client)
    old = client.cookies.get(COOKIE)
    client.post("/api/auth/refresh")
    newest = client.cookies.get(COOKIE)
    _age_revocations(seconds=60)  # past the short race grace
    # An attacker replays the old token.
    assert (
        TestClient(client.app).post("/api/auth/refresh", cookies={COOKIE: old}).status_code == 401
    )
    # The legitimate (newer) token of the same family no longer works either.
    assert (
        TestClient(client.app).post("/api/auth/refresh", cookies={COOKIE: newest}).status_code
        == 401
    )
    with Session(engine) as s:
        assert all(r.revoked_at is not None for r in s.exec(select(RefreshToken)))


def _age_revocations(seconds: int) -> None:
    with Session(engine) as s:
        for r in s.exec(select(RefreshToken)):
            if r.revoked_at is not None:
                r.revoked_at = r.revoked_at - timedelta(seconds=seconds)
                s.add(r)
        s.commit()


def test_a_refresh_that_races_a_rotation_is_not_treated_as_theft(client):
    _sign_in_by_email(client)
    old = client.cookies.get(COOKIE)
    assert client.post("/api/auth/refresh").status_code == 200
    # A second tab still holds the old cookie and refreshes a moment later.
    other = TestClient(client.app)
    assert other.post("/api/auth/refresh", cookies={COOKIE: old}).status_code == 200


def test_logout_revokes_the_session(client):
    _sign_in_by_email(client)
    token = client.cookies.get(COOKIE)
    assert client.post("/api/auth/logout").status_code == 204
    assert (
        TestClient(client.app).post("/api/auth/refresh", cookies={COOKIE: token}).status_code == 401
    )


def test_refresh_token_is_stored_only_as_hash(client):
    _sign_in_by_email(client)
    token = client.cookies.get(COOKIE)
    with Session(engine) as s:
        assert all(token not in repr(r) for r in s.exec(select(RefreshToken)))


def test_refresh_cookie_is_httponly_lax_and_scoped(client):
    client.post("/api/auth/magic/request", json={"email": "a@example.com"})
    resp = client.post("/api/auth/magic/verify", json={"token": _token_from_outbox(client)})
    cookie = resp.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie and "path=/api/auth" in cookie


def test_refresh_from_a_foreign_origin_is_refused(client):
    _sign_in_by_email(client)
    resp = client.post("/api/auth/refresh", headers={"Origin": "https://evil.example"})
    assert resp.status_code == 403
    ok = client.post("/api/auth/refresh", headers={"Origin": "http://localhost:5173"})
    assert ok.status_code == 200


# ---- surface -------------------------------------------------------------------


@pytest.mark.parametrize("path", ["/api/auth/register", "/api/auth/login", "/api/auth/password"])
def test_no_password_routes_exist(client, path):
    assert client.post(path, json={"email": "a@example.com", "password": "x" * 12}).status_code in (
        404,
        405,
    )


def test_test_outbox_is_absent_outside_the_test_env(monkeypatch):
    monkeypatch.setattr(get_settings(), "app_env", "production")
    app = create_app()
    forbidden = TestClient(app).post("/api/test/set-plan", json={"email": "a@b.co", "plan": "paid"})
    assert forbidden.status_code in (404, 405) or "text/html" in forbidden.headers.get(
        "content-type", ""
    )
    resp = TestClient(app).get("/api/test/outbox")
    # Without the route: 404, or the SPA's HTML when a frontend build exists. Never the outbox.
    assert resp.status_code == 404 or "text/html" in resp.headers.get("content-type", "")


def test_accounts_refuse_wildcard_cors(monkeypatch):
    monkeypatch.setattr(get_settings(), "cors_origins", "*")
    with pytest.raises(RuntimeError, match="exact origins"):
        create_app()

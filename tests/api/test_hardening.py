"""Public-launch hardening: privacy, abuse protection, error hygiene."""

from __future__ import annotations

import httpx
import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.settings import get_settings

OK_TEXT = (
    "I wrote the test strategy before any code, presented the contract-testing pattern "
    "to three squads and caught breaking changes before staging."
    " Two risk areas with zero coverage were identified and closed."
    " I also mentored two junior testers, reviewed their pull requests and ran a weekly "
    "quality sync with the product owner, which cut escaped defects by a third over the quarter. "
    "I documented the release checklist and the rollback plan for the payments team."
)

BODY = {"self_report": OK_TEXT}


@pytest.fixture
def public_client(monkeypatch):
    """App configured like production: accounts off."""
    monkeypatch.setattr(get_settings(), "enable_accounts", False)
    return TestClient(create_app())


def test_health_endpoint(public_client):
    assert public_client.get("/api/health").json() == {"status": "ok"}


@pytest.mark.parametrize(
    "path", ["/api/auth/register", "/api/auth/login", "/api/history", "/api/profile", "/api/me"]
)
def test_account_routes_not_exposed(public_client, path):
    assert public_client.post(path, json={}).status_code in (404, 405)


@pytest.mark.parametrize("path", ["/docs", "/redoc", "/openapi.json"])
def test_api_docs_not_exposed(public_client, path):
    assert "swagger" not in public_client.get(path).text.lower()


@pytest.mark.parametrize("env", ["production", "staging", "development"])
@pytest.mark.parametrize("path", ["/docs", "/redoc", "/openapi.json"])
def test_api_schema_is_not_served_outside_the_test_env(monkeypatch, env, path):
    monkeypatch.setattr(get_settings(), "enable_accounts", False)
    monkeypatch.setattr(get_settings(), "app_env", env)
    resp = TestClient(create_app()).get(path)
    # 404 on a bare API server; when the built frontend is present the SPA fallback answers with
    # its HTML shell. Either way, no schema or docs UI is served.
    assert resp.status_code == 404 or resp.headers["content-type"].startswith("text/html")
    assert "openapi" not in resp.text.lower() and "swagger" not in resp.text.lower()


def test_security_headers_and_no_store(public_client):
    r = public_client.get("/api/health")
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["x-frame-options"] == "DENY"
    assert r.headers["cache-control"] == "no-store"


def test_cors_does_not_allow_credentials(public_client):
    r = public_client.options(
        "/api/assess",
        headers={"Origin": "https://x.example", "Access-Control-Request-Method": "POST"},
    )
    assert "access-control-allow-credentials" not in r.headers


def test_spoofed_forwarded_for_does_not_bypass_rate_limit(monkeypatch, public_client):
    monkeypatch.setattr(get_settings(), "assess_rate_limit_per_hour", 2)
    c = TestClient(create_app())
    codes = [
        c.post(
            "/api/assess", json=BODY, headers={"X-Forwarded-For": f"9.9.9.{i}, 203.0.113.7"}
        ).status_code
        for i in range(3)
    ]
    assert codes == [200, 200, 429]


def test_global_daily_cap(monkeypatch):
    monkeypatch.setattr(get_settings(), "assess_daily_cap", 1)
    monkeypatch.setattr(get_settings(), "assess_rate_limit_per_hour", 0)
    c = TestClient(create_app())
    assert c.post("/api/assess", json=BODY).status_code == 200
    r = c.post("/api/assess", json=BODY)
    assert r.status_code == 503 and "daily limit" in r.json()["detail"]


def test_llm_errors_are_sanitised(monkeypatch, public_client):
    class Boom:
        def complete_json(self, *a, **k):
            raise httpx.HTTPStatusError(
                "x",
                request=httpx.Request("POST", "http://x"),
                response=httpx.Response(429, text="SECRET-PROVIDER-BODY sk-123"),
            )

    monkeypatch.setattr("app.routes.api.get_llm_client", lambda: Boom())
    r = public_client.post("/api/assess", json=BODY)
    assert r.status_code == 502
    assert "SECRET" not in r.text and "sk-" not in r.text


def test_self_report_is_never_persisted(public_client):
    from sqlalchemy import inspect

    from app.db.session import engine

    assert public_client.post("/api/assess", json=BODY).status_code == 200
    with engine.connect() as conn:
        for table in inspect(engine).get_table_names():
            n = conn.exec_driver_sql(f"select count(*) from {table}").scalar()
            assert n == 0, f"{table} unexpectedly has rows"

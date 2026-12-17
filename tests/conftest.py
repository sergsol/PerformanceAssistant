"""Shared fixtures. Tests run against SQLite with a stubbed LLM for speed and
determinism. Live-model behavior is validated separately in evals/.
"""

from __future__ import annotations

import os

# Force test config BEFORE app modules import settings.
os.environ["DATABASE_URL"] = "sqlite:///./test.db"
os.environ["LLM_PROVIDER"] = "stub"
# Signed-in tier on, with exact CORS origins and the in-memory mail outbox.
os.environ["ENABLE_ACCOUNTS"] = "true"
os.environ["APP_ENV"] = "test"
os.environ["ENABLE_REMINDERS"] = "true"
os.environ["REMINDERS_TOKEN"] = "test-reminders-token"
os.environ["ENABLE_BILLING"] = "true"
os.environ["PADDLE_API_KEY"] = "test-api-key"
os.environ["PADDLE_WEBHOOK_SECRET"] = "test-secret"
os.environ["PADDLE_CLIENT_TOKEN"] = "test_client_token"
os.environ["PADDLE_PRICE_MONTHLY"] = "pri_month"
os.environ["PADDLE_PRICE_YEARLY"] = "pri_year"
os.environ["PADDLE_PRICE_PASS"] = "pri_pass"
os.environ["CORS_ORIGINS"] = "http://localhost:5173"
os.environ["FRONTEND_URL"] = "http://localhost:5173"

import pytest
from fastapi.testclient import TestClient
from sqlmodel import SQLModel

from app.db.session import engine
from app.main import create_app


@pytest.fixture(autouse=True)
def fresh_db(request: pytest.FixtureRequest):
    """Reset the schema between tests — except for UI tests.

    UI tests drive a separately-running `uvicorn` process (started by CI/local
    setup) that owns the database for the whole session; wiping tables from
    this process out from under it would delete data the live server just
    wrote (e.g. the registered test user), causing spurious 401s/500s.
    """
    if request.node.get_closest_marker("ui") or request.node.get_closest_marker("smoke"):
        yield
        return
    SQLModel.metadata.drop_all(engine)
    SQLModel.metadata.create_all(engine)
    yield
    SQLModel.metadata.drop_all(engine)


@pytest.fixture
def client():
    return TestClient(create_app())


def _sign_in(app, email: str, plan: str = "free") -> tuple[TestClient, dict]:
    """A fresh client for one user, signed in through the real magic-link flow.

    Returns (client, auth_headers). Each user gets their own cookie jar.
    """
    import re

    from sqlmodel import Session

    from app.admin import set_plan

    c = TestClient(app)
    assert c.post("/api/auth/magic/request", json={"email": email}).status_code == 202
    outbox = [m for m in c.get("/api/test/outbox").json() if m["to"] == email.lower()]
    token = re.search(r"#token=([\w-]+)", outbox[-1]["text"]).group(1)
    resp = c.post("/api/auth/magic/verify", json={"token": token})
    assert resp.status_code == 200, resp.text
    if plan != "free":
        with Session(engine) as s:
            assert set_plan(s, email, plan)
    return c, {"Authorization": f"Bearer {resp.json()['access_token']}"}


@pytest.fixture
def sign_in():
    """Fixture form of the sign-in helper: `sign_in(app, email, plan="paid")`."""
    return _sign_in

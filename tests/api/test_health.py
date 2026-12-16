"""Liveness stays cheap; the database check runs only where the database is used."""

from __future__ import annotations

from sqlalchemy.exc import OperationalError


def test_liveness_never_touches_the_database(client, monkeypatch):
    def boom(*a, **k):
        raise AssertionError("liveness must not connect")

    monkeypatch.setattr("app.db.session.engine.connect", boom)
    assert client.get("/api/health").json() == {"status": "ok"}


def test_db_health_ok_when_accounts_are_enabled(client):
    assert client.get("/api/health/db").json() == {"status": "ok", "database": "ok"}


def test_db_health_reports_503_without_leaking_details(client, monkeypatch):
    def down(*a, **k):
        raise OperationalError("SELECT 1", {}, Exception("secret-host.example unreachable"))

    monkeypatch.setattr("app.db.session.engine.connect", down)
    resp = client.get("/api/health/db")
    assert resp.status_code == 503
    assert "secret-host" not in resp.text


def test_db_health_does_not_touch_the_database_when_accounts_are_off(client, monkeypatch):
    from app.settings import get_settings

    monkeypatch.setattr(get_settings(), "enable_accounts", False)

    def boom(*a, **k):
        raise AssertionError("must not connect")

    monkeypatch.setattr("app.db.session.engine.connect", boom)
    assert client.get("/api/health/db").json()["database"] == "not used"

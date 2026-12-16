"""Service tokens (metrics, scheduled reminders): strict Bearer scheme, no 500 on odd input."""

from __future__ import annotations

import pytest
from starlette.requests import Request

from app.auth.bearer import bearer_token, token_matches
from app.settings import get_settings


def _req(auth: str | None) -> Request:
    headers = [] if auth is None else [(b"authorization", auth.encode("latin-1"))]
    return Request({"type": "http", "headers": headers})


@pytest.mark.parametrize("auth", [None, "", "secret", "Basic secret", "bearer secret", "Bearer"])
def test_only_the_bearer_scheme_is_read(auth):
    assert bearer_token(_req(auth)) == ""
    assert token_matches(_req(auth), "secret") is False


def test_bearer_token_is_read_and_compared():
    assert token_matches(_req("Bearer secret"), "secret") is True
    assert token_matches(_req("Bearer wrong"), "secret") is False


def test_nothing_matches_when_no_token_is_configured():
    assert token_matches(_req("Bearer "), "") is False
    assert token_matches(_req("Bearer anything"), "") is False


def test_non_ascii_header_is_a_clean_refusal_not_an_error():
    assert token_matches(_req("Bearer sécret"), "secret") is False


@pytest.fixture
def metrics_token(monkeypatch):
    monkeypatch.setattr(get_settings(), "metrics_token", "metrics-secret")


def test_metrics_requires_the_bearer_scheme(client, metrics_token):
    url = "/api/metrics"
    assert client.get(url, headers={"Authorization": "Bearer metrics-secret"}).status_code == 200
    for bad in ("metrics-secret", "Basic metrics-secret", "Bearer nope", ""):
        assert client.get(url, headers={"Authorization": bad}).status_code == 404


def test_metrics_with_non_ascii_header_is_404_not_500(client, metrics_token):
    resp = client.get("/api/metrics", headers={"Authorization": "Bearer métrics".encode("latin-1")})
    assert resp.status_code == 404

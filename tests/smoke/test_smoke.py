"""Post-deploy smoke test against a running server: `SMOKE_URL=https://... pytest tests/smoke`.

`SMOKE_API_URL` points at the API host when it differs from the site.
Anonymous checks always run and never call the AI model. The full signed-in flow (sign in, save,
delete) runs only on a staging server started with APP_ENV=test, which exposes the in-memory mail
outbox; production never does, so there it is skipped.
"""

from __future__ import annotations

import os
import re
import uuid

import pytest
import requests

pytestmark = pytest.mark.smoke

BASE = os.environ.get("SMOKE_URL", "").rstrip("/")
# Production serves the site and the API from different hosts (static site + web service); when
# they are one server (local, staging) SMOKE_API_URL can be left unset.
API = (os.environ.get("SMOKE_API_URL") or BASE).rstrip("/")


@pytest.fixture(autouse=True)
def _need_url():
    if not BASE:
        pytest.skip("SMOKE_URL not set")


def _get(path: str, **kw):
    base = API if path.startswith("/api") else BASE
    return requests.get(f"{base}{path}", timeout=60, **kw)


def test_site_and_api_are_up():
    assert '<div id="root"' in _get("/").text
    assert _get("/api/health").json() == {"status": "ok"}


def test_database_is_reachable():
    resp = _get("/api/health/db")
    assert resp.status_code == 200, resp.text
    assert resp.json()["status"] == "ok"


def test_assess_validates_input_without_calling_the_model():
    resp = requests.post(f"{API}/api/assess", json={"self_report": "too short"}, timeout=60)
    assert resp.status_code == 422


def test_scorecards_are_served():
    assert "Mentorship" in _get("/api/scorecards/senior_qa/dimensions").json()


def test_anonymous_requests_to_private_endpoints_are_refused():
    for path in ("/api/me", "/api/me/assessments", "/api/me/company", "/api/me/growth"):
        assert _get(path).status_code in (401, 404), path


def _accounts_on() -> bool:
    return _get("/api/me").status_code == 401


def test_signed_in_flow_on_staging():
    if not _accounts_on():
        pytest.skip("accounts are not enabled on this server")
    probe = _get("/api/test/outbox")
    if probe.status_code != 200 or "json" not in probe.headers.get("content-type", ""):
        pytest.skip("no test outbox (production): signed-in flow not exercised")

    email = f"smoke-{uuid.uuid4().hex[:8]}@example.com"
    s = requests.Session()
    assert (
        s.post(f"{API}/api/auth/magic/request", json={"email": email}, timeout=60).status_code
        == 202
    )
    box = [m for m in s.get(f"{API}/api/test/outbox", timeout=60).json() if m["to"] == email]
    token = re.search(r"#token=([\w-]+)", box[-1]["text"]).group(1)
    verified = s.post(f"{API}/api/auth/magic/verify", json={"token": token}, timeout=60)
    assert verified.status_code == 200, verified.text
    headers = {"Authorization": f"Bearer {verified.json()['access_token']}"}
    assert s.get(f"{API}/api/me", headers=headers, timeout=60).json()["email"] == email

    assert (
        s.post(
            f"{API}/api/test/set-plan", json={"email": email, "plan": "paid"}, timeout=60
        ).status_code
        == 200
    )
    result = {
        "overall_band": "Meets",
        "overall_summary": "smoke",
        "trending": None,
        "dimensions": [{"dimension": "Mentorship", "band": "Meets", "evidence": [], "gap": None}],
        "recommendations": [],
    }
    saved = s.post(
        f"{API}/api/me/assessments",
        json={"result": result, "scorecard_role": "senior_qa"},
        headers=headers,
        timeout=60,
    )
    assert saved.status_code == 201, saved.text
    rid = saved.json()["id"]
    assert len(s.get(f"{API}/api/me/assessments", headers=headers, timeout=60).json()) == 1
    deleted = s.delete(f"{API}/api/me/assessments/{rid}", headers=headers, timeout=60)
    assert deleted.status_code == 204
    assert s.get(f"{API}/api/me/assessments", headers=headers, timeout=60).json() == []

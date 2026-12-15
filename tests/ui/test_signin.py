"""Sign-in UI (Playwright + Pytest). Needs the app started with the signed-in tier on:

    VITE_ACCOUNTS=true npm run build   # in frontend/
    ENABLE_ACCOUNTS=true APP_ENV=test CORS_ORIGINS=http://localhost:8000 \
      FRONTEND_URL=http://localhost:8000 MAGIC_LINK_LIMIT_PER_HOUR=0 LLM_PROVIDER=stub \
      uvicorn app.main:app --port 8000

The mail provider is the in-memory stub; the link is read from the test-only outbox.
"""

from __future__ import annotations

import os
import re
import uuid

import pytest
import requests
from playwright.sync_api import Page, expect

pytestmark = pytest.mark.ui

BASE = os.environ.get("BASE_URL", "http://localhost:8000")


def _accounts_on() -> bool:
    try:
        return requests.get(f"{BASE}/api/test/outbox", timeout=5).status_code == 200
    except requests.RequestException:
        return False


@pytest.fixture(autouse=True)
def _require_accounts():
    if not _accounts_on():
        pytest.skip("server not started with ENABLE_ACCOUNTS=true APP_ENV=test")


def _last_link(email: str) -> str:
    box = [m for m in requests.get(f"{BASE}/api/test/outbox", timeout=5).json() if m["to"] == email]
    return re.search(r"(https?://\S+#token=[\w-]+)", box[-1]["text"]).group(1)


def test_sign_in_with_email_link_then_sign_out(page: Page):
    email = f"{uuid.uuid4().hex[:10]}@example.com"
    page.goto(BASE)
    page.get_by_test_id("nav-signin").click()
    page.get_by_test_id("email-input").fill(email)
    page.get_by_test_id("send-link").click()
    expect(page.get_by_test_id("link-sent")).to_be_visible()

    page.goto(_last_link(email))
    # Merely opening the link must not sign anyone in (mail scanners do that).
    expect(page.get_by_test_id("nav-signin")).to_be_visible()
    page.get_by_test_id("confirm-signin").click()
    expect(page.get_by_test_id("nav-signout")).to_be_visible()

    # The session survives a reload through the refresh cookie.
    page.reload()
    expect(page.get_by_test_id("nav-signout")).to_be_visible()

    page.get_by_test_id("nav-signout").click()
    expect(page.get_by_test_id("nav-signin")).to_be_visible()
    page.reload()
    expect(page.get_by_test_id("nav-signin")).to_be_visible()


def test_link_cannot_be_used_twice(page: Page):
    email = f"{uuid.uuid4().hex[:10]}@example.com"
    requests.post(f"{BASE}/api/auth/magic/request", json={"email": email}, timeout=5)
    link = _last_link(email)
    page.goto(link)
    page.get_by_test_id("confirm-signin").click()
    expect(page.get_by_test_id("nav-signout")).to_be_visible()
    page.get_by_test_id("nav-signout").click()
    page.goto(link)
    page.get_by_test_id("confirm-signin").click()
    expect(page.get_by_role("alert")).to_contain_text("invalid or has expired")


def test_anonymous_visit_makes_no_account_requests_and_sets_no_cookie(page: Page):
    seen: list[str] = []
    page.on("request", lambda r: seen.append(r.url))
    page.goto(BASE)
    page.get_by_text("QA Engineer", exact=True).first.click()
    expect(page.locator("select[name=level]")).to_be_visible()
    page.wait_for_timeout(1500)  # give any stray account request time to show up
    assert not [u for u in seen if "/api/auth" in u or "/api/me" in u], seen
    assert page.context.cookies() == []

"""Buy buttons and return page (Playwright + Pytest). The Paddle script is always stubbed.

Needs the app started like test_signin.py plus billing, with the frontend built for it:

    cd frontend && VITE_ACCOUNTS=true VITE_BILLING=true npm run build
    ENABLE_ACCOUNTS=true ENABLE_BILLING=true APP_ENV=test PADDLE_API_KEY=x PADDLE_WEBHOOK_SECRET=x \
      PADDLE_CLIENT_TOKEN=test_x PADDLE_PRICE_MONTHLY=pri_month PADDLE_PRICE_YEARLY=pri_year \
      PADDLE_PRICE_PASS=pri_pass CORS_ORIGINS=http://localhost:8000 \
      FRONTEND_URL=http://localhost:8000 \
      MAGIC_LINK_LIMIT_PER_HOUR=0 LLM_PROVIDER=stub uvicorn app.main:app --port 8000
"""

from __future__ import annotations

import json
import os

import pytest
import requests
from playwright.sync_api import Page, expect
from test_history import _new_email, _set_plan, _sign_in

pytestmark = pytest.mark.ui

BASE = os.environ.get("BASE_URL", "http://localhost:8000")

PADDLE_STUB = """
window.__paddle = { env: null, token: null, opened: [] };
window.Paddle = {
  Environment: { set: (e) => { window.__paddle.env = e; } },
  Initialize: (o) => { window.__paddle.token = o.token; },
  Checkout: { open: (o) => { window.__paddle.opened.push(o); } },
};
"""


@pytest.fixture(autouse=True)
def _require_billing():
    try:
        ok = (
            requests.get(f"{BASE}/api/billing/config", timeout=5)
            .headers.get("content-type", "")
            .startswith("application/json")
        )
    except requests.RequestException:
        ok = False
    if not ok:
        pytest.skip("server not started with ENABLE_ACCOUNTS=true ENABLE_BILLING=true APP_ENV=test")


@pytest.fixture
def paddle_stub(page: Page):
    """Serve a fake Paddle.js and record every request that would reach Paddle."""
    seen: list[str] = []

    def fulfil(route):
        seen.append(route.request.url)
        route.fulfill(content_type="application/javascript", body=PADDLE_STUB)

    page.route("https://cdn.paddle.com/**", fulfil)
    return seen


def test_signed_out_visitor_is_asked_to_sign_in_not_to_buy(page: Page, paddle_stub):
    page.goto(f"{BASE}/pricing")
    expect(page.get_by_test_id("buy-signin")).to_be_visible()
    expect(page.get_by_test_id("buy-monthly")).to_have_count(0)
    assert paddle_stub == []


def test_buy_needs_consent_then_opens_overlay_with_our_user_id(page: Page, paddle_stub):
    email = _new_email()
    page.goto(BASE)
    _sign_in(page, email)
    page.goto(f"{BASE}/pricing")
    buy = page.get_by_test_id("buy-monthly")
    expect(buy).to_be_disabled()
    assert paddle_stub == []  # Paddle.js is not loaded until someone buys
    page.get_by_test_id("accept-terms").check()
    expect(buy).to_be_enabled()
    buy.click()
    page.wait_for_function("window.__paddle && window.__paddle.opened.length === 1")
    state = json.loads(page.evaluate("JSON.stringify(window.__paddle)"))
    opened = state["opened"][0]
    assert (
        state["env"] == "sandbox"
        and state["token"]
        == requests.get(f"{BASE}/api/billing/config", timeout=5).json()["client_token"]
    )
    assert opened["items"] == [{"priceId": "pri_month", "quantity": 1}]
    assert opened["customer"] == {"email": email}
    assert opened["customData"]["user_id"]
    assert opened["settings"]["successUrl"].endswith("/billing/return")
    assert opened["settings"]["displayMode"] == "overlay"


def test_each_option_uses_its_own_price(page: Page, paddle_stub):
    page.goto(BASE)
    _sign_in(page, _new_email())
    page.goto(f"{BASE}/pricing")
    page.get_by_test_id("accept-terms").check()
    for plan, price in (("yearly", "pri_year"), ("pass", "pri_pass")):
        page.get_by_test_id(f"buy-{plan}").click()
        page.wait_for_function(
            "(p) => window.__paddle.opened.some(o => o.items[0].priceId === p)", arg=price
        )


def test_return_page_waits_for_the_webhook_then_confirms(page: Page, paddle_stub):
    email = _new_email()
    page.goto(BASE)
    _sign_in(page, email)
    page.goto(f"{BASE}/billing/return")
    expect(page.get_by_test_id("return-waiting")).to_be_visible()
    _set_plan(email, "paid")  # stands in for the webhook, which is covered by the API tests
    expect(page.get_by_test_id("return-paid")).to_be_visible(timeout=15000)


def test_paid_user_sees_active_plan_on_pricing(page: Page, paddle_stub):
    email = _new_email()
    page.goto(BASE)
    _sign_in(page, email)
    _set_plan(email, "paid")
    page.goto(f"{BASE}/pricing")
    expect(page.get_by_test_id("plus-active")).to_be_visible()


def test_other_pages_never_contact_paddle(page: Page, paddle_stub):
    page.goto(BASE)
    _sign_in(page, _new_email())
    for path in ("/", "/pricing", "/terms", "/refund", "/privacy", "/history"):
        page.goto(f"{BASE}{path}")
    assert paddle_stub == []

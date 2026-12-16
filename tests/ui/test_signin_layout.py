"""The sign-in page must never overflow the viewport (regression: clipped card on phones).
Same server setup as test_signin.py (ENABLE_ACCOUNTS=true, built with VITE_ACCOUNTS=true)."""

import os

import pytest
import requests
from playwright.sync_api import Page, expect

pytestmark = pytest.mark.ui

BASE = os.environ.get("BASE_URL", "http://localhost:8000")


@pytest.fixture(autouse=True)
def _require_accounts() -> None:
    try:
        ok = requests.get(f"{BASE}/api/test/outbox", timeout=5).status_code == 200
    except requests.RequestException:
        ok = False
    if not ok:
        pytest.skip("server not running with accounts + test outbox")


@pytest.mark.parametrize("width", [320, 360, 390, 768, 1280])
def test_signin_fits_viewport(page: Page, width: int) -> None:
    # Stand-in for Google Identity Services: a fixed 340px-wide button, like the real iframe.
    page.route(
        "https://accounts.google.com/gsi/client",
        lambda route: route.fulfill(
            content_type="application/javascript",
            body="window.google={accounts:{id:{initialize(){},renderButton(el){"
            "const b=document.createElement('div');b.style.cssText='"
            "width:340px;height:44px;flex:none';"
            "b.textContent='Continue with Google';el.appendChild(b)}}}};",
        ),
    )
    page.set_viewport_size({"width": width, "height": 800})
    page.goto(f"{BASE}/signin")
    expect(page.get_by_test_id("google-button")).to_be_visible()
    expect(page.get_by_test_id("send-link")).to_be_visible()
    overflow = page.evaluate(
        "document.documentElement.scrollWidth - document.documentElement.clientWidth"
    )
    assert overflow <= 0, f"horizontal overflow of {overflow}px at width {width}"
    box = page.get_by_test_id("send-link").bounding_box()
    assert box is not None and box["x"] >= 0 and box["x"] + box["width"] <= width

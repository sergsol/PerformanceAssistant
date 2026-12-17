"""Accessibility (axe-core) and small-screen checks, desktop and phone. Server setup as in
test_signin.py. A page fails on any axe violation; no horizontal scrolling on a phone.
"""

from __future__ import annotations

import pytest
from axe_playwright_python.sync_playwright import Axe
from playwright.sync_api import Page, expect
from test_flow import pick_role, submit_report
from test_history import BASE, _new_email, _require_accounts, _set_plan, _sign_in  # noqa: F401

pytestmark = pytest.mark.ui

VIEWPORTS = {"desktop": {"width": 1280, "height": 800}, "phone": {"width": 375, "height": 667}}


@pytest.fixture(params=list(VIEWPORTS))
def viewport(request, page: Page) -> str:
    page.set_viewport_size(VIEWPORTS[request.param])
    return request.param


def _violations(page: Page) -> list[str]:
    result = Axe().run(page)
    return [
        f"{v['id']} ({v['impact']}): {n['html'][:120]}"
        for v in result.response["violations"]
        for n in v["nodes"]
    ]


def _check(page: Page, viewport: str) -> None:
    assert _violations(page) == []
    if viewport == "phone":
        overflow = page.evaluate(
            "document.documentElement.scrollWidth > document.documentElement.clientWidth"
        )
        assert not overflow, "page scrolls horizontally on a 375px screen"


@pytest.mark.parametrize("path", ["/", "/privacy", "/feedback", "/signin"])
def test_public_pages(page: Page, viewport: str, path: str):
    page.goto(f"{BASE}{path}")
    expect(page.locator("#root")).not_to_be_empty()
    _check(page, viewport)


def test_assessment_form_and_result(page: Page, viewport: str):
    page.goto(BASE)
    pick_role(page, "QA Engineer", "Senior QA Engineer")
    expect(page.locator("textarea[name=self_report]")).to_be_visible()
    _check(page, viewport)
    submit_report(page)
    _check(page, viewport)


@pytest.mark.parametrize("path", ["/history", "/growth", "/achievements", "/company"])
def test_paid_account_pages(page: Page, viewport: str, path: str):
    email = _new_email()
    page.goto(BASE)
    _sign_in(page, email)
    _set_plan(email, "paid")
    page.goto(f"{BASE}{path}")
    expect(page.get_by_role("heading").first).to_be_visible()
    page.wait_for_timeout(500)  # let the page's own data requests settle before scanning
    _check(page, viewport)

"""Goal reminder settings and one-click unsubscribe (Playwright + Pytest).
Server setup as in test_signin.py, plus ENABLE_REMINDERS=true and REMINDERS_TOKEN=any-value."""

from __future__ import annotations

import pytest
import requests
from playwright.sync_api import Page, expect
from test_history import BASE, _new_email, _require_accounts, _set_plan, _sign_in  # noqa: F401

pytestmark = pytest.mark.ui


@pytest.fixture(autouse=True)
def _require_reminders(_require_accounts):  # noqa: F811
    probe = requests.get(f"{BASE}/api/test/unsubscribe-token?email=nobody@example.com", timeout=5)
    if probe.status_code != 404 or probe.json().get("detail") != "Not found":
        pytest.skip("server not started with ENABLE_REMINDERS=true")


def _paid_on_growth(page: Page) -> str:
    page.goto(BASE)
    email = _new_email()
    _sign_in(page, email)
    _set_plan(email, "paid")
    page.reload()
    page.get_by_test_id("nav-growth").click()
    return email


def test_free_account_has_no_reminders_card(page: Page):
    page.goto(BASE)
    _sign_in(page, _new_email())
    page.goto(f"{BASE}/growth")
    expect(page.get_by_test_id("growth-upgrade")).to_be_visible()
    expect(page.get_by_test_id("reminders-card")).to_have_count(0)


def test_opt_in_choose_review_months_and_opt_out(page: Page):
    _paid_on_growth(page)
    expect(page.get_by_test_id("reminders-state")).to_have_text("Reminders are off")
    expect(page.get_by_test_id("reminders-assumption")).to_contain_text("first quarter")

    page.get_by_test_id("reminders-cadence").select_option("quarterly")
    page.get_by_test_id("reminders-month-9").check()
    expect(page.get_by_test_id("reminders-assumption")).to_have_count(0)
    page.get_by_test_id("reminders-save").click()
    expect(page.get_by_test_id("reminders-state")).to_have_text("Reminders are on")

    page.reload()
    expect(page.get_by_test_id("reminders-state")).to_have_text("Reminders are on")
    expect(page.get_by_test_id("reminders-cadence")).to_have_value("quarterly")
    expect(page.get_by_test_id("reminders-month-9")).to_be_checked()

    page.get_by_test_id("reminders-off").click()
    expect(page.get_by_test_id("reminders-state")).to_have_text("Reminders are off")


def test_unsubscribe_link_works_without_signing_in(page: Page, browser):
    email = _paid_on_growth(page)
    page.get_by_test_id("reminders-save").click()
    expect(page.get_by_test_id("reminders-state")).to_have_text("Reminders are on")

    token = requests.get(
        f"{BASE}/api/test/unsubscribe-token", params={"email": email}, timeout=5
    ).json()["token"]
    anon = browser.new_context().new_page()  # a fresh browser with no session
    anon.goto(f"{BASE}/reminders/unsubscribe#t={token}")
    anon.get_by_test_id("unsubscribe-confirm").click()
    expect(anon.get_by_test_id("unsubscribed")).to_be_visible()

    page.reload()
    expect(page.get_by_test_id("reminders-state")).to_have_text("Reminders are off")


def test_unsubscribe_with_a_broken_link_shows_an_error(page: Page):
    page.goto(f"{BASE}/reminders/unsubscribe#t=garbage")
    page.get_by_test_id("unsubscribe-confirm").click()
    expect(page.get_by_role("alert")).to_be_visible()


def test_privacy_page_describes_reminders(page: Page):
    page.goto(f"{BASE}/privacy")
    expect(page.get_by_text("Email reminders (paid plan, optional)")).to_be_visible()

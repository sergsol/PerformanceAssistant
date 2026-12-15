"""History UI for paid accounts (Playwright + Pytest). Same server setup as test_signin.py.

Plans are switched through the test-only endpoint, which exists only when APP_ENV=test.
"""

from __future__ import annotations

import os
import re
import uuid

import pytest
import requests
from playwright.sync_api import Page, expect

from tests.ui.test_flow import BASE as _BASE
from tests.ui.test_flow import pick_role, submit_report

pytestmark = pytest.mark.ui

BASE = os.environ.get("BASE_URL", _BASE)


@pytest.fixture(autouse=True)
def _require_accounts():
    try:
        ok = requests.get(f"{BASE}/api/test/outbox", timeout=5).status_code == 200
    except requests.RequestException:
        ok = False
    if not ok:
        pytest.skip("server not started with ENABLE_ACCOUNTS=true APP_ENV=test")


def _new_email() -> str:
    return f"{uuid.uuid4().hex[:10]}@example.com"


def _link(email: str) -> str:
    requests.post(f"{BASE}/api/auth/magic/request", json={"email": email}, timeout=5)
    box = [m for m in requests.get(f"{BASE}/api/test/outbox", timeout=5).json() if m["to"] == email]
    return re.search(r"(https?://\S+#token=[\w-]+)", box[-1]["text"]).group(1)


def _set_plan(email: str, plan: str) -> None:
    r = requests.post(f"{BASE}/api/test/set-plan", json={"email": email, "plan": plan}, timeout=5)
    assert r.status_code == 200, r.text


def _sign_in(page: Page, email: str) -> None:
    page.goto(_link(email))
    page.get_by_test_id("confirm-signin").click()
    expect(page.get_by_test_id("nav-signout")).to_be_visible()


def _assess(page: Page) -> None:
    page.goto(BASE)
    pick_role(page, "QA Engineer", "Senior QA Engineer")
    submit_report(page)


def test_free_account_sees_upgrade_note_and_no_save_button(page: Page):
    email = _new_email()
    page.goto(BASE)
    _sign_in(page, email)
    _assess(page)
    expect(page.get_by_test_id("history-upgrade")).to_be_visible()
    expect(page.get_by_test_id("save-button")).to_have_count(0)
    page.get_by_test_id("nav-history").click()
    expect(page.get_by_test_id("history-upgrade")).to_be_visible()


def test_paid_account_saves_views_and_deletes(page: Page):
    email = _new_email()
    page.goto(BASE)
    _sign_in(page, email)
    _set_plan(email, "paid")
    page.reload()
    _assess(page)
    page.get_by_test_id("save-button").click()
    expect(page.get_by_test_id("saved-note")).to_be_visible()

    page.get_by_test_id("nav-history").click()
    expect(page.get_by_test_id("history-list").locator(":scope > li")).to_have_count(1)
    expect(page.get_by_test_id("trend-table")).to_be_visible()
    expect(page.get_by_test_id("print-history")).to_be_visible()
    # Print is the only way out: no download or import for history.
    expect(page.locator("input[type=file]")).to_have_count(0)
    expect(page.get_by_text(re.compile("json", re.I))).to_have_count(0)

    page.get_by_test_id("delete-record").click()
    expect(page.get_by_test_id("history-empty")).to_be_visible()


def test_unsaved_result_survives_sign_in_and_is_offered_for_saving(page: Page):
    email = _new_email()
    _set_plan_after = email
    _assess(page)  # anonymous
    page.get_by_test_id("save-signin").click()
    page.get_by_test_id("email-input").fill(email)
    page.get_by_test_id("send-link").click()
    expect(page.get_by_test_id("link-sent")).to_be_visible()

    # Account exists only after the link is used, so switch the plan right after sign-in.
    page.goto(_link(_set_plan_after))
    page.get_by_test_id("confirm-signin").click()
    expect(page.get_by_test_id("nav-signout")).to_be_visible()
    _set_plan(email, "paid")
    page.reload()
    page.goto(f"{BASE}/history")
    expect(page.get_by_test_id("draft-banner")).to_be_visible()
    page.get_by_test_id("draft-save").click()
    expect(page.get_by_test_id("history-list").locator(":scope > li")).to_have_count(1)
    expect(page.get_by_test_id("draft-banner")).to_have_count(0)
    assert page.evaluate("localStorage.getItem('pa_draft')") is None


def test_compare_with_latest_saved_sends_previous_result(page: Page):
    email = _new_email()
    page.goto(BASE)
    _sign_in(page, email)
    _set_plan(email, "paid")
    page.reload()
    _assess(page)
    page.get_by_test_id("save-button").click()
    expect(page.get_by_test_id("saved-note")).to_be_visible()

    page.goto(BASE)
    pick_role(page, "QA Engineer", "Senior QA Engineer")
    page.get_by_test_id("compare-latest").check()
    with page.expect_request(lambda r: r.url.endswith("/api/assess")) as req:
        submit_report(page)
    assert "previous_result" in (req.value.post_data or "")
    expect(page.get_by_text("Overall verdict")).to_be_visible()

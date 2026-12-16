"""Company profile UI for paid accounts (Playwright + Pytest). Server setup as in test_signin.py."""

from __future__ import annotations

import pytest
from playwright.sync_api import Page, expect
from test_history import (  # noqa: F401
    BASE,
    _assess,
    _new_email,
    _require_accounts,
    _set_plan,
    _sign_in,
)

pytestmark = pytest.mark.ui


def _paid(page: Page) -> str:
    email = _new_email()
    page.goto(BASE)
    _sign_in(page, email)
    _set_plan(email, "paid")
    page.reload()
    return email


def test_free_account_sees_upgrade_note_and_no_form(page: Page):
    page.goto(BASE)
    _sign_in(page, _new_email())
    page.get_by_test_id("nav-company").click()
    expect(page.get_by_test_id("company-upgrade")).to_be_visible()
    expect(page.get_by_test_id("company-form")).to_have_count(0)


def test_paid_account_saves_edits_and_clears_profile(page: Page):
    _paid(page)
    page.get_by_test_id("nav-company").click()
    page.get_by_test_id("company-size").select_option("11-50")
    page.get_by_test_id("company-stage").select_option("startup")
    page.get_by_test_id("company-eval").fill("Impact over output")
    page.get_by_test_id("company-save").click()
    expect(page.get_by_test_id("company-status")).to_have_text("Saved")

    with page.expect_response(
        lambda r: r.url.endswith("/api/me/company") and r.request.method == "GET"
    ) as got:
        page.reload()
    assert got.value.status == 200, got.value.text()
    assert got.value.json()["stage"] == "startup", got.value.text()
    expect(page.get_by_test_id("company-stage")).to_have_value("startup")
    expect(page.get_by_test_id("company-eval")).to_have_value("Impact over output")

    page.get_by_test_id("company-stage").select_option("enterprise")
    page.get_by_test_id("company-save").click()
    expect(page.get_by_test_id("company-status")).to_have_text("Saved")
    page.reload()
    expect(page.get_by_test_id("company-stage")).to_have_value("enterprise")

    page.get_by_test_id("company-clear").click()
    expect(page.get_by_test_id("company-status")).to_have_text("Cleared")
    page.reload()
    expect(page.get_by_test_id("company-stage")).to_have_value("")
    expect(page.get_by_test_id("company-eval")).to_have_value("")


def test_result_names_the_company_context_only_when_a_profile_exists(page: Page):
    _paid(page)
    _assess(page)
    expect(page.get_by_test_id("company-context-note")).to_have_count(0)

    page.get_by_test_id("nav-company").click()
    page.get_by_test_id("company-stage").select_option("startup")
    page.get_by_test_id("company-save").click()
    expect(page.get_by_test_id("company-status")).to_have_text("Saved")

    with page.expect_response(lambda r: r.url.endswith("/api/assess")) as got:
        _assess(page)
    sent = got.value.request.headers.get("authorization")
    assert sent, "the assessment request carried no session"
    assert got.value.json()["company_context_applied"] is True, got.value.text()
    expect(page.get_by_test_id("company-context-note")).to_be_visible()


def test_anonymous_visitor_is_sent_to_sign_in(page: Page):
    page.goto(f"{BASE}/company")
    expect(page).to_have_url(f"{BASE}/signin")

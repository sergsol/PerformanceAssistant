"""Growth plan UI for paid accounts (Playwright + Pytest); see test_signin.py for setup."""

from __future__ import annotations

import pytest
from playwright.sync_api import Page, expect
from test_flow import pick_role, submit_report
from test_history import BASE, _new_email, _require_accounts, _set_plan, _sign_in  # noqa: F401

pytestmark = pytest.mark.ui

DIM = "Mentorship"


def _paid_with_saved_result_and_entry(page: Page) -> None:
    page.goto(BASE)
    email = _new_email()
    _sign_in(page, email)
    _set_plan(email, "paid")
    page.reload()
    pick_role(page, "QA Engineer", "Senior QA Engineer")
    submit_report(page)
    page.get_by_test_id("save-button").click()
    expect(page.get_by_test_id("saved-note")).to_be_visible()
    page.get_by_test_id("nav-achievements").click()
    page.get_by_test_id("achievements-accept").click()
    page.get_by_test_id("achievement-text").fill("Mentored two juniors through code review")
    page.get_by_test_id("achievement-dimension").select_option(DIM)
    page.get_by_test_id("achievement-save").click()
    expect(page.get_by_test_id("achievement-item")).to_have_count(1)


def test_free_account_sees_upgrade_note(page: Page):
    page.goto(BASE)
    _sign_in(page, _new_email())
    page.goto(f"{BASE}/growth")
    expect(page.get_by_test_id("growth-upgrade")).to_be_visible()
    expect(page.get_by_test_id("growth-target")).to_have_count(0)


def test_target_gap_evidence_goals_and_suggestions_end_to_end(page: Page):
    _paid_with_saved_result_and_entry(page)
    page.get_by_test_id("nav-growth").click()
    page.get_by_test_id("growth-target").select_option(label="Senior QA Engineer")

    cards = page.get_by_test_id("growth-dimension")
    expect(cards).to_have_count(6)
    mentor = cards.filter(has_text=DIM).first
    expect(mentor).to_contain_text("Now:")
    expect(mentor).to_contain_text("Expected at the target level")
    expect(mentor.get_by_test_id("evidence-missing")).to_have_count(0)
    expect(mentor).to_contain_text("1 entry in the last 90 days")
    expect(mentor.get_by_test_id("impact-missing")).to_be_visible()
    # Every other area has no entry yet and offers to add one.
    expect(page.get_by_test_id("evidence-missing")).to_have_count(5)

    mentor.get_by_test_id("suggest-button").click()
    expect(mentor.get_by_test_id("suggestions")).to_be_visible()
    mentor.get_by_test_id("adopt").first.click()
    goal = mentor.get_by_test_id("growth-goal")
    expect(goal).to_have_count(1)
    expect(goal.get_by_test_id("goal-progress")).to_contain_text("0 since adopted")

    goal.get_by_test_id("goal-done").click()  # state follows the server round trip
    expect(goal.get_by_test_id("goal-done")).to_be_checked()
    page.reload()
    expect(page.get_by_test_id("growth-goal")).to_have_count(1)
    expect(page.get_by_test_id("goal-done")).to_be_checked()

    page.get_by_test_id("goal-delete").click()
    expect(page.get_by_test_id("growth-goal")).to_have_count(0)


def test_suggestions_are_not_requested_until_the_button_is_pressed(page: Page):
    _paid_with_saved_result_and_entry(page)
    calls: list[str] = []
    page.on("request", lambda r: calls.append(r.url) if r.url.endswith("/suggestions") else None)
    page.get_by_test_id("nav-growth").click()
    page.get_by_test_id("growth-target").select_option(label="Senior QA Engineer")
    expect(page.get_by_test_id("growth-dimension")).to_have_count(6)
    page.wait_for_timeout(500)
    assert calls == []


def test_missing_evidence_link_prefills_the_area(page: Page):
    _paid_with_saved_result_and_entry(page)
    page.get_by_test_id("nav-growth").click()
    page.get_by_test_id("growth-target").select_option(label="Senior QA Engineer")
    card = page.get_by_test_id("growth-dimension").filter(has_text="Autonomy & scope").first
    card.get_by_role("link", name="Add an entry for this area").click()
    expect(page.get_by_test_id("achievement-dimension")).to_have_value("Autonomy & scope")

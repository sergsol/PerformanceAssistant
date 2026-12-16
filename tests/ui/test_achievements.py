"""Achievements log UI for paid accounts (Playwright + Pytest); see test_signin.py for setup."""

from __future__ import annotations

import re

import pytest
from playwright.sync_api import Page, expect
from test_flow import pick_role
from test_history import BASE, _new_email, _require_accounts, _set_plan, _sign_in  # noqa: F401

pytestmark = pytest.mark.ui

TEXT = "Cut regression from 2 days to 3 hours by automating the top 40 risk cases"


def _paid(page: Page) -> None:
    page.goto(BASE)
    email = _new_email()
    _sign_in(page, email)
    _set_plan(email, "paid")
    page.reload()


def _start_log(page: Page) -> None:
    page.get_by_test_id("nav-achievements").click()
    page.get_by_test_id("achievements-accept").click()
    expect(page.get_by_test_id("achievement-form")).to_be_visible()


def _add(page: Page, text: str, impact: str = "") -> None:
    page.get_by_test_id("achievement-text").fill(text)
    if impact:
        page.get_by_test_id("achievement-impact").fill(impact)
    page.get_by_test_id("achievement-save").click()


def test_free_account_sees_upgrade_note(page: Page):
    page.goto(BASE)
    _sign_in(page, _new_email())
    page.goto(f"{BASE}/achievements")
    expect(page.get_by_test_id("achievements-upgrade")).to_be_visible()
    expect(page.get_by_test_id("achievement-form")).to_have_count(0)


def test_nothing_can_be_saved_before_consent(page: Page):
    _paid(page)
    page.get_by_test_id("nav-achievements").click()
    expect(page.get_by_test_id("achievements-consent")).to_be_visible()
    expect(page.get_by_test_id("achievement-form")).to_have_count(0)
    page.get_by_test_id("achievements-accept").click()
    expect(page.get_by_test_id("achievement-form")).to_be_visible()


def test_entry_without_impact_saves_and_shows_the_hint_then_edit_and_delete(page: Page):
    _paid(page)
    _start_log(page)
    _add(page, "Wrote test cases")
    expect(page.get_by_test_id("impact-hint")).to_be_visible()
    items = page.get_by_test_id("achievement-item")
    expect(items).to_have_count(1)
    expect(items.first).to_contain_text("No impact stated")

    _add(page, TEXT, "regression run time")
    expect(items).to_have_count(2)
    expect(page.get_by_test_id("impact-hint")).to_have_count(0)
    expect(items.first).to_contain_text("States an impact")

    items.first.get_by_role("button", name="Edit").click()
    page.get_by_test_id("achievement-text").fill("Edited entry")
    page.get_by_test_id("achievement-save").click()
    expect(page.get_by_test_id("achievement-item").filter(has_text="Edited entry")).to_have_count(1)

    page.get_by_test_id("achievement-delete").first.click()
    expect(items).to_have_count(1)


def test_prompt_shows_once_and_dismissal_sticks(page: Page):
    _paid(page)
    expect(page.get_by_test_id("achievements-prompt")).to_have_count(0)  # no consent yet
    _start_log(page)
    page.goto(BASE)
    expect(page.get_by_test_id("achievements-prompt")).to_be_visible()
    page.get_by_test_id("prompt-dismiss").click()
    expect(page.get_by_test_id("achievements-prompt")).to_have_count(0)
    page.reload()
    page.wait_for_timeout(1500)
    expect(page.get_by_test_id("achievements-prompt")).to_have_count(0)


def test_prompt_is_not_shown_after_a_recent_entry(page: Page):
    _paid(page)
    _start_log(page)
    _add(page, TEXT)
    page.goto(BASE)
    page.wait_for_timeout(1500)
    expect(page.get_by_test_id("achievements-prompt")).to_have_count(0)


def test_inserting_entries_sends_nothing_until_submit(page: Page):
    _paid(page)
    _start_log(page)
    _add(page, TEXT, "regression run time")
    expect(page.get_by_test_id("achievement-item")).to_have_count(1)

    assess_calls: list[str] = []
    page.on(
        "request", lambda r: assess_calls.append(r.url) if r.url.endswith("/api/assess") else None
    )
    page.goto(BASE)
    pick_role(page, "QA Engineer", "Senior QA Engineer")
    page.get_by_test_id("insert-toggle").click()
    page.get_by_test_id("insert-pick").first.check()
    page.get_by_test_id("insert-button").click()
    expect(page.locator("textarea[name=self_report]")).to_have_value(
        re.compile("automating the top 40 risk cases")
    )
    page.wait_for_timeout(500)
    assert assess_calls == []


def test_free_account_has_no_insert_option(page: Page):
    page.goto(BASE)
    _sign_in(page, _new_email())
    page.goto(BASE)
    pick_role(page, "QA Engineer", "Senior QA Engineer")
    expect(page.get_by_test_id("insert-toggle")).to_have_count(0)

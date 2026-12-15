"""UI: export a result, re-upload it next time, see what changed (no account, no storage)."""

from __future__ import annotations

import json
import os

import pytest
from playwright.sync_api import Page, expect

pytestmark = pytest.mark.ui

BASE = os.environ.get("BASE_URL", "http://localhost:8000")


def pick_role(page: Page, role_label: str, level_label: str) -> None:
    page.get_by_text(role_label, exact=True).first.click()
    page.select_option("select[name=level]", label=level_label)
    page.click("button:has-text('Continue')")


LONG = (
    "I wrote the test strategy before any code, presented the contract-testing pattern "
    "to three squads and caught breaking changes before staging. "
    "Two risk areas with zero coverage were identified and closed. "
    "I also mentored two junior testers and ran a weekly quality sync with the product owner, "
    "which cut escaped defects by a third. I documented the release checklist and rollback plan "
    "for the payments team and presented the results to the squads."
)


def submit_report(page: Page, text: str = LONG) -> None:
    page.fill("textarea[name=self_report]", text)
    page.click("button:has-text('Get assessment')")
    page.wait_for_selector("text=Overall verdict")


def _start(page: Page) -> None:
    page.goto(BASE)
    pick_role(page, "QA Engineer", "Senior QA Engineer")
    page.wait_for_url(f"{BASE}/assess")


def test_export_json_then_compare_on_next_run(page: Page, tmp_path):
    _start(page)
    submit_report(page)

    with page.expect_download() as dl:
        page.get_by_role("button", name="Download result (.json)").click()
    path = tmp_path / dl.value.suggested_filename
    dl.value.save_as(path)
    envelope = json.loads(path.read_text())
    assert envelope["schema_version"] == 1
    assert envelope["result"]["overall_band"] in {"Below", "Meets", "Exceeds"}
    assert "comparison" not in envelope["result"]

    # Fresh run with the exported file as the previous result.
    page.reload()
    page.set_input_files("#previous-file", str(path))
    expect(page.get_by_text(f"Loaded: {path.name}")).to_be_visible()
    submit_report(
        page, LONG + " I own the test strategy, mentor juniors and present to stakeholders."
    )
    expect(page.get_by_test_id("comparison")).to_be_visible()
    expect(page.get_by_test_id("overall-change")).to_contain_text("→")
    assert page.locator("[data-change]").count() >= 6


def test_invalid_previous_file_shows_error_and_does_not_block(page: Page, tmp_path):
    _start(page)
    bad = tmp_path / "bad.json"
    bad.write_text("{not json")
    page.set_input_files("#previous-file", str(bad))
    expect(page.get_by_role("alert")).to_contain_text("not a valid JSON")

    wrong = tmp_path / "wrong.json"
    wrong.write_text(json.dumps({"hello": "world"}))
    page.set_input_files("#previous-file", str(wrong))
    expect(page.get_by_role("alert")).to_contain_text("not an export")

    submit_report(page)  # still works without a previous result
    expect(page.get_by_test_id("comparison")).to_have_count(0)


def test_pdf_button_prints_clean_page(page: Page):
    _start(page)
    submit_report(page)
    page.emulate_media(media="print")
    expect(page.get_by_role("button", name="Save as PDF")).to_be_hidden()
    expect(page.locator("textarea[name=self_report]")).to_be_hidden()
    expect(page.get_by_text("Overall verdict")).to_be_visible()

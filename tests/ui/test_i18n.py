"""End-to-end tests for the multilingual UI (Python + Playwright + Pytest).

Expected texts are read from the locale JSON files, so these tests check that the UI
renders exactly what was translated, in every supported language.

Run locally (same setup as test_flow.py):
    cd frontend && npm ci && npm run build && cd ..
    LLM_PROVIDER=stub ASSESS_RATE_LIMIT_PER_HOUR=0 uvicorn app.main:app --port 8000 &
    pytest -m ui tests/ui/test_i18n.py
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

import pytest
from playwright.sync_api import Browser, Page, expect

pytestmark = pytest.mark.ui

BASE = os.environ.get("BASE_URL", "http://localhost:8000")
LOCALES = Path(__file__).parents[2] / "frontend" / "src" / "i18n" / "locales"
LANGS = ["en", "pl", "uk", "de", "ru"]
SWITCHER_NAMES = {
    "en": "English",
    "pl": "Polski",
    "uk": "Українська",
    "de": "Deutsch",
    "ru": "Русский",
}


def tr(lang: str) -> dict[str, str]:
    return json.loads((LOCALES / f"{lang}.json").read_text(encoding="utf-8"))


def pick_role(page: Page, lang: str, role_id: str, level_key: str) -> None:
    t = tr(lang)
    page.get_by_text(t[f"role.{role_id}.label"], exact=True).first.click()
    page.select_option("select[name=level]", value=level_key)
    page.get_by_role("button", name=t["home.continue"]).click()


@pytest.mark.parametrize("lang", LANGS)
def test_home_page_is_fully_translated(page: Page, lang: str):
    t = tr(lang)
    page.goto(f"{BASE}/?lang={lang}")
    expect(page.get_by_role("heading", level=1)).to_have_text(t["home.title"])
    expect(page.get_by_text(t["home.intro"])).to_be_visible()
    expect(page.get_by_text(t["home.step.role"])).to_be_visible()
    expect(page.get_by_text(t["home.step.level"])).to_be_visible()
    expect(page.get_by_test_id("privacy-note")).to_contain_text(t["home.privacy"])
    expect(page.get_by_text(t["home.disclaimer"])).to_be_visible()
    for group in ("dev", "qa", "devops", "security", "po", "prodm", "pm", "hr"):
        expect(page.get_by_text(t[f"role.{group}.label"], exact=True).first).to_be_visible()
        expect(page.get_by_text(t[f"role.{group}.blurb"], exact=True).first).to_be_visible()
    expect(page.locator("html")).to_have_attribute("lang", lang)
    expect(page.get_by_test_id("lang-switcher")).to_have_value(lang)


@pytest.mark.parametrize("lang", LANGS)
def test_level_dropdown_lists_localized_titles(page: Page, lang: str):
    t = tr(lang)
    page.goto(f"{BASE}/?lang={lang}")
    page.get_by_text(t["role.qa.label"], exact=True).first.click()
    options = page.locator("select[name=level] option:not([disabled])").all_inner_texts()
    assert options == [
        t[f"level.{k}"] for k in ("trainee_qa", "junior_qa", "mid_qa", "senior_qa", "staff_qa")
    ] + [t["level.principal_qa"]]


def test_switcher_changes_language_live_and_keeps_the_form(page: Page):
    page.goto(BASE)
    page.get_by_text("QA Engineer", exact=True).first.click()
    page.select_option("select[name=level]", value="senior_qa")
    page.fill("#company", "Acme")
    page.get_by_test_id("lang-switcher").select_option("uk")
    t = tr("uk")
    expect(page.get_by_role("heading", level=1)).to_have_text(t["home.title"])
    expect(page.locator("select[name=level]")).to_have_value("senior_qa")
    expect(page.locator("#company")).to_have_value("Acme")
    expect(page.locator("select[name=level] option:checked")).to_have_text(t["level.senior_qa"])


def test_switcher_lists_every_language_by_its_own_name(page: Page):
    page.goto(BASE)
    names = page.locator("[data-testid=lang-switcher] option").all_inner_texts()
    assert names == [SWITCHER_NAMES[lang] for lang in ("en", "pl", "uk", "de", "ru")]


@pytest.mark.parametrize(
    ("browser_locale", "expected"),
    [("pl-PL", "pl"), ("de-AT", "de"), ("uk-UA", "uk"), ("ru-RU", "ru"), ("fr-FR", "en")],
)
def test_default_language_follows_the_browser(browser: Browser, browser_locale: str, expected: str):
    context = browser.new_context(locale=browser_locale)
    page = context.new_page()
    try:
        page.goto(BASE)
        expect(page.get_by_role("heading", level=1)).to_have_text(tr(expected)["home.title"])
    finally:
        context.close()


def test_explicit_choice_beats_browser_language_and_survives_reload(browser: Browser):
    context = browser.new_context(locale="pl-PL")
    page = context.new_page()
    try:
        page.goto(BASE)
        page.get_by_test_id("lang-switcher").select_option("de")
        page.reload()
        expect(page.get_by_role("heading", level=1)).to_have_text(tr("de")["home.title"])
    finally:
        context.close()


def test_only_the_language_code_is_remembered_and_only_per_tab(page: Page):
    """Privacy promise: no cookies, nothing in localStorage; just a code in sessionStorage."""
    page.goto(f"{BASE}/?lang=pl")
    page.get_by_test_id("lang-switcher").select_option("de")
    assert page.context.cookies() == []
    assert page.evaluate("localStorage.length") == 0
    assert page.evaluate("sessionStorage.getItem('pa.lang')") == "de"


def test_unknown_lang_param_falls_back_to_english(page: Page):
    page.goto(f"{BASE}/?lang=xx")
    expect(page.get_by_role("heading", level=1)).to_have_text(tr("en")["home.title"])


@pytest.mark.parametrize("lang", ["pl", "uk", "de", "ru"])
def test_assess_flow_in_language_sends_language_and_shows_localized_chrome(page: Page, lang: str):
    t = tr(lang)
    page.goto(f"{BASE}/?lang={lang}")
    pick_role(page, lang, "qa", "senior_qa")
    page.wait_for_url(re.compile(r"/assess"))

    expect(page.get_by_test_id("current-role")).to_have_text(t["level.senior_qa"])
    expect(page.get_by_role("heading", level=1)).to_have_text(t["assess.title"])
    expect(page.get_by_text(t["assess.privacy"])).to_be_visible()
    expect(page.get_by_role("button", name=t["assess.submit"])).to_be_disabled()
    expect(page.get_by_role("link", name=t["nav.changeRole"])).to_be_visible()

    page.get_by_text(t["assess.tips.toggle"]).click()
    expect(page.get_by_text(t["assess.tips.englishNote"])).to_be_visible()
    expect(page.get_by_text(t["assess.tips.instead"]).first).to_be_visible()

    page.fill("textarea[name=self_report]", "I write tests and report bugs.")
    with page.expect_request("**/api/assess") as req_info:
        page.get_by_role("button", name=t["assess.submit"]).click()
    payload = req_info.value.post_data_json
    assert payload["language"] == lang
    assert payload["scorecard_role"] == "senior_qa"

    expect(page.get_by_text(t["assess.verdict"])).to_be_visible()
    expect(page.get_by_text(t["assess.byDimension"])).to_be_visible()
    expect(page.get_by_text(t["assess.actionPlan"])).to_be_visible()
    # Stub verdict is "Meets, trending Below": the band words come from the locale.
    verdict = page.locator("p.text-2xl")
    expect(verdict).to_have_text(
        f"{t['band.Meets']} — {t['assess.trending'].format(band=t['band.Below'])}"
    )


def test_language_can_be_switched_after_a_result_without_losing_it(page: Page):
    page.goto(BASE)
    pick_role(page, "en", "qa", "senior_qa")
    page.fill("textarea[name=self_report]", "I write tests and report bugs.")
    page.get_by_role("button", name="Get assessment").click()
    page.wait_for_selector("text=Overall verdict")
    page.get_by_test_id("lang-switcher").select_option("pl")
    t = tr("pl")
    expect(page.get_by_text(t["assess.verdict"])).to_be_visible()
    expect(page.get_by_text("Technical execution & automation")).to_be_visible()


def test_assess_defaults_to_english_payload(page: Page):
    page.goto(f"{BASE}/?lang=en")
    pick_role(page, "en", "dev", "senior_dev")
    page.fill("textarea[name=self_report]", "I shipped a service.")
    with page.expect_request("**/api/assess") as req_info:
        page.get_by_role("button", name="Get assessment").click()
    assert req_info.value.post_data_json["language"] == "en"


@pytest.mark.parametrize("lang", ["pl", "uk", "de", "ru"])
def test_rate_limit_error_is_localized(page: Page, lang: str):
    page.route(
        "**/api/assess",
        lambda route: route.fulfill(
            status=429,
            content_type="application/json",
            body='{"detail":"Too many assessments from your network. Try again later."}',
        ),
    )
    page.goto(f"{BASE}/?lang={lang}")
    pick_role(page, lang, "dev", "senior_dev")
    page.fill("textarea[name=self_report]", "text")
    page.get_by_role("button", name=tr(lang)["assess.submit"]).click()
    expect(page.get_by_text(tr(lang)["error.rateLimit"])).to_be_visible()


def test_network_error_is_localized(page: Page):
    page.route("**/api/assess", lambda route: route.abort())
    page.goto(f"{BASE}/?lang=de")
    pick_role(page, "de", "dev", "senior_dev")
    page.fill("textarea[name=self_report]", "text")
    page.get_by_role("button", name=tr("de")["assess.submit"]).click()
    expect(page.get_by_text(tr("de")["error.network"])).to_be_visible()


@pytest.mark.parametrize("lang", ["pl", "uk", "de", "ru"])
def test_wake_banner_is_localized(page: Page, lang: str):
    calls = {"n": 0}

    def health(route):
        calls["n"] += 1
        if calls["n"] < 2:
            route.abort()
        else:
            route.fulfill(status=200, content_type="application/json", body='{"status":"ok"}')

    page.route("**/api/health", health)
    page.goto(f"{BASE}/?lang={lang}")
    banner = page.get_by_test_id("wake-banner")
    expect(banner).to_be_visible(timeout=5000)
    expect(banner).to_contain_text(tr(lang)["wake.message"])


@pytest.mark.parametrize("lang", LANGS)
def test_no_horizontal_overflow_on_a_phone(browser: Browser, lang: str):
    """Longer languages (German, Ukrainian) must not break the small-screen layout."""
    context = browser.new_context(viewport={"width": 360, "height": 740})
    page = context.new_page()
    try:
        page.goto(f"{BASE}/?lang={lang}")
        page.get_by_text(tr(lang)["role.security.label"], exact=True).first.click()
        page.select_option("select[name=level]", value="staff_security")
        scroll_w = page.evaluate("document.documentElement.scrollWidth")
        assert scroll_w <= 360, f"{lang}: page is {scroll_w}px wide on a 360px screen"
    finally:
        context.close()

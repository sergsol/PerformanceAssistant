"""End-to-end UI tests for the login-free flow (Python + Playwright + Pytest).

Flow under test: role selector -> self-assessment (with tips) -> performance result.
No account is created anywhere in these tests.

Run locally:
    cd frontend && npm ci && npm run build && cd ..
    LLM_PROVIDER=stub ASSESS_RATE_LIMIT_PER_HOUR=0 uvicorn app.main:app --port 8000 &
    playwright install chromium
    pytest -m ui
"""

from __future__ import annotations

import json
import os
import re

import pytest
from playwright.sync_api import Page, expect

pytestmark = pytest.mark.ui

BASE = os.environ.get("BASE_URL", "http://localhost:8000")

ROLE_LABELS = [
    "Developer",
    "QA Engineer",
    "DevOps Engineer",
    "Security Specialist",
    "Product Owner",
    "Product Manager",
    "Project Manager",
    "HR / People",
]


DEFAULT_REPORT = (
    "I write automated UI and API tests, report bugs, and run the regression suite before "
    "every release. I also triage flaky tests and keep the CI pipeline green for my squad. "
    "I mentored two junior testers and ran a weekly quality sync with the product owner. "
    "Last quarter I also automated the checkout smoke tests and wrote the release checklist. "
    "I documented the rollback plan and presented the quality metrics to three squads."
)
# >= 400 characters but far fewer than 120 words
SHORT_REPORT = " ".join(["verification"] * 32)


def pick_role(page: Page, role_label: str, level_label: str) -> None:
    page.get_by_text(role_label, exact=True).first.click()
    page.select_option("select[name=level]", label=level_label)
    page.click("button:has-text('Continue')")


def submit_report(page: Page, text: str = DEFAULT_REPORT) -> None:
    page.fill("textarea[name=self_report]", text)
    page.click("button:has-text('Get assessment')")
    page.wait_for_selector("text=Overall verdict")


def test_first_page_is_role_selector_not_login(page: Page):
    page.goto(BASE)
    expect(page.get_by_role("heading", name=re.compile("performance", re.I))).to_be_visible()
    for label in ROLE_LABELS:
        expect(page.get_by_text(label, exact=True).first).to_be_visible()
    body = page.inner_text("body").lower()
    assert "log in" not in body
    assert "register" not in body
    assert page.locator("input[type=password]").count() == 0


@pytest.mark.parametrize("path", ["/login", "/register", "/profile"])
def test_legacy_account_urls_land_on_role_selector(page: Page, path: str):
    page.goto(f"{BASE}{path}")
    expect(page.get_by_text("1. Your role")).to_be_visible()


def test_deep_link_to_assess_without_choice_redirects_to_start(page: Page):
    page.goto(f"{BASE}/assess")
    expect(page.get_by_text("1. Your role")).to_be_visible()
    assert page.url.rstrip("/") == BASE.rstrip("/")


def test_level_requires_role_first(page: Page):
    page.goto(BASE)
    expect(page.locator("select[name=level]")).to_be_disabled()
    expect(page.get_by_role("button", name="Continue")).to_be_disabled()


def test_qa_flow_without_account_end_to_end(page: Page):
    page.goto(BASE)
    pick_role(page, "QA Engineer", "Senior QA Engineer")
    page.wait_for_url(f"{BASE}/assess")
    expect(page.get_by_text("Senior QA Engineer").first).to_be_visible()
    # Free tier: no file import before assessing.
    expect(page.locator("input[type=file]")).to_have_count(0)

    submit_report(page)
    text = page.inner_text("body")
    assert "Overall verdict" in text
    # Print is the only way to keep a result: no JSON download.
    expect(page.get_by_role("button", name=re.compile("json", re.I))).to_have_count(0)
    expect(page.get_by_role("button", name="Save as PDF")).to_be_visible()
    assert "trending" in text.lower()
    for dim in [
        "Technical execution & automation",
        "Test strategy & quality ownership",
        "Autonomy & scope",
        "Influence & collaboration",
        "Mentorship",
        "Business & risk impact",
    ]:
        assert dim in text, f"Missing dimension: {dim}"


NEW_ROLES = [
    ("Project Manager", "Senior Project Manager", "Risk & issue management"),
    ("Product Manager", "Senior Product Manager", "Discovery & customer insight"),
    ("DevOps Engineer", "Senior DevOps Engineer", "CI/CD & automation"),
    ("Security Specialist", "Senior Security Engineer", "Threat modeling & risk assessment"),
    ("HR / People", "Senior HR Business Partner", "People analytics & data"),
]


@pytest.mark.parametrize(("role", "level", "dimension"), NEW_ROLES)
def test_new_roles_assess_against_their_own_scorecard(
    page: Page, role: str, level: str, dimension: str
):
    page.goto(BASE)
    pick_role(page, role, level)
    page.wait_for_url(f"{BASE}/assess")
    submit_report(page, "I ran the main initiative this cycle and " + DEFAULT_REPORT)
    assert dimension in page.inner_text("body")
    assert "Technical execution & automation" not in page.inner_text("body")


def test_tips_are_role_specific(page: Page):
    page.goto(BASE)
    pick_role(page, "Security Specialist", "Senior Security Engineer")
    page.click("text=Tips for a stronger self assessment")
    assert "threat model" in page.inner_text("body").lower()


def test_selection_survives_reload_and_can_be_changed(page: Page):
    page.goto(BASE)
    pick_role(page, "DevOps Engineer", "DevOps Engineer")
    page.wait_for_url(f"{BASE}/assess")
    page.reload()
    expect(page.get_by_test_id("current-role")).to_have_text("DevOps Engineer")

    page.click("text=Change role")
    page.wait_for_url(re.compile(re.escape(BASE) + r"/?$"))
    expect(page.locator("select[name=level]")).to_have_value("mid_devops")


def test_empty_self_assessment_cannot_be_submitted(page: Page):
    page.goto(BASE)
    pick_role(page, "Developer", "Senior Developer")
    page.wait_for_url(f"{BASE}/assess")
    expect(page.get_by_role("button", name="Get assessment")).to_be_disabled()


def test_privacy_note_visible_on_home(page: Page) -> None:
    page.goto(BASE)
    expect(page.get_by_test_id("privacy-note")).to_contain_text("not stored by this app")


def test_wake_banner_shown_while_server_cold_starts(page: Page) -> None:
    """Simulate a sleeping server: /api/health hangs, then answers."""
    state = {"calls": 0}

    def slow_health(route):
        state["calls"] += 1
        if state["calls"] < 2:
            route.abort()  # connection failure while the host boots
        else:
            route.fulfill(status=200, content_type="application/json", body='{"status":"ok"}')

    page.route("**/api/health", slow_health)
    page.goto(BASE)
    expect(page.get_by_test_id("wake-banner")).to_be_visible(timeout=5000)
    expect(page.get_by_test_id("wake-banner")).to_be_hidden(timeout=15000)


def test_wake_banner_absent_when_server_is_warm(page: Page) -> None:
    page.goto(BASE)
    page.wait_for_timeout(2500)
    expect(page.get_by_test_id("wake-banner")).to_have_count(0)


def test_privacy_page_reachable_and_complete(page: Page) -> None:
    page.goto(BASE)
    page.get_by_test_id("privacy-link").click()
    expect(page).to_have_url(re.compile(r"/privacy$"))
    body = page.get_by_test_id("privacy-page")
    expect(body.get_by_role("heading", name="Privacy & GDPR")).to_be_visible()
    for topic in ["AI model providers", "Your GDPR rights", "Technical data", "Contact"]:
        expect(body.get_by_role("heading", name=topic)).to_be_visible()


def test_privacy_deep_link_not_redirected(page: Page) -> None:
    page.goto(f"{BASE}/privacy")
    expect(page).to_have_url(re.compile(r"/privacy$"))


def test_feedback_link_in_footer_opens_feedback_page(page: Page):
    page.goto(BASE)
    expect(page.get_by_test_id("nav-feedback")).to_have_count(0)
    page.get_by_test_id("footer-feedback").click()
    expect(page.get_by_test_id("feedback-page")).to_be_visible()


def test_feedback_form_posts_message_without_assessment_data(page: Page):
    """Needs a build with VITE_FEEDBACK_URL set; otherwise the GitHub fallback is shown."""
    page.goto(f"{BASE}/feedback")
    if page.locator("textarea[name=message]").count() == 0:
        expect(page.get_by_role("link", name="leave feedback on GitHub")).to_be_visible()
        pytest.skip("VITE_FEEDBACK_URL not set in this build")
    sent: list[dict] = []

    def handle(route):
        sent.append(json.loads(route.request.post_data))
        route.fulfill(status=200, content_type="application/json", body="{}")

    page.route("**/*feedback-endpoint*", handle)
    page.fill("textarea[name=message]", "Great tool!")
    page.click("button:has-text('Send feedback')")
    expect(page.get_by_role("status")).to_contain_text("Thank you")
    assert sent == [{"message": "Great tool!"}]


def test_privacy_page_mentions_feedback(page: Page):
    page.goto(f"{BASE}/privacy")
    expect(page.get_by_role("heading", name="Feedback")).to_be_visible()


def test_analytics_off_by_default_makes_no_third_party_requests(page: Page):
    """Without VITE_ANALYTICS_* at build time, no analytics script loads and Privacy says so."""
    external: list[str] = []

    def record(request) -> None:
        if not request.url.startswith((BASE, "data:")):
            external.append(request.url)

    page.on("request", record)
    page.goto(BASE)
    page.wait_for_selector("text=Continue")
    assert page.locator("script[data-analytics]").count() == 0
    assert not [u for u in external if "umami" in u or "plausible" in u]
    page.goto(f"{BASE}/privacy")
    expect(page.get_by_test_id("privacy-page")).to_contain_text("no analytics")


LONG_REPORT = " ".join(
    ["I designed the risk-based test strategy for payments and presented the metrics."] * 12
)


def _to_assess(page: Page) -> None:
    page.goto(BASE)
    pick_role(page, "QA Engineer", "Senior QA Engineer")
    page.wait_for_selector("textarea[name=self_report]")


def test_get_assessment_disabled_until_minimum_length(page: Page):
    _to_assess(page)
    button = page.get_by_role("button", name="Get assessment")
    hint = page.get_by_test_id("length-hint")
    expect(button).to_be_disabled()
    expect(hint).to_contain_text("at least 400 characters")
    page.fill("textarea[name=self_report]", "I write tests and report bugs.")
    expect(button).to_be_disabled()
    expect(hint).to_contain_text("/400 characters")
    page.fill("textarea[name=self_report]", "x" * 399)
    expect(button).to_be_disabled()
    page.fill("textarea[name=self_report]", "x" * 400)
    expect(button).to_be_enabled()


def test_whitespace_padding_does_not_enable_button(page: Page):
    _to_assess(page)
    page.fill("textarea[name=self_report]", " " * 300 + "short")
    expect(page.get_by_role("button", name="Get assessment")).to_be_disabled()


def test_length_hint_updates_while_typing(page: Page):
    _to_assess(page)
    hint = page.get_by_test_id("length-hint")
    page.fill("textarea[name=self_report]", SHORT_REPORT)
    expect(hint).to_contain_text("32 words")
    expect(hint).to_contain_text("you can submit")
    page.fill("textarea[name=self_report]", LONG_REPORT)
    expect(hint).to_contain_text("good amount of detail")


def test_thin_self_report_shows_low_evidence_warning(page: Page):
    _to_assess(page)
    submit_report(page, SHORT_REPORT)
    warning = page.get_by_test_id("low-evidence-warning")
    expect(warning).to_be_visible()
    expect(warning).to_contain_text("Not enough information")
    expect(warning).to_contain_text("32 words")


def test_detailed_self_report_has_no_warning(page: Page):
    _to_assess(page)
    submit_report(page, LONG_REPORT)
    expect(page.get_by_test_id("low-evidence-warning")).to_have_count(0)


def test_privacy_page_describes_the_active_mode(page: Page) -> None:
    """With accounts on (the CI build) the page must cover accounts, storage and requests."""
    page.goto(f"{BASE}/privacy")
    body = page.get_by_test_id("privacy-page")
    if body.get_by_role("heading", name="Signing in and your account").count() == 0:
        expect(body).to_contain_text("no accounts")
        return
    for topic in [
        "Saved history (paid plan)",
        "Company profile (paid plan)",
        "Achievements log (paid plan)",
        "Growth plan (paid plan)",
        "What is kept in your browser",
        "Where your data is stored, and for how long",
        "Who processes data for us",
    ]:
        expect(body.get_by_role("heading", name=topic)).to_be_visible()
    for phrase in [
        "4 weeks",
        "privacy@performcompass.com",
        "Neon",
        "Scaleway",
        "refresh",
        "5223234453",
    ]:
        expect(body).to_contain_text(phrase)
    expect(body).not_to_contain_text("no accounts, no database")

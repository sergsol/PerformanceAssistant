"""Read-only browser smoke against a deployed site (`SMOKE_URL=https://... pytest tests/smoke`).

Opens real pages in Chromium and checks that the static site, the SPA rewrite and the cross-origin
API all work together (this is what catches a bad CORS list or a missing `/* -> /index.html`
rewrite, which API-only checks cannot). It never submits an assessment, never signs in and never
creates data, so it is safe to run every night against production. Analytics requests are blocked
so the checks do not inflate visitor numbers.
"""

from __future__ import annotations

import os
import re

import pytest
from playwright.sync_api import Page, expect

pytestmark = pytest.mark.smoke

BASE = os.environ.get("SMOKE_URL", "").rstrip("/")
# Cold start on free hosting can take a minute; keep every wait generous.
TIMEOUT_MS = 90_000
# The API lives on its own host in production; falls back to the site for a single server.
API = (os.environ.get("SMOKE_API_URL") or BASE).rstrip("/")


@pytest.fixture(autouse=True)
def _need_url():
    if not BASE:
        pytest.skip("SMOKE_URL not set")


@pytest.fixture
def site(page: Page) -> Page:
    page.set_default_timeout(TIMEOUT_MS)
    page.route(re.compile(r"umami|analytics", re.I), lambda route: route.abort())
    return page


def test_home_lists_roles_and_states_the_privacy_promise(site: Page):
    errors: list[str] = []
    site.on("pageerror", lambda exc: errors.append(str(exc)))
    site.goto(BASE)
    expect(site.get_by_role("heading", name=re.compile("performance", re.I))).to_be_visible()
    for role in ("Developer", "QA Engineer", "Product Manager"):
        expect(site.get_by_text(role, exact=True).first).to_be_visible()
    expect(site.get_by_test_id("privacy-note")).to_be_visible()
    assert errors == []


def test_site_can_reach_the_api_across_origins(site: Page):
    """A fetch from the site's origin to the API host must pass CORS (a bad CORS list breaks it)."""
    site.goto(BASE)
    result = site.evaluate(
        """async (api) => {
            const r = await fetch(`${api}/api/health`);
            return { status: r.status, body: await r.json() };
        }""",
        API,
    )
    assert result == {"status": 200, "body": {"status": "ok"}}


def test_role_selection_leads_to_the_assessment_form(site: Page):
    failed: list[str] = []
    site.on(
        "requestfailed",
        lambda req: (
            None if re.search(r"umami|analytics", req.url, re.I) else failed.append(req.url)
        ),
    )
    site.goto(BASE)
    site.get_by_text("QA Engineer", exact=True).first.click()
    site.select_option("select[name=level]", index=1)
    site.click("button:has-text('Continue')")
    expect(site.locator("textarea[name=self_report]")).to_be_visible()
    expect(site.get_by_role("button", name="Get assessment")).to_be_disabled()
    assert failed == []


@pytest.mark.parametrize("path", ["/privacy", "/feedback", "/signin", "/assess", "/nope"])
def test_deep_links_are_served_by_the_spa_not_a_404(site: Page, path: str):
    resp = site.goto(f"{BASE}{path}")
    assert resp is not None and resp.status == 200
    expect(site.locator("#root")).not_to_be_empty()


def test_privacy_page_content(site: Page):
    site.goto(f"{BASE}/privacy")
    expect(site.get_by_test_id("privacy-page")).to_be_visible()


def test_anonymous_visit_sets_no_cookies(site: Page):
    site.goto(BASE)
    expect(site.get_by_test_id("privacy-note")).to_be_visible()
    assert site.context.cookies() == []

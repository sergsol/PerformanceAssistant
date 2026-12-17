"""Pricing, terms and refund pages needed for the Paddle domain review (Playwright + Pytest).

Run against the built app: `npm run build` in frontend/, then
LLM_PROVIDER=stub uvicorn app.main:app --port 8000
"""

from __future__ import annotations

import os

import pytest
from playwright.sync_api import Page, expect

pytestmark = pytest.mark.ui

BASE = os.environ.get("BASE_URL", "http://localhost:8000")

MOR_SENTENCE = "Paddle.com is the Merchant of Record for all our orders"


@pytest.mark.parametrize(
    "link,url_part,page_id",
    [
        ("footer-pricing", "/pricing", "pricing-page"),
        ("footer-terms", "/terms", "terms-page"),
        ("footer-refund", "/refund", "refund-page"),
        ("footer-privacy", "/privacy", "privacy-page"),
    ],
)
def test_footer_links_open_pages(page: Page, link, url_part, page_id):
    page.goto(BASE)
    page.get_by_test_id(link).click()
    expect(page).to_have_url(f"{BASE}{url_part}")
    expect(page.get_by_test_id(page_id)).to_be_visible()


def test_pricing_lists_plans_and_links_policies(page: Page):
    page.goto(f"{BASE}/pricing")
    for plan in ("monthly", "yearly", "pass"):
        expect(page.get_by_test_id(f"plan-{plan}")).to_be_visible()
    expect(page.get_by_test_id("plan-monthly")).to_contain_text("€6.99")
    consent = page.get_by_test_id("pricing-consent")
    expect(consent).to_contain_text(MOR_SENTENCE)
    consent.get_by_role("link", name="Terms").click()
    expect(page.get_by_test_id("terms-page")).to_be_visible()


def test_terms_name_seller_and_paddle(page: Page):
    page.goto(f"{BASE}/terms")
    body = page.get_by_test_id("terms-page")
    expect(body).to_contain_text("Testing Serhii Soloshchenko")
    expect(body).to_contain_text("NIP 5223234453")
    expect(body).to_contain_text(MOR_SENTENCE)
    expect(body).to_contain_text(
        "Paddle provides all customer service inquiries and handles returns"
    )


def test_refund_policy_states_guarantee(page: Page):
    page.goto(f"{BASE}/refund")
    body = page.get_by_test_id("refund-page")
    expect(body).to_contain_text("30-day money-back guarantee")
    expect(body).to_contain_text("Merchant of Record")


def test_legal_pages_make_no_payment_requests(page: Page):
    hosts: list[str] = []
    page.on("request", lambda r: hosts.append(r.url))
    for path in ("/pricing", "/terms", "/refund"):
        page.goto(f"{BASE}{path}")
    assert not [u for u in hosts if "paddle" in u.lower() and "performcompass" not in u]

"""The footer carries the Feedback and Privacy links on every page and sits at the bottom."""

import os

import pytest
from playwright.sync_api import Page, expect

pytestmark = pytest.mark.ui

BASE = os.environ.get("BASE_URL", "http://localhost:8000")


@pytest.mark.parametrize("path", ["/", "/privacy", "/feedback", "/signin"])
def test_footer_links_on_every_page(page: Page, path: str) -> None:
    page.goto(f"{BASE}{path}")
    footer = page.get_by_test_id("footer")
    expect(footer).to_be_visible()
    expect(page.get_by_test_id("footer-feedback")).to_be_visible()
    expect(page.get_by_test_id("footer-privacy")).to_be_visible()
    expect(page.get_by_test_id("nav-feedback")).to_have_count(0)


def test_footer_is_at_bottom_of_a_short_page(page: Page) -> None:
    page.set_viewport_size({"width": 1280, "height": 900})
    page.goto(f"{BASE}/feedback")
    box = page.get_by_test_id("footer").bounding_box()
    assert box is not None
    assert box["y"] + box["height"] >= 900 - 2, "footer should reach the viewport bottom"
    overflow = page.evaluate("document.documentElement.scrollHeight - innerHeight")
    assert overflow <= 0 or box["y"] > 0

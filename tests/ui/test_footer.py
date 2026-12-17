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


def test_footer_wraps_without_overflow_on_mobile(page: Page):
    """At 390px links wrap inside the viewport; the brand sits below, left aligned."""
    page.set_viewport_size({"width": 390, "height": 844})
    page.goto(BASE)
    footer = page.get_by_test_id("footer")
    footer.scroll_into_view_if_needed()
    fb = footer.bounding_box()
    assert fb is not None
    assert page.evaluate("document.documentElement.scrollWidth") <= 390
    links = [
        page.get_by_test_id(t).bounding_box()
        for t in (
            "footer-feedback",
            "footer-pricing",
            "footer-terms",
            "footer-refund",
            "footer-privacy",
        )
    ]
    assert all(b and b["x"] >= 0 and b["x"] + b["width"] <= 390 for b in links)
    brand = footer.get_by_text("Perform Compass").bounding_box()
    assert brand is not None
    assert brand["x"] < 40  # left aligned, not pushed to the right edge
    assert brand["y"] > max(b["y"] for b in links)  # below the link rows

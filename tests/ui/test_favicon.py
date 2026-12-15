"""UI: the browser tab shows the Perform Compass icon (favicon, touch icon, manifest)."""

from __future__ import annotations

import os

import pytest
from playwright.sync_api import Page, expect

pytestmark = pytest.mark.ui

BASE = os.environ.get("BASE_URL", "http://localhost:8000")


def test_favicon_links_declared(page: Page):
    page.goto(BASE)
    expect(page.locator("link[rel='icon'][type='image/svg+xml']")).to_have_attribute(
        "href", "/favicon.svg"
    )
    expect(page.locator("link[rel='icon'][sizes='32x32']")).to_have_attribute(
        "href", "/favicon.ico"
    )
    expect(page.locator("link[rel='apple-touch-icon']")).to_have_attribute(
        "href", "/apple-touch-icon.png"
    )
    expect(page.locator("link[rel='manifest']")).to_have_attribute("href", "/manifest.webmanifest")


@pytest.mark.parametrize(
    "path,content_type",
    [
        ("/favicon.svg", "image/svg+xml"),
        ("/favicon.ico", "image/"),
        ("/apple-touch-icon.png", "image/png"),
        ("/icon-192.png", "image/png"),
        ("/icon-512.png", "image/png"),
        ("/icon-maskable-512.png", "image/png"),
    ],
)
def test_icon_files_resolve(page: Page, path: str, content_type: str):
    """Each icon must be a real image, not the SPA index.html fallback."""
    resp = page.request.get(f"{BASE}{path}")
    assert resp.ok, f"{path} -> {resp.status}"
    assert content_type in resp.headers["content-type"], resp.headers["content-type"]
    assert len(resp.body()) > 100


def test_manifest_icons_resolve(page: Page):
    manifest = page.request.get(f"{BASE}/manifest.webmanifest")
    assert manifest.ok
    data = manifest.json()
    assert data["name"] == "Perform Compass"
    assert data["icons"]
    for icon in data["icons"]:
        resp = page.request.get(f"{BASE}{icon['src']}")
        assert resp.ok and "image/png" in resp.headers["content-type"], icon["src"]

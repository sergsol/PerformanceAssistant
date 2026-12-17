"""The static site's security headers live in render.yaml. Guard them against weakening."""

from __future__ import annotations

from pathlib import Path

import yaml

BLUEPRINT = Path(__file__).resolve().parents[2] / "render.yaml"


def _headers() -> dict[str, str]:
    services = yaml.safe_load(BLUEPRINT.read_text())["services"]
    static = next(s for s in services if s.get("runtime") == "static")
    return {h["name"]: str(h["value"]) for h in static["headers"] if h["path"] == "/*"}


def _csp() -> dict[str, list[str]]:
    parts = [p.strip() for p in _headers()["Content-Security-Policy"].split(";") if p.strip()]
    return {p.split()[0]: p.split()[1:] for p in parts}


def test_csp_has_no_unsafe_script_sources():
    scripts = _csp()["script-src"]
    assert "'unsafe-inline'" not in scripts and "'unsafe-eval'" not in scripts
    assert "*" not in scripts and "https:" not in scripts


def test_csp_blocks_framing_plugins_and_base_tag_tricks():
    csp = _csp()
    assert csp["frame-ancestors"] == ["'none'"]
    assert csp["object-src"] == ["'none'"]
    assert csp["base-uri"] == ["'self'"]
    assert csp["default-src"] == ["'self'"]


def test_csp_allows_what_sign_in_and_the_api_need():
    csp = _csp()
    assert "https://accounts.google.com/gsi/client" in csp["script-src"]
    assert "https://accounts.google.com/gsi/" in csp["frame-src"]
    assert "https://accounts.google.com/gsi/" in csp["connect-src"]
    assert "https://api.performcompass.com" in csp["connect-src"]


def test_csp_allows_the_paddle_checkout_overlay():
    csp = _csp()
    for host in ("https://cdn.paddle.com", "https://sandbox-cdn.paddle.com"):
        assert host in csp["script-src"] and host in csp["style-src"]
    assert "https://buy.paddle.com" in csp["frame-src"]
    assert "https://sandbox-buy.paddle.com" in csp["frame-src"]
    assert "https://checkout-service.paddle.com" in csp["connect-src"]
    assert "https://sandbox-checkout-service.paddle.com" in csp["connect-src"]


def test_connect_src_has_no_wildcards():
    assert not any("*" in src for src in _csp()["connect-src"])


def test_other_security_headers_are_present():
    h = _headers()
    assert h["X-Frame-Options"] == "DENY"
    assert h["X-Content-Type-Options"] == "nosniff"
    assert "max-age=31536000" in h["Strict-Transport-Security"]
    assert h["Referrer-Policy"]
    assert "camera=()" in h["Permissions-Policy"]


def test_spa_rewrite_is_kept():
    services = yaml.safe_load(BLUEPRINT.read_text())["services"]
    static = next(s for s in services if s.get("runtime") == "static")
    assert {"type": "rewrite", "source": "/*", "destination": "/index.html"} in static["routes"]

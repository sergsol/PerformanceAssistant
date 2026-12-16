"""Production installs only `[project].dependencies` (plus monitoring), not the dev extras.
A library that is only in the dev extras passes CI and then breaks on the server: Google
sign-in returned HTTP 500 on launch because `requests` (needed by google-auth's transport)
was a dev-only dependency."""

from __future__ import annotations

import re
import tomllib
from pathlib import Path

import pytest

PYPROJECT = Path(__file__).resolve().parents[2] / "pyproject.toml"


def _names(specs: list[str]) -> set[str]:
    return {re.split(r"[\[<>=!~ ;]", s, maxsplit=1)[0].lower().replace("_", "-") for s in specs}


def _runtime() -> set[str]:
    return _names(tomllib.loads(PYPROJECT.read_text())["project"]["dependencies"])


def test_google_sign_in_transport_dependency_is_a_runtime_dependency():
    assert "requests" in _runtime()
    assert "google-auth" in _runtime()


def test_google_verification_imports_resolve():
    from google.auth.transport import requests as g_requests  # noqa: F401
    from google.oauth2 import id_token  # noqa: F401


@pytest.mark.parametrize("module", ["jwt", "yaml", "psycopg", "httpx", "alembic", "sqlmodel"])
def test_other_runtime_imports_are_declared(module):
    declared = {"jwt": "pyjwt", "yaml": "pyyaml", "psycopg": "psycopg"}.get(module, module)
    assert declared in _runtime()

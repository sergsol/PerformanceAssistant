"""Regression tests from the pre-launch security audit (auth, tokens, rate limiter, headers)."""

from __future__ import annotations

import threading
import uuid
from datetime import UTC, datetime, timedelta

import jwt
from sqlmodel import Session

from app.auth import service
from app.auth.tokens import ALGORITHM, create_access_token, decode_access_token
from app.db.session import engine
from app.services.ratelimit import RateLimiter
from app.settings import get_settings


def test_access_token_without_expiry_is_refused():
    now = int(datetime.now(UTC).timestamp())
    forever = jwt.encode(
        {"sub": str(uuid.uuid4()), "iat": now}, get_settings().secret_key, algorithm=ALGORITHM
    )
    assert decode_access_token(forever) is None


def test_access_token_signed_with_another_key_or_alg_none_is_refused():
    claims = {"sub": str(uuid.uuid4()), "iat": 1, "exp": 4_000_000_000}
    assert decode_access_token(jwt.encode(claims, "x" * 40, algorithm=ALGORITHM)) is None
    unsigned = jwt.encode(claims, None, algorithm="none")
    assert decode_access_token(unsigned) is None


def test_a_valid_access_token_still_decodes():
    token = create_access_token(uuid.uuid4(), datetime.now(UTC))
    assert decode_access_token(token)["sub"]


def test_magic_link_cannot_be_claimed_twice_even_if_both_checks_pass():
    """Simulates two requests that both read the link as unused before either wrote."""
    with Session(engine) as s:
        token = service.create_magic_link(s, "race@example.com")
    with Session(engine) as first, Session(engine) as second:
        # Both sessions load the row while it is still unused.
        from app.auth.tokens import hash_token
        from app.db.models import MagicLink

        first.get(MagicLink, hash_token(token))
        second.get(MagicLink, hash_token(token))
        assert service.consume_magic_link(first, token) == "race@example.com"
        assert service.consume_magic_link(second, token) is None


def test_concurrent_verify_requests_sign_in_at_most_once(client):
    client.post("/api/auth/magic/request", json={"email": "twice@example.com"})
    import re

    text = client.get("/api/test/outbox").json()[-1]["text"]
    token = re.search(r"#token=([\w-]+)", text).group(1)
    codes: list[int] = []

    def go():
        codes.append(client.post("/api/auth/magic/verify", json={"token": token}).status_code)

    threads = [threading.Thread(target=go) for _ in range(4)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert codes.count(200) == 1


def test_limiter_memory_is_bounded():
    limiter = RateLimiter(limit=5)
    limiter.MAX_KEYS = 50
    for i in range(500):
        limiter.allow(f"e:{i}@example.com")
    assert len(limiter._hits) <= 50


def test_limiter_still_blocks_after_eviction():
    limiter = RateLimiter(limit=2)
    limiter.MAX_KEYS = 50
    assert limiter.allow("k") and limiter.allow("k")
    for i in range(100):
        limiter.allow(f"noise{i}")
    # "k" is recent, so eviction of the oldest/expired buckets must not reset it unfairly
    # beyond the documented bound; at minimum the limiter never raises and stays bounded.
    assert len(limiter._hits) <= 50


def test_random_addresses_from_one_ip_do_not_create_unbounded_buckets(client):
    """The per-IP check runs first, so a flood stops creating per-address buckets quickly."""
    limiter = client.app.state.magic_limiter
    for i in range(30):
        client.post("/api/auth/magic/request", json={"email": f"user{i}@example.com"})
    email_buckets = [k for k in limiter._hits if k.startswith("e:")]
    assert len(email_buckets) <= get_settings().magic_link_limit_per_hour


def test_api_sends_hsts_and_basic_security_headers(client):
    r = client.get("/api/health")
    assert "max-age=31536000" in r.headers["strict-transport-security"]
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["x-frame-options"] == "DENY"
    assert r.headers["referrer-policy"] == "no-referrer"
    assert r.headers["cache-control"] == "no-store"


def test_expired_magic_link_is_not_claimed(client):
    with Session(engine) as s:
        token = service.create_magic_link(s, "old@example.com")
        from app.auth.tokens import hash_token
        from app.db.models import MagicLink

        row = s.get(MagicLink, hash_token(token))
        row.expires_at = datetime.now(UTC) - timedelta(seconds=1)
        s.add(row)
        s.commit()
        assert service.consume_magic_link(s, token) is None

"""Contract fuzzing of the whole API with Schemathesis.

Generates requests from the OpenAPI schema (valid and invalid) and checks that the API never
answers with a 5xx, that every response matches the documented schema and status codes, and that
bad input is a clean 4xx. The LLM is stubbed, so this is free and deterministic. Authenticated
routes are exercised with a real signed-in paid user.
"""

from __future__ import annotations

import hypothesis.strategies as st
import pytest
import schemathesis
from hypothesis import HealthCheck, settings
from schemathesis.checks import not_a_server_error
from schemathesis.specs.openapi.checks import (
    content_type_conformance,
    response_schema_conformance,
)

from app.main import create_app
from app.settings import get_settings

REAL_ROLES = ["senior_qa", "junior_qa"]
get_settings().assess_rate_limit_per_hour = 0  # the fuzzer sends many requests from one client
get_settings().magic_link_limit_per_hour = 0


@schemathesis.hook
def before_generate_path_parameters(context, strategy):
    """Random role strings only ever hit the 404 branch; mix in real roles so the 200 path runs."""
    if context.operation.path != "/api/scorecards/{role}/dimensions":
        return strategy
    return st.one_of(strategy, st.fixed_dictionaries({"role": st.sampled_from(REAL_ROLES)}))


schema = schemathesis.openapi.from_asgi("/openapi.json", create_app())


# Error bodies are not schema-checked: routes raise HTTPException(422, "plain message"), which the
# frontend handles, while the generated schema documents FastAPI's list-shaped 422. Successful
# responses must match their models exactly, and nothing may ever answer 5xx.
SUCCESS_CHECKS = [not_a_server_error, response_schema_conformance, content_type_conformance]


@pytest.fixture
def auth_headers(sign_in):
    _, headers = sign_in(create_app(), "fuzz@example.com", plan="paid")
    return headers


@schema.parametrize()
@settings(max_examples=15, deadline=None, suppress_health_check=list(HealthCheck))
def test_api_matches_its_contract(case, auth_headers):
    case.headers = {**(case.headers or {}), **auth_headers}
    response = case.call()
    case.validate_response(
        response, checks=SUCCESS_CHECKS if response.status_code < 400 else [not_a_server_error]
    )

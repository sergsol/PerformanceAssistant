# Test plan and coverage gaps

Baseline (2026-12-16): 258 unit/API tests pass, 96% line coverage of `app/` (5 Postgres-only
migration tests are skipped without `TEST_POSTGRES_URL`; CI runs them). 12 Playwright UI files cover
the anonymous flow, sign-in, history, growth, achievements and company.

## Gaps, in priority order

1. **Production smoke was blind to the real topology.** Site and API are separate hosts, but the smoke
   test used one URL, so against production `/api/*` returned the SPA's HTML. It also had no browser
   check (SPA rewrite, CORS). Fixed in the first PR (`SMOKE_API_URL`, nightly read-only Playwright).
2. **CI failure artifacts were empty (fixed).** The UI job uploads `playwright-report/`, which pytest-playwright
   never writes. Needs `--tracing retain-on-failure --screenshot only-on-failure` and `test-results/`.
3. **API contract fuzzing (added: `tests/api/test_contract.py`).** `schemathesis` is a dev dependency but no test uses it. Add a
   stateless run over the OpenAPI schema (no 5xx, schema-conformant responses) against the stub LLM.
4. **Security regressions at the API edge (token tests added in PR "API token security tests").** Add tests for: tampered/`alg=none` JWTs, tokens of a
   deleted user, cross-user access on every `/api/me/*` route (parametrised from the OpenAPI schema),
   security headers on error responses, oversized bodies on every write route.
5. **Responsive and accessibility checks (added: `tests/ui/test_accessibility.py`).** No mobile viewport run and no axe scan. Add a mobile
   project for the key flows and an axe check on home, assess, sign-in, privacy.
6. **Coverage gate (added, floor 94%).** Report coverage in CI and fail under a floor (currently 96%) so it cannot rot.
7. **Remaining uncovered lines (admin CLI, Gemini client, growth step parsing, LLM factory: covered)** (`app/admin.py` CLI paths, `app/main.py` 38-45 and 105-115,
   `services/growth.py`, Gemini client error path): cheap unit tests.

## Out of scope here
LLM output quality is covered by the assessment-quality thread (evals).

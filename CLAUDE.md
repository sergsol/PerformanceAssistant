# PerformanceAssistant (PerfReviewBot)

AI self-assessment coaching tool. The user picks a role and level, describes what they did this review cycle, and gets Below / Meets / Exceeds per scorecard dimension plus an overall verdict, gaps and recommendations. It is a rehearsal tool, not an HR system, and the UI and copy must keep saying so.

Core judgment the whole product (and the evals) protect: volume of low-level work is not seniority. "I write tests and report bugs" is solid execution but caps at Meets; with the other dimensions empty a Senior lands at "Meets, trending Below", never Exceeds. Do not change prompts, scorecards or result schemas in a way that weakens this.

Background docs (read, do not copy here): `README.md`, `PROJECT.md`, `docs/PRD.md`, `docs/ROADMAP.md`, `docs/TEST-PLAN.md`, `docs/OBSERVABILITY.md`, `docs/ANALYTICS.md`, `docs/LAUNCH-ACCOUNTS.md`, `docs/LAUNCH-BILLING.md`, `docs/compliance/`.

## Stack and layout
- Backend: FastAPI + SQLModel, Python 3.12, in `app/`.
  - `app/main.py`: `create_app()` mounts routers; account, reminder and billing routers are only mounted when their flag is on.
  - `app/routes/`: `api.py` (anonymous `POST /api/assess`, health, metrics) and `api_*.py` for the signed-in tier (auth, history, company, achievements, growth, reminders, billing).
  - `app/services/assessor.py`: profile + scorecard + input -> prompt -> LLM -> `AssessResult`. `app/services/llm/` holds the providers (`gemini`, `openai`, `stub`; `groq` is also a configured name) behind one base interface.
  - `app/scorecard/`: `scorecard.yaml` and `role_families.yaml` are data, read through `loader.py`. Role lists exist in the frontend too; `tests/unit/test_roles_sync.py` keeps them in sync.
  - `app/schemas/`: the AI contract (`request.py`, `result.py`) and per-feature schemas. `app/auth/`, `app/billing/` (Paddle), `app/db/` (models, session), `app/settings.py` (all config, env-driven).
  - `migrations/` is Alembic (`alembic upgrade head`; needs `DATABASE_URL`). Schema changes need a migration plus a check in `tests/unit/test_migrations.py`.
- Frontend: React 18 + Vite + Tailwind + react-router in `frontend/src` (`pages/`, `components/`, `api/`, `context/`). Build: `cd frontend && npm ci && npm run build` (runs `tsc` first). The backend serves the build in CI; in production it is a separate static site.
- `evals/`: AI behaviour evals (deepeval, datasets in `evals/datasets/*.jsonl` per role family), live key required. `ops/backup.sh`: DB backup used by the backup workflow. `render.yaml`: Render blueprint.
- Data model (`app/db/models.py`): `User`, `Identity`, `MagicLink`, `RefreshToken` (auth); `Assessment` (saved history); `CompanyProfile`, `UserPrefs`, `Achievement`, `GrowthGoal` (signed-in features); `ReminderPrefs`, `ReminderLog`; `BillingAccount`, `BillingEvent`. Anonymous use writes none of these.
- Frontend routes (`App.tsx`): `/` home, `/assess` flow, `/privacy` `/terms` `/refund` `/pricing` `/feedback`, signed-in pages `/history` `/growth` `/achievements` `/company`, auth `/signin` `/auth/confirm`, plus `/billing/return` and `/reminders/unsubscribe`. Unknown paths redirect to `/`.
- API entry points: `POST /api/assess` (anonymous), `GET /api/scorecards/{role}/dimensions`, `GET /api/health`, `GET /api/health/db`, `GET /api/metrics` (bearer token, disabled when `METRICS_TOKEN` is empty). `/openapi.json` and `/docs` are served only when `APP_ENV=test`; Schemathesis tests read the schema.

## Config and deploy
- Config is env-driven through `app/settings.py`; `.env.example` lists names only. `LLM_PROVIDER`: `openai` is primary in production, `gemini` is the alternative (`gemini-2.5-flash` in production via `GEMINI_MODEL`; the code default differs, so check `settings.py` and `render.yaml` before relying on a model name). `stub` returns deterministic fake assessments and is what all tests use.
- Render, Frankfurt. Backend is a Docker web service (`api.performcompass.com`); frontend is a static site (`performcompass.com`, also `topperformer.onrender.com`) and needs a `/*` -> `/index.html` rewrite. Frontend build vars (`VITE_API_URL`, `VITE_FEEDBACK_*`, `VITE_ANALYTICS_*`, `VITE_ACCOUNTS`, `VITE_GOOGLE_CLIENT_ID`) go on the static site. Backend vars (`DATABASE_URL`, `SECRET_KEY`, `LLM_PROVIDER`, `OPENAI_API_KEY`, `GEMINI_MODEL`, mail and Paddle keys) go on the backend service. The free tier cold-starts, so the UI has a wake banner (`WakeBanner.tsx`).
- Feature flags, all off by default: `ENABLE_ACCOUNTS` (sign-in by Google or email link, saved history, company profile, growth), `ENABLE_REMINDERS` (needs accounts and `REMINDERS_TOKEN`), `ENABLE_BILLING` (Paddle, needs accounts). With accounts on, the app refuses to start without a mail provider, a strong `SECRET_KEY` and exact `CORS_ORIGINS`.
- Anonymous `/api/assess` is guarded by a per-IP hourly limit, a global daily cap, and min/max input length (all in settings). Keep these guards when touching the endpoint.

## Spec index (`openspec/specs/`)
`abuse-protection`, `analytics`, `branding`, `cold-start`, `export-compare`, `feedback`, `input-validation`, `llm-provider`, `multilingual-output`, `privacy`, `role-scorecards`, `self-assessment`. Free tier has print only (no JSON export or upload); see `export-compare`. Changes in flight: `accounts-with-history`, `goal-reminders`, `payments-and-invoicing` under `openspec/changes/`.

## Workflow
- Spec-driven with OpenSpec. `openspec/specs/` is current behaviour, `openspec/changes/` is work in flight, `openspec/config.yaml` has project context and rules. Propose with `/openspec-propose`, implement with `/openspec-apply-change`, archive after merge. Read the relevant spec before changing behaviour and update it with the change.
- Use a feature branch and open a draft PR; do not push to `main`. CI must be green before a PR is ready.
- `AGENTS.md` is a shorter guide for other agents; keep it consistent with this file.

## Tests (Python only)
- Pytest for unit and API, `pytest-playwright` for UI. Do not add Jest, Cypress or other stacks. Layout: `tests/unit`, `tests/api`, `tests/ui` (marker `ui`), `tests/smoke` (marker `smoke`, runs against a deployed `SMOKE_URL`), `evals/` (marker `evals`).
- `tests/conftest.py` forces test env before importing the app: SQLite, `LLM_PROVIDER=stub`, accounts, reminders and billing on, fake Paddle values. It resets the schema between tests, except UI and smoke tests. Sign-in helpers use the real magic-link flow with an in-memory mail outbox.
- Run: `pytest tests/unit tests/api` (CI adds `--cov=app --cov-fail-under=94`). UI tests need a built frontend and a running server: `alembic upgrade head`, `uvicorn app.main:app --port 8000`, then `BASE_URL=http://localhost:8000 pytest tests/ui -m ui`. Pass `--tracing retain-on-failure` to keep traces.
- When something fails, re-run only the failing tests while fixing, not the whole suite.
- Every behaviour change needs a new or updated test; follow the existing style in `tests/ui`: `get_by_role` / `get_by_text` locators and `expect(...)` assertions. Accessibility is checked with axe in `test_accessibility.py`.
- Tooling in the `dev` extra: pytest, pytest-asyncio, pytest-cov, pytest-playwright, axe-playwright-python, schemathesis, deepeval, ruff. Install with `pip install -e ".[dev]"` and `playwright install chromium`.
- Test layers: unit (assessor, compare, migrations, reminder logic, role sync), API (contract, auth, token security, hardening, billing, history), UI (flow, sign-in, history, billing UI, legal pages, footer, accessibility, phone viewport), nightly smoke against production, evals for the non-deterministic AI behaviour (calibration, consistency, anti-inflation).
- Prefer asserting on stable behaviour (roles, labels, text, API contract) over CSS selectors. For anything LLM-dependent in the regular suite, use the stub provider; only `evals/` talks to a real model.
- Do not put live API keys in tests, fixtures or CI logs. Paddle and mail values in tests are fakes.
- Lint and format before pushing: `ruff check app/ tests/` and `ruff format --check app/ tests/` (line length 100).
- CI (`.github/workflows/ci.yml`): lint, unit-and-api, ui, backup dry-run, evals (skipped without a key). A nightly smoke workflow hits production. A failure from infrastructure (for example a Docker registry rate limit) is re-run once, never skipped.

## Security and quality checklist for changes
- New endpoint: decide anonymous vs signed-in, use `get_current_user` from `app/auth/deps.py` for signed-in routes, rate limit if it can be abused or costs money, add API tests for 401/403/validation, and check it appears correctly in the OpenAPI contract test.
- New table or column: Alembic migration, model change, migration test, and a retention/processing note in `docs/compliance/` if it holds personal data.
- Result text is written in the language of the self-report while the UI chrome is English only (`openspec/specs/multilingual-output`); keep prompts compatible with that.
- Frontend change: run `npm run build` (type check included), then the affected `tests/ui` tests; check a phone-width viewport.
- Dependency change: edit `pyproject.toml` or `frontend/package.json` and keep lockfiles consistent; `tests/unit/test_runtime_dependencies.py` checks runtime imports.
- Billing and email code paths: never call real Paddle or the mail provider from tests.

## Rules that must not be broken
- Never ask for, print or commit secrets. Keep them out of git and out of `.env` files in git. Secrets are set in the Render dashboard or GitHub Actions secrets only; docs and `.env.example` hold names, not values.
- The public anonymous flow stores no user content and the model sees only role context, not personal data. Any change touching input handling, logging, analytics or LLM prompts must preserve that and update the Privacy page (`frontend/src/data/legal.ts`) and `docs/compliance/` if processing changes. `tests/api/test_anonymous_writes_nothing.py` guards this.
- Do not log request bodies or assessment text. Observability (Sentry, metrics) must stay free of user content.
- Machine tokens (`/api/metrics`, reminders) are compared in constant time; keep it that way.
- Keep repo content free of personal details of the owner and of private business notes (pricing, payment research, company details). Those live outside git.

## Common commands
```
pip install -e ".[dev]" && playwright install chromium
pytest tests/unit tests/api -q                  # fast, stubbed LLM
pytest tests/api/test_auth.py -q                # one file while iterating
ruff check app/ tests/ && ruff format app/ tests/
alembic upgrade head                            # needs DATABASE_URL (SQLite is fine locally)
uvicorn app.main:app --reload --port 8000
cd frontend && npm ci && npm run dev            # Vite dev server; set VITE_API_URL
pytest -m smoke --no-cov                        # needs SMOKE_URL (and SMOKE_API_URL)
```

## Pitfalls
- UI tests run against a separately started server that owns the database; do not wipe tables from the test process (the `fresh_db` fixture skips `ui` and `smoke` for that reason).
- Sign-in UI tests request many magic links from one IP; CI sets `MAGIC_LINK_LIMIT_PER_HOUR=0` and `ASSESS_RATE_LIMIT_PER_HOUR=0` for that. Do not weaken the real limits in code.
- Auth cookies and CORS: with accounts on, `CORS_ORIGINS` must list exact origins (no wildcard) and the site and API are separate hosts in production.
- Settings are cached with `lru_cache`; tests that change env must set it before app import (see `tests/conftest.py`) or clear the cache.
- Branding: the product domain is performcompass.com; older docs may still say topperformer.

## Working style
- The owner is a senior QA automation engineer (Python, Playwright, Pytest). Skip beginner explanations; explain test design choices and trade-offs briefly.
- Prefer small, focused PRs with tests. If a spec, doc and code disagree, say so in the PR rather than silently picking one.

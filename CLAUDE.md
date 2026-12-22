# PerformanceAssistant (PerfReviewBot)

AI self-assessment coaching tool: user picks role and level, describes the review cycle, gets Below / Meets / Exceeds per scorecard dimension. It is a rehearsal tool, not an HR system. Product background: `README.md`, `PROJECT.md`, `docs/PRD.md`.

## Stack and layout
- Backend: FastAPI + SQLModel in `app/`; scorecards in `app/scorecard/*.yaml`; migrations in `migrations/` (Alembic).
- Frontend: React + Vite + Tailwind in `frontend/`.
- LLM: OpenAI is primary, Gemini (`gemini-2.5-flash`) is the alternative, chosen by `LLM_PROVIDER`; `stub` for tests.
- Deploy: Render. Backend web service (Docker) plus a static frontend that needs a `/*` -> `/index.html` rewrite. `VITE_*` vars go on the static site; `DATABASE_URL`, `SECRET_KEY`, `LLM_PROVIDER`, `OPENAI_API_KEY`, `GEMINI_MODEL` go on the backend. Details in `openspec/config.yaml` and `render.yaml`.

## Workflow
- Spec-driven with OpenSpec: current behaviour is in `openspec/specs/`. Propose changes with `/openspec-propose`, implement with `/openspec-apply-change`, archive when merged.
- Read the relevant spec before changing behaviour; update it when behaviour changes.

## Tests (Python only)
- Pytest for unit and API, Playwright via pytest-playwright for UI, under `tests/` (`unit`, `api`, `ui`, `smoke`). AI evals use the `evals` marker and need a live key.
- Every behaviour change needs a new or updated test.
- Lint and format: `ruff check app/ tests/` and `ruff format --check app/ tests/`. CI enforces a coverage floor; see `docs/TEST-PLAN.md`.

## Rules
- Never ask for, print or commit secrets. Keep them out of git; `.env.example` lists names only.
- The public app stores no user content. Any change touching input, logging or analytics must keep that true and update the Privacy page.
- The signed-in tier is behind `ENABLE_ACCOUNTS` and billing behind `ENABLE_BILLING`; both are off by default.
- The owner is a senior QA automation engineer: explain test choices briefly and prefer Playwright + Pytest idioms.

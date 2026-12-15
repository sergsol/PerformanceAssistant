# Agent guide

Spec-driven development with OpenSpec: specs in `openspec/specs/` describe current behaviour;
propose changes with `/openspec-propose`, implement with `/openspec-apply-change`, and archive
when merged. Project context and rules live in `openspec/config.yaml`.

- Stack: FastAPI backend (`app/`), React/Vite frontend (`frontend/`), Render deploy.
- Tests: `pytest` (unit, API, Playwright UI under `tests/`), lint with `ruff check app/ tests/`.
- Never print or commit secrets.

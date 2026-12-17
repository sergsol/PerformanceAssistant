## Why

Before the public launch we have no measurement of how good the verdicts are. `evals/datasets/` holds 51 labelled self-reports (QA, Dev, PO) but there is no `tests/evals` package and the CI `evals` job is disabled (`if: false`). We need numbers on accuracy, stability and robustness, and a cheap way to re-run them after each prompt, scorecard or provider change (OpenAI vs Gemini).

## What Changes

- Add a `tests/evals` Pytest package (marker `evals`) that runs the assessor against labelled datasets and reports accuracy, ±1-band accuracy and a confusion matrix per role and level.
- Add a new multilingual dataset (EN/RU/UA; weak/average/strong; short/detailed; informal/typos) where each case has an acceptable band range, not a single label.
- Add consistency checks (same input repeated N times) and robustness checks (prompt injection, irrelevant text, role-switch attempts, gibberish, evidence grounding, response language).
- Add a spend guard: every live run prints an estimated cost first and refuses to call a provider without `--confirm-spend`.
- Add **model comparison**: the same suite runs against several providers/models (OpenAI, Gemini, optionally Claude) and one report compares quality, token cost and latency side by side, with a regression gate against a stored baseline so a model switch or cost-cutting change shows what quality was traded away.
- Add per-run **cost and latency tracking** (tokens in/out, USD per call and per 1,000 assessments, p50/p95 latency, error/retry rate), reusing the app's existing LLM metrics.
- Add an optional **LLM-as-judge** rubric (feedback quality: specificity, groundedness, actionability) on a small sample, kept separate from the deterministic checks.
- Add a Playwright smoke test against https://performcompass.com (opt-in, one assessment per run).
- Write a JSON and Markdown report per run; re-enable the CI `evals` job as manual/scheduled with the guard.
- Stub-backed tests of the eval harness itself (metrics, dataset validation, spend guard) run in normal CI at zero cost.

## Capabilities

### New Capabilities
- `assessment-quality-evals`: how assessment quality is measured (datasets, metrics, thresholds, spend control, reports, production smoke).

### Modified Capabilities
<!-- None: product behaviour does not change. -->

## Impact

- New: `tests/evals/`, `evals/datasets/multilingual_cases.jsonl`, `evals/reports/` (gitignored), CI workflow `evals` job.
- Changed: `pyproject.toml` (marker options only), `.github/workflows/ci.yml`, `.gitignore`.
- No change to `app/`. Evals call the assessor in-process with the configured provider; keys come from the environment and are never printed or committed.
- Optional new provider client for Claude (Anthropic) behind `LLMClient`, used only by evals unless later promoted to the app; no new runtime dependency (plain `httpx`, like the existing clients).
- Real LLM cost: estimated about $0.3-0.6 per full run (~130 calls); the prod smoke adds 1-2 calls against the public daily cap (300) and per-IP limit (20/hour).

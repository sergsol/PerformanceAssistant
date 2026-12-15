## Context

`assess(req, client, role, temperature)` in `app/services/assessor.py` is a pure pipeline around an injected `LLMClient`; providers are OpenAI, Gemini, stub (`get_llm_client`). Existing datasets are JSONL with `scorecard_role`, `expected_band`, `note`, `self_report`. The API enforces a 400-character minimum, 20/hour per IP and a 300/day global cap. See proposal.md for motivation.

## Goals / Non-Goals

**Goals:**
- Reproducible quality numbers per provider/model, cheap enough to run before every release.
- Harness logic fully testable on the stub in normal CI.

**Non-Goals:**
- Changing prompts or scorecards (this change only measures).
- Statistical significance claims; this is a launch gate, not a benchmark.
- Looking up provider account balances (not available to code without admin keys).

## Decisions

- **In-process calls to `assess()`**, not HTTP, for datasets: no rate limit, no daily cap, exact token control. Only the prod smoke goes through the browser.
- **Band ranges** (`expected_min`/`expected_max`) in the new dataset; legacy datasets map a single label to a range of itself, with ±1 reported separately.
- **Metrics module** (`tests/evals/metrics.py`) is pure and unit-tested on the stub.
- **Spend guard** as a pytest option `--confirm-spend` plus env `EVALS_MAX_CALLS`; cost estimate uses a per-model price table kept in one file and labelled approximate. Alternative considered: a LiteLLM-style usage tracker, rejected as an extra dependency.
- **Grounding check** is lexical (distinctive-token overlap), cheap and deterministic; an LLM-judge was rejected for cost and circularity.
- **Reports** written to `evals/reports/` (gitignored), uploaded as CI artifacts.
- **Prod smoke** uses `pytest-playwright`, marker `prod_smoke`, skipped unless `PROD_BASE_URL` is set; one assessment per run.
- **CI**: the `evals` job becomes manual (`workflow_dispatch`) plus the weekly schedule with a small sample, using repository secrets; no keys in the repo.

## Risks / Trade-offs

- Labels are subjective and written by one person → ranges instead of points, and notes explaining each label; expect disagreement to surface as "dataset issue" rather than "model bug".
- Non-determinism makes small deltas noise → repeat runs and thresholds with margin.
- Cost drift if models change → price table is explicit and the guard shows the estimate each time.
- Prod smoke consumes public quota → one call per run, opt-in only.

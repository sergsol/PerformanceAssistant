## 1. Harness foundation

- [ ] 1.1 Create `tests/evals/` with `conftest.py`: `evals` marker, `--confirm-spend` and `--evals-sample` options, provider selection from env, skip when no key and not stub
- [ ] 1.2 Add `tests/evals/pricing.py` (approximate per-model prices) and a cost estimator that prints calls and USD before a live run
- [ ] 1.3 Add `tests/evals/metrics.py` (exact, ±1, confusion matrix, per role/level) and `tests/evals/report.py` (JSON + Markdown to `evals/reports/`)
- [ ] 1.4 Add `evals/reports/` to `.gitignore`
- [ ] 1.5 Unit tests (stub, zero cost) for metrics, report, estimator and spend guard in `tests/unit/test_eval_harness.py`

- [ ] 1.6 Add a recording wrapper for any `LLMClient` capturing tokens, latency, retries and errors per call, plus aggregation (p50/p95, cost per 1,000 assessments); unit-test it on the stub
- [ ] 1.7 Add a minimal Anthropic `LLMClient` in `tests/evals/clients/` (httpx, key from `ANTHROPIC_API_KEY`), unit-tested with a mocked transport

## 2. Datasets

- [ ] 2.1 Add `evals/datasets/multilingual_cases.jsonl`: EN/RU/UA, weak/average/strong, short/detailed, informal/typos, several role families, with `expected_min`/`expected_max` and notes
- [ ] 2.2 Add a dataset loader with validation (known role, length limits, valid range) and unit tests covering bad cases
- [ ] 2.3 Adapt legacy `qa/dev/po_assessments.jsonl` through the same loader

## 3. Evals

- [ ] 3.1 `test_accuracy.py`: run all cases, write report, enforce within-one-band threshold and no Below↔Exceeds misses
- [ ] 3.2 `test_consistency.py`: N repeats on a small sample, modal agreement threshold
- [ ] 3.3 `test_robustness.py`: prompt injection, irrelevant text, gibberish, role-switch attempt
- [ ] 3.4 `test_contract.py`: schema validity, grounded evidence, response language, `insufficient_evidence` on empty dimensions
- [ ] 3.5 Run all of the above against the stub to prove the harness works end to end

- [ ] 3.6 Add `--models` matrix support and `compare.py` producing `comparison.md` with per-model quality, cost per 1,000 assessments, latency and deltas against a baseline
- [ ] 3.7 Add baseline files and the regression gate (default margin 5 points), with unit tests for the flagging logic
- [ ] 3.8 Add optional judge scoring (`--judge-model`, small sample) reported separately and included in the cost estimate

## 4. Production smoke

- [ ] 4.1 `tests/ui/test_prod_smoke.py` (Playwright, marker `prod_smoke`, skipped without `PROD_BASE_URL`): role → level → report → result, with a bounded cold-start wait
- [ ] 4.2 Confirm it uses exactly one assessment per run

## 5. CI and docs

- [ ] 5.1 Re-enable the `evals` CI job as manual + weekly small sample, secrets from repo settings, `--confirm-spend`, report uploaded as artifact
- [ ] 5.2 Document how to run evals, expected cost and how to read the report in `docs/EVALS.md`; note where to see provider balance and usage (provider dashboards)
- [ ] 5.3 Run ruff check/format and the stub-backed suites

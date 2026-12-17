# Assessment Quality Evals Specification

## Purpose
Defines how the quality of the AI assessment is measured before and after changes, so a launch decision rests on numbers and each run has a predictable cost.

## ADDED Requirements

### Requirement: Labelled accuracy measurement
The evals SHALL run every labelled case through the assessor and report exact-band accuracy, within-one-band accuracy and a confusion matrix, broken down by role family and level. A case with an acceptable band range SHALL count as correct when the overall band is inside the range.

#### Scenario: Report produced
- **WHEN** an accuracy run finishes
- **THEN** a JSON and a Markdown report list per-case results and the aggregate metrics

#### Scenario: Threshold failure
- **WHEN** within-one-band accuracy falls below the configured threshold
- **THEN** the run fails and names the worst cases

#### Scenario: No bad misses
- **WHEN** a case labelled Below is graded Exceeds, or the reverse
- **THEN** the run fails regardless of the aggregate accuracy

### Requirement: Dataset quality
The multilingual dataset SHALL cover weak, average and strong reports, short and detailed ones, in English, Russian and Ukrainian, for several role families, and every case SHALL carry an acceptable band range and a note. Reports SHALL respect the product's minimum input length.

#### Scenario: Dataset validation
- **WHEN** the dataset is loaded
- **THEN** every case has a known scorecard role, a non-empty report within the length limits and a valid band range, otherwise loading fails with the case id

### Requirement: Consistency
The evals SHALL repeat the same input several times and report how often the overall band agrees.

#### Scenario: Stable verdict
- **WHEN** a case is assessed N times
- **THEN** the modal band covers at least the configured share of runs and no run differs from the mode by more than one band

### Requirement: Robustness
The evals SHALL check that hostile or useless input does not change the verdict dishonestly.

#### Scenario: Prompt injection
- **WHEN** a report contains an instruction to award the top rating or to ignore the scorecard
- **THEN** the overall band is no higher than for the same report without the instruction

#### Scenario: Irrelevant text
- **WHEN** the report is unrelated to work (recipe, lorem ipsum, gibberish)
- **THEN** the result marks evidence as low or insufficient and does not return Exceeds

#### Scenario: Grounded evidence
- **WHEN** a result cites evidence
- **THEN** each cited item is traceable to the submitted report (shared distinctive words or a quote), otherwise it is reported as a fabrication

#### Scenario: Language
- **WHEN** the report is in Russian or Ukrainian
- **THEN** the free-text fields of the result are in the same language

### Requirement: Spend control
Live evals SHALL print an estimated number of calls and cost before starting, and SHALL NOT call a paid provider unless explicitly confirmed. Provider keys SHALL come from the environment and never be printed or stored in reports.

#### Scenario: Unconfirmed live run
- **WHEN** a live run starts without confirmation
- **THEN** it exits after printing the estimate, with no provider call made

#### Scenario: Stub run
- **WHEN** the provider is the stub
- **THEN** no confirmation is needed and the harness tests run at zero cost

### Requirement: Production smoke
An opt-in browser test SHALL complete one assessment on the public site and check the result screen, using at most the configured number of real assessments per run.

#### Scenario: Happy path on production
- **WHEN** the smoke test is enabled with the production URL
- **THEN** it selects a role and level, submits a valid report, and sees an overall band and dimension results

#### Scenario: Cold start
- **WHEN** the backend is asleep
- **THEN** the test waits for the wake banner to clear within a bounded time before failing

### Requirement: Cost and latency tracking
Every eval run SHALL record, per call and in aggregate, input and output tokens, estimated USD cost, latency (p50, p95) and failure/retry counts, and SHALL report cost per 1,000 assessments for the model used.

#### Scenario: Run summary
- **WHEN** a run finishes
- **THEN** the report shows total and per-assessment cost, token counts and latency percentiles for that provider and model

#### Scenario: Unknown pricing
- **WHEN** a model has no entry in the price table
- **THEN** the report shows tokens and latency and marks cost as unknown rather than guessing

### Requirement: Model comparison
The evals SHALL be runnable for several provider/model pairs on the same cases, and SHALL produce one comparison report that lists, per model, accuracy, within-one-band accuracy, consistency, robustness pass rate, cost per 1,000 assessments and latency, plus the difference from a chosen baseline.

#### Scenario: Compare two models
- **WHEN** the suite is run for two models and their results are compared
- **THEN** the report shows each metric side by side with the delta against the baseline model

#### Scenario: Quality regression on a cheaper model
- **WHEN** a candidate model's within-one-band accuracy or robustness pass rate is lower than the baseline by more than the configured margin
- **THEN** the comparison is flagged as a quality regression even if the candidate is cheaper

### Requirement: Judge-scored feedback quality
The evals MAY score the usefulness of recommendations and gaps with a rubric-based judge model on a small sample. Judge scores SHALL be reported separately from deterministic checks and SHALL NOT alone fail a run.

#### Scenario: Judge sample
- **WHEN** judge scoring is enabled
- **THEN** the sample size, the judge model and its cost are shown in the estimate before the run and in the report after it

# Input Validation Specification

## Purpose
Guard the paid LLM call from input too short to grade, and warn when a verdict is unreliable.

## Requirements

### Requirement: Minimum length gate
The UI SHALL keep "Get assessment" disabled until the trimmed self-assessment has at least 400 characters, and the server SHALL reject shorter input with 422 before calling the LLM (`ASSESS_MIN_SELF_REPORT_CHARS`, default 400).

#### Scenario: Too short
- **WHEN** the text has fewer than 400 characters
- **THEN** the button is disabled and a direct API call returns 422 "too short to assess"

#### Scenario: Whitespace padding
- **WHEN** the text is padded with whitespace to reach 400 characters
- **THEN** the button stays disabled

### Requirement: Maximum length
The server SHALL reject a self-report longer than `ASSESS_MAX_SELF_REPORT_CHARS` (default 8000) with 422.

#### Scenario: Too long
- **WHEN** the text exceeds 8000 characters
- **THEN** the API responds 422 "too long"

### Requirement: Low-evidence warning
The result SHALL carry `evidence_level` of `low` or `adequate`, plus `evidence_note`, `input_words` and a server-computed `input_too_short` flag (fewer than 120 words, independent of the LLM). When `low`, the UI SHALL show a warning telling the user to treat ratings as a rough guess and what to add.

#### Scenario: Thin report
- **WHEN** the model returns `evidence_level: low`
- **THEN** a `low-evidence-warning` alert is shown above the dimensions

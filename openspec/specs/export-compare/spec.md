# Export and Compare Specification

## Purpose
Let users keep a result themselves and compare a later run with it, without the server storing anything.

## Requirements

### Requirement: JSON export
The UI SHALL let the user download the result as a JSON envelope (`schema_version` 1, `exported_at`, `scorecard_role`, and the stable result fields: overall band, summary, trending, dimensions, recommendations). Transient fields such as `comparison` SHALL be excluded.

#### Scenario: Download
- **WHEN** the user clicks the JSON export on a result
- **THEN** a file `performance-assessment-<date>.json` is downloaded

### Requirement: PDF export
The UI SHALL offer a print-to-PDF action that prints a clean page without navigation chrome.

#### Scenario: Print
- **WHEN** the user clicks the PDF button
- **THEN** the browser print view contains the result only

### Requirement: Compare with a previous run
The user MAY upload a previously exported file before assessing. The client SHALL accept it only if it is at most 200 KB, valid JSON and shaped like a result (valid bands, summary, dimensions); otherwise it SHALL show an error without blocking a normal assessment.

#### Scenario: Valid file
- **WHEN** the user uploads a valid export and runs an assessment
- **THEN** the request carries `previous_result` and the response includes a `comparison`

#### Scenario: Invalid file
- **WHEN** the file is not an export from this app
- **THEN** an error is shown and assessing is still possible

### Requirement: Comparison content
The server SHALL compute, purely in memory, the overall change and per-dimension change (`improved`, `declined`, `same`, `new`, `removed`) plus new and dropped recommendations (case- and whitespace-insensitive match).

#### Scenario: Band moves up
- **WHEN** a dimension goes from Meets to Exceeds
- **THEN** its change is `improved`

### Requirement: Stateless
`previous_result` SHALL be validated and used in memory only, and SHALL NOT be stored or logged.

#### Scenario: After the request
- **WHEN** the response is sent
- **THEN** nothing about the previous result persists on the server

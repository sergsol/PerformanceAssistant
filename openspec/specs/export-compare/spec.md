# Export and Compare Specification

## Purpose
Print a result to PDF and compute a comparison with a previous result, without the server storing anything.

## Requirements

### Requirement: PDF export
The UI SHALL offer a print-to-PDF action that prints a clean page without navigation chrome.

#### Scenario: Print
- **WHEN** the user clicks the PDF button
- **THEN** the browser print view contains the result only

### Requirement: Compare with a previous run
There SHALL be no JSON download and no file upload in the UI. Signed-in paid users MAY compare with their latest saved result (see assessment-history); the client sends it as `previous_result`.

#### Scenario: No file controls
- **WHEN** the user views the assessment page or a result
- **THEN** there is no JSON download button and no file input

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

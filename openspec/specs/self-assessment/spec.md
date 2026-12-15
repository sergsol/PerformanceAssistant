# Self-Assessment Specification

## Purpose
Anonymous flow where a user picks a role and level, describes their review cycle, and receives a Below / Meets / Exceeds verdict against a leveling scorecard. A coaching tool, not an HR system.

## Requirements

### Requirement: Account-free flow
The system SHALL let a visitor complete role selection, self-assessment and result without registering or signing in.

#### Scenario: First page
- **WHEN** a visitor opens the site
- **THEN** the role selector is shown, not a login page
- **AND** legacy account URLs (login, register, profile, history) land on the role selector

#### Scenario: Deep link without a choice
- **WHEN** a visitor opens the assess page without having chosen a role and level
- **THEN** they are redirected to the start page

### Requirement: Role then level selection
The system SHALL require a role before a level can be chosen, and SHALL keep the selection in the browser tab's session storage so a reload preserves it.

#### Scenario: Level before role
- **WHEN** no role is selected
- **THEN** levels cannot be chosen

#### Scenario: Reload
- **WHEN** the user reloads after choosing role and level
- **THEN** the selection is restored and can be changed

### Requirement: Structured result
The system SHALL return an overall band, a summary, a band per scorecard dimension (six dimensions), evidence quotes, per-dimension gaps and concrete recommendations.

#### Scenario: Result contract
- **WHEN** an assessment succeeds
- **THEN** the response validates against the AssessResult schema (bands are Below, Meets or Exceeds)

### Requirement: No fabricated ratings
The system SHALL mark a dimension `insufficient_evidence` when the self-report says too little about it, and the UI SHALL show "Not enough evidence" with a "What to add" hint instead of a rating.

#### Scenario: Silent dimension
- **WHEN** the self-report does not cover a dimension
- **THEN** that dimension has no evidence and is flagged insufficient

### Requirement: Execution volume is not seniority
The assessor SHALL NOT raise a Senior verdict to Exceeds on volume of tactical work alone; a report covering only test writing and bug reporting SHALL land at Meets trending Below.

#### Scenario: Execution-only report
- **WHEN** a Senior QA self-report mentions only writing tests and reporting bugs
- **THEN** the overall band is not Meets or Exceeds without higher-order evidence

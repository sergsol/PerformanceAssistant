# Role Scorecards Specification

## Purpose
Role- and level-specific leveling rubrics that the assessor grades against.

## Requirements

### Requirement: Supported roles and levels
The system SHALL offer scorecards for Developer, QA, DevOps, Security, Product Owner, Product Manager, Project Manager and HR/People, each with several levels (for example Trainee to Principal for Developer and QA).

#### Scenario: Role keys
- **WHEN** a client sends `scorecard_role` such as `senior_qa` or `mid_devops`
- **THEN** the matching scorecard is loaded and its six dimensions are used

#### Scenario: Unknown key
- **WHEN** `scorecard_role` is not a known key
- **THEN** the API responds 422 "Unknown role/level"

### Requirement: Frontend and backend role lists stay in sync
The frontend role list SHALL match the backend scorecard keys (enforced by a unit test).

#### Scenario: Drift
- **WHEN** a role key exists on only one side
- **THEN** the sync test fails

### Requirement: Bands are relative to level
The assessor SHALL grade against the selected role and level only, and the same work MAY read differently at different levels.

#### Scenario: Role-specific tips
- **WHEN** a different role is selected
- **THEN** the tips and the graded dimensions are those of that role

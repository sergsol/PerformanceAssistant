# Spec Delta

## Purpose

Let paid users describe their company so assessments are judged against the expectations of their kind of organization instead of generic scorecard norms.

## ADDED Requirements

### Requirement: Company profile for paid accounts
A paid account SHALL be able to save one company profile: size band, stage, team structure, how performance is evaluated there, and a free-text description of at most 2000 characters. Free and anonymous users SHALL NOT be able to save it.

#### Scenario: Save profile
- **WHEN** a paid user saves a company profile
- **THEN** it is stored for that user and shown again on the next visit

#### Scenario: Free account
- **WHEN** a free account tries to save a profile
- **THEN** the server answers 403 and nothing is stored

### Requirement: Profile shapes the assessment
When a paid user has a company profile, an assessment request SHALL include it as context for the AI provider, and the result SHALL state which company context was applied. Without a profile the assessment SHALL behave as before.

#### Scenario: Same text, different company
- **WHEN** the same self-assessment is assessed with a startup profile and with an enterprise profile
- **THEN** the requests to the provider contain the respective profile, and the result names the context used

### Requirement: Profile is user-controlled
The user SHALL be able to edit or clear the profile at any time, and the profile SHALL NOT be written to logs or shared with anyone but the AI provider as part of an assessment request.

#### Scenario: Clear
- **WHEN** the user clears the profile
- **THEN** it is removed and later assessments carry no company context

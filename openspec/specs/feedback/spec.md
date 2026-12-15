# Feedback Specification

## Purpose
Let users send feedback to the author without exposing their assessment data.

## Requirements

### Requirement: Feedback channel
The Feedback page SHALL be reachable from the navigation and SHALL use, in order: a form posting to `VITE_FEEDBACK_URL`, a `mailto:` link for `VITE_FEEDBACK_EMAIL`, or a link to a GitHub issue.

#### Scenario: Form
- **WHEN** a user submits the form
- **THEN** only the typed message (and optional email) is posted, never the assessment text or result

### Requirement: Disclosed
The Privacy page SHALL describe the feedback channel.

#### Scenario: Privacy mention
- **WHEN** the Privacy page is read
- **THEN** it mentions feedback handling

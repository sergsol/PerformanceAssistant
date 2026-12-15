# Spec Delta

## MODIFIED Requirements

### Requirement: No stored user content
Without an account, the app SHALL NOT persist the self-assessment text or the result, SHALL set no cookies, and SHALL NOT log user content. With an account, the app SHALL store only the email, sign-in identifiers and the results the user chose to save, never the self-assessment text. `POST /api/assess` SHALL write nothing for any caller.

#### Scenario: Anonymous assess
- **WHEN** an anonymous user requests an assessment
- **THEN** nothing is written to the database or the logs and no cookie is set

#### Scenario: Signed-in assess without saving
- **WHEN** a signed-in user requests an assessment and does not save
- **THEN** no assessment record is written

### Requirement: Privacy page
The app SHALL provide a Privacy page that explains the two modes (no account, account), what is sent to the AI provider, IP handling, analytics and feedback, sub-processors with regions, browser storage, retention, and how to make access and erasure requests. It SHALL stay reachable by deep link, and the home page SHALL show a short privacy note.

#### Scenario: Deep link
- **WHEN** a visitor opens the privacy URL directly
- **THEN** the page renders and is not redirected

#### Scenario: Policy matches behavior
- **WHEN** the Privacy page is rendered
- **THEN** it names the sub-processors, the retention rule and the request contact

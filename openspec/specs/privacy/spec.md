# Privacy Specification

## Purpose
Promise that the public app stores no user content.

## Requirements

### Requirement: No stored user content
The public app SHALL NOT persist the self-assessment text or the result, SHALL set no cookies, and SHALL NOT log user content. Accounts and history are legacy and disabled by default (`ENABLE_ACCOUNTS=false`).

#### Scenario: Anonymous assess
- **WHEN** an anonymous user requests an assessment
- **THEN** nothing is written to the database

### Requirement: Privacy page
The app SHALL provide a Privacy page that explains what is sent to the AI provider (OpenAI or Gemini), IP handling (in memory up to one hour for rate limiting), the optional analytics and feedback channels, and GDPR rights, and it SHALL stay reachable by deep link. The home page SHALL show a short privacy note.

#### Scenario: Deep link
- **WHEN** a visitor opens the privacy URL directly
- **THEN** the page renders and is not redirected

### Requirement: Browser hardening
Responses SHALL include `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY` and `Referrer-Policy: no-referrer`, and API responses SHALL be `Cache-Control: no-store`. CORS SHALL allow only the configured static-site origin.

#### Scenario: Headers
- **WHEN** any API response is inspected
- **THEN** the security headers are present

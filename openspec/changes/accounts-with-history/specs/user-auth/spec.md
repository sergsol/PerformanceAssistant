# Spec Delta

## Purpose

Let a person optionally sign in without a password so that their saved results can be tied to them, while anonymous use stays fully available.

## ADDED Requirements

### Requirement: Optional sign-in
The app SHALL be fully usable without an account. Creating an account and signing in SHALL be free for everyone. Sign-in SHALL be available only when `ENABLE_ACCOUNTS` is true.

#### Scenario: Accounts disabled
- **WHEN** `ENABLE_ACCOUNTS` is false
- **THEN** no auth, history or account routes are served and the UI shows no sign-in control

### Requirement: Google sign-in
The backend SHALL accept a Google ID token and sign the user in only if its signature, audience (`GOOGLE_CLIENT_ID`) and expiry are valid and the email is verified. Only the email and Google subject id SHALL be read and kept.

#### Scenario: Valid token
- **WHEN** a valid ID token with a verified email is posted
- **THEN** the user is signed in and an account is created if none exists for that email

#### Scenario: Rejected token
- **WHEN** the token has the wrong audience, is expired, or the email is unverified
- **THEN** the request is refused with 401 and no account is created

### Requirement: Email magic link
The backend SHALL send a single-use sign-in link valid for 15 minutes. The link SHALL carry its token in the URL fragment and SHALL sign the user in only after the user presses a confirm button on the page. The request endpoint SHALL return the same 202 response for known and unknown addresses.

#### Scenario: Request for any address
- **WHEN** a link is requested for a known or an unknown address
- **THEN** the response is identical and an email is sent for a syntactically valid address

#### Scenario: Reuse or expiry
- **WHEN** a link is used a second time or after 15 minutes
- **THEN** sign-in is refused with 401

#### Scenario: Mail scanner
- **WHEN** an automated scanner fetches the link URL without pressing the confirm button
- **THEN** the token is not consumed

### Requirement: Magic link rate limits
Magic-link requests SHALL be limited to 5 per hour per address and per client IP.

#### Scenario: Limit exceeded
- **WHEN** a sixth request arrives within an hour for the same address
- **THEN** the response is 429 and no email is sent

### Requirement: Sessions
The backend SHALL issue a 15-minute access token and a 30-day refresh token that is stored only as a hash and rotated on each use. Reuse of an already rotated refresh token SHALL revoke the whole token family, except within 10 seconds of the rotation, when it is accepted once more so that two tabs refreshing at the same moment do not sign the user out. Sign-out SHALL revoke the current family.

#### Scenario: Refresh reuse
- **WHEN** a rotated refresh token is presented again
- **THEN** it is refused and every token in its family stops working

#### Scenario: Sign-out
- **WHEN** the user signs out
- **THEN** the refresh token no longer yields access tokens

### Requirement: No passwords
The system SHALL NOT store, accept or reset passwords.

#### Scenario: Legacy route
- **WHEN** a client posts email and password to a login route
- **THEN** the route does not exist (404)

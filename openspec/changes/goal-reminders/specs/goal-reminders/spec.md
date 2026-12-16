# Spec Delta

## Purpose

Nudge paid users by email to set goals for the month or quarter, check what they did, and keep logging progress, only with their consent and without sending the content of their goals to the mail provider.

## ADDED Requirements

### Requirement: Opt-in consent and cadence
Reminders SHALL be off for every account until a paid user turns them on and chooses monthly or quarterly. Free and anonymous users SHALL NOT be able to enable them, and the server SHALL answer 403 for a free account.

#### Scenario: Default off
- **WHEN** a paid user has never opened the reminders setting
- **THEN** no reminder mail is ever sent to them

#### Scenario: Free account
- **WHEN** a free account tries to enable reminders
- **THEN** the server answers 403 and nothing is stored

### Requirement: Goal periods
A goal SHALL be created for a period, month or quarter, with a due date at the period end. Goals without a period (created earlier) SHALL keep working and count as open goals for nudges.

#### Scenario: Default period
- **WHEN** a paid user adds a goal without choosing a period
- **THEN** it is assigned to the current month

### Requirement: Review cycle months
A paid user SHALL be able to enter the months (1-12) in which their company runs performance reviews. When none are entered the system SHALL assume reviews happen in the first quarter and the UI SHALL say so. A review mail SHALL be sent in the first 3 days of the month before each review month the user entered, or in the first 3 days of January when none were entered, once per such month.

#### Scenario: Own months
- **WHEN** a user set September as their review month
- **THEN** they get a review mail at the start of August and none at the start of May

#### Scenario: Unknown cycle
- **WHEN** a user entered no months
- **THEN** they get one review mail at the start of January

### Requirement: Plan, check-in and nudge mails
The system SHALL send a plan mail in the first 3 days of each period matching the user's cadence when they have no open goal due in it, a check-in mail in the last 3 days of every calendar month, also for quarterly users, when goals due in the period are open or no achievement was logged that month, and a nudge when goals are open and no achievement was logged for 30 days. At most one mail SHALL be sent per user per run and per 3 days, and a nudge only if no mail was sent in the last 14 days.

#### Scenario: Start of period
- **WHEN** the daily run happens on the first day of a month for a monthly user with no goal due that month
- **THEN** that user receives one plan mail

#### Scenario: Run twice
- **WHEN** the daily run is executed twice on the same day
- **THEN** each user receives at most one mail

#### Scenario: Not opted in
- **WHEN** a user has no consent, or has unsubscribed
- **THEN** no mail is sent to them

### Requirement: Mail content
Mail SHALL contain only counts, dates and links to the app, never the text of goals or achievements, and SHALL end with an unsubscribe link and the privacy contact.

#### Scenario: Goal text stays out
- **WHEN** a reminder is built for a user with open goals
- **THEN** the subject and body contain none of the goal texts

### Requirement: One-click unsubscribe
Every mail SHALL carry a signed unsubscribe link and `List-Unsubscribe` headers. Following the link and confirming SHALL turn reminders off immediately without requiring sign-in, and a forged or tampered token SHALL be rejected.

#### Scenario: Unsubscribe
- **WHEN** a user confirms the unsubscribe link from a mail
- **THEN** further runs send them nothing and the settings page shows reminders as off

#### Scenario: Tampered token
- **WHEN** the token is altered
- **THEN** the server answers 400 and changes nothing

### Requirement: Protected scheduler endpoint
Sending SHALL happen only through `POST /api/internal/reminders/run` with a valid bearer token. The endpoint SHALL be absent (404) when `REMINDERS_TOKEN` is empty or `ENABLE_REMINDERS` is false and SHALL answer 401 for a wrong token.

#### Scenario: Wrong token
- **WHEN** the endpoint is called with an incorrect token
- **THEN** it answers 401 and sends nothing

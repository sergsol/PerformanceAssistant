# Spec Delta

## Purpose

Let a signed-in user keep results over time and see their trend, saving only what the user explicitly chose to save and never the self-assessment text.

## ADDED Requirements

### Requirement: History is a paid-plan feature
Saving and viewing history SHALL be allowed only for accounts whose plan is `paid`, decided in one place on the server. A free account SHALL be able to sign in and use the app but SHALL get 403 on `/api/me/assessments*`, and the UI SHALL show an upgrade note instead of a save button.

#### Scenario: Free account
- **WHEN** a signed-in user on the free plan tries to save a result
- **THEN** the server answers 403 and nothing is stored

#### Scenario: Paid account
- **WHEN** a signed-in user on the paid plan saves a result
- **THEN** the record is stored

### Requirement: Explicit save
A result SHALL be saved only when a signed-in paid user presses "Save to history". `POST /api/assess` SHALL NOT write to the database for any caller.

#### Scenario: Assess while signed in
- **WHEN** a signed-in user runs an assessment and does not press save
- **THEN** no assessment row exists afterwards

#### Scenario: Save
- **WHEN** the user presses save on a result
- **THEN** one record with the result, role, overall band and date is stored for that user

### Requirement: Self-assessment text is never stored
The system SHALL NOT store the self-report text, the evidence quotes taken from it, IP address, user agent, name or photo, in the database or in logs.

#### Scenario: After save
- **WHEN** a result is saved
- **THEN** no table or log line contains the submitted self-report text

### Requirement: Save validation and limits
Saving SHALL validate the body against the result schema, reject bodies over 32 KB, and allow at most 200 records per user.

#### Scenario: Over the limit
- **WHEN** a user with 200 records saves another
- **THEN** the request is refused with 409 and nothing is stored

### Requirement: History view
A signed-in user SHALL see their records newest first, filterable by role and date range, with a per-dimension trend chart and a comparison between any two records.

#### Scenario: Trend
- **WHEN** a user with three saved records opens history
- **THEN** a chart shows each dimension's band across the three dates

### Requirement: Isolation
Every read, change or delete of a record SHALL be limited to its owner; another user's record id SHALL answer 404.

#### Scenario: Foreign record
- **WHEN** user A requests, patches or deletes user B's record id
- **THEN** the response is 404 and B's record is unchanged

### Requirement: Edit label and date
The owner SHALL be able to set a short label and a past date on a record, and to delete a record.

#### Scenario: Delete
- **WHEN** the owner deletes a record
- **THEN** it disappears from history and from later exports

### Requirement: Compare with latest saved
For a signed-in user the UI SHALL offer the latest saved record as the previous result for an assessment; the server SHALL keep no state for this.

#### Scenario: Comparison
- **WHEN** the user runs an assessment with comparison enabled
- **THEN** the request carries `previous_result` taken from the latest record and the result includes a comparison

### Requirement: Draft kept across sign-in
While sign-in is in progress the UI SHALL keep the unsaved result in browser local storage only, and SHALL remove it after saving or after one hour.

#### Scenario: Return from email link
- **WHEN** the user returns from the sign-in link within an hour
- **THEN** the UI offers to save the pending result and then clears it

### Requirement: Print only
The history view and each record SHALL offer printing (print-to-PDF page) as the only way to take results out of the UI; the UI SHALL NOT offer JSON download or file import for history.

#### Scenario: Print a record
- **WHEN** the user opens a saved record and presses print
- **THEN** the browser print view shows only that record without navigation chrome

#### Scenario: No file transfer
- **WHEN** the history page is inspected
- **THEN** it has no JSON download and no import control

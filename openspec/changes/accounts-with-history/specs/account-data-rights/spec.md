# Spec Delta

## Purpose

Give account holders self-service control of their data: take it out, delete it, and have it removed automatically when the account is abandoned.

## ADDED Requirements

### Requirement: Export all account data
A signed-in user SHALL be able to download a JSON file with their email, plan, sign-in methods and all saved records, and nothing belonging to anyone else.

#### Scenario: Export
- **WHEN** the user requests the export
- **THEN** the file contains exactly their account data and saved records

### Requirement: Delete account
A signed-in user SHALL be able to delete their account in one action, after a sign-in no older than 10 minutes. Deletion SHALL remove the user, sign-in methods, tokens and all records.

#### Scenario: Fresh session
- **WHEN** a user signed in 2 minutes ago confirms deletion
- **THEN** all their rows are removed and the session ends

#### Scenario: Stale session
- **WHEN** the last sign-in was 30 minutes ago
- **THEN** the request is refused until the user signs in again

### Requirement: Inactive account removal
An account with no sign-in for 24 months SHALL be deleted. A warning email SHALL be sent one month before.

#### Scenario: Warning and deletion
- **WHEN** an account reaches 23 months without sign-in
- **THEN** a warning is sent, and if still unused at 24 months the account and its records are deleted

### Requirement: Backups disclosed
Backups SHALL be encrypted and kept for at most 4 weeks, and the Privacy page SHALL state that deleted data can remain in backups for that time.

#### Scenario: Policy text
- **WHEN** the Privacy page is opened
- **THEN** it states the backup retention period

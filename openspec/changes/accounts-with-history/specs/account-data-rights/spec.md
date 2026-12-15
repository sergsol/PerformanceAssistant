# Spec Delta

## Purpose

Honor privacy rights over account data without self-service deletion or export controls, and state plainly how long data is kept.

## ADDED Requirements

### Requirement: Rights handled on request
A request sent to the privacy contact address for access to, or erasure of, an account's data SHALL be fulfilled within one month through a documented administrative procedure that removes the user and all dependent rows, or returns all of that user's stored data.

#### Scenario: Erasure request
- **WHEN** the owner runs the documented erasure procedure for an email
- **THEN** the user, sign-in methods, tokens and records are removed

### Requirement: No automatic account deletion
The system SHALL NOT delete accounts automatically, and the UI SHALL NOT offer account deletion or data download. The Privacy page SHALL state the retention rule and how to make a request.

#### Scenario: Policy text
- **WHEN** the Privacy page is opened
- **THEN** it says accounts are kept until the user asks for removal and gives the contact address

### Requirement: Backups disclosed
Backups SHALL be encrypted and kept for at most 4 weeks, and the Privacy page SHALL state that erased data can remain in backups for that time.

#### Scenario: Backup text
- **WHEN** the Privacy page is opened
- **THEN** it states the backup retention period

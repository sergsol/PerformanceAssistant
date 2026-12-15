# Spec Delta

## Purpose

Help paid users record what they accomplished as it happens, with guidance that draws out concrete detail, so their later self-assessment is complete and evidence-based.

## ADDED Requirements

### Requirement: Achievement entries
A paid user SHALL be able to add, edit and delete achievement entries with a date, a short text of at most 1000 characters, an optional scorecard dimension and an optional impact note. Free and anonymous users SHALL NOT be able to store entries.

#### Scenario: Add entry
- **WHEN** a paid user saves an entry
- **THEN** it appears in their achievements timeline, newest first

#### Scenario: Free account
- **WHEN** a free account tries to save an entry
- **THEN** the server answers 403 and nothing is stored

### Requirement: Guided prompt
The UI SHALL show a dismissible prompt asking what the user did recently, with example answers and guiding questions (what was the problem, what did you do, what changed, how do you know), and SHALL show a short example next to the entry field. The prompt SHALL NOT appear to users without the paid plan or without opt-in.

#### Scenario: Prompt shown
- **WHEN** an opted-in paid user opens the app and has no entry in the last 30 days
- **THEN** the prompt is shown once and can be dismissed

#### Scenario: Dismissed
- **WHEN** the user dismisses the prompt
- **THEN** it is not shown again for 30 days

### Requirement: Entries feed the self-assessment
On the assessment page a paid user SHALL be able to pick entries from a chosen period and insert them into the self-assessment field as editable text. Entries SHALL NOT be sent to the AI provider unless the user inserts them and submits.

#### Scenario: Insert
- **WHEN** the user selects three entries and presses insert
- **THEN** their text is added to the self-assessment field and nothing is sent until the user submits

### Requirement: Entries are private and consented
Storing entries SHALL require explicit opt-in on first use that says the text is stored until the user asks for removal. Entries SHALL be visible only to their owner and SHALL NOT be written to logs.

#### Scenario: First use
- **WHEN** a paid user first opens achievements
- **THEN** a consent step explains what is stored and entries are not saved until it is accepted

# Spec Delta

## Purpose

Give paid users one place that shows where they stand against the next level and what to do about it, using their own achievements as evidence.

## ADDED Requirements

### Requirement: Target level and gaps
A paid user SHALL be able to choose a target role or level from the scorecards. The growth view SHALL show, per dimension, the current band from the latest saved assessment, the expectation at the target level, and the evidence gap.

#### Scenario: Gap view
- **WHEN** a paid user with a saved assessment selects a target level
- **THEN** each dimension shows current band, target expectation and whether evidence is missing

### Requirement: Achievements as evidence
The growth view SHALL show, per dimension, the achievements the user tagged to it, flag dimensions with no recent entries or with entries lacking impact, and link to adding an entry for that dimension.

#### Scenario: Missing evidence
- **WHEN** a dimension has no entry in the last 90 days
- **THEN** the view flags it and offers to add an entry for it

### Requirement: Next steps
For each gap the growth view SHALL offer 2 to 3 concrete suggested steps for the next quarter, which the user can adopt as goals, edit or discard. Adopted goals SHALL be linked to a dimension and show progress by the achievements added to that dimension.

#### Scenario: Adopt a goal
- **WHEN** the user adopts a suggested step
- **THEN** it appears under goals for that dimension and can be marked done

### Requirement: Paid only and consent
The growth plan SHALL be available only to paid accounts and SHALL store only the target level, adopted goals and their state. Suggestions SHALL be generated from the saved result and chosen entries only after the user presses a button, never automatically.

#### Scenario: Free account
- **WHEN** a free account opens the growth page
- **THEN** it sees an upgrade note and no data is stored

# Analytics Specification

## Purpose
Optional, cookieless visit statistics (Umami Cloud) that never see user content.

## Requirements

### Requirement: Opt-in by configuration
Analytics SHALL load only when both `VITE_ANALYTICS_SRC` and `VITE_ANALYTICS_ID` are set on the static site.

#### Scenario: Default off
- **WHEN** the variables are unset
- **THEN** no third-party request is made

### Requirement: Privacy-respecting
The script SHALL honour Do Not Track, be limited to `VITE_ANALYTICS_DOMAINS` (production host only, so localhost is skipped), and SHALL NOT receive self-assessment text, results or personal data. Events are counted by name with coarse data only (for example `assessment_completed` with the role key).

#### Scenario: Completed assessment
- **WHEN** an assessment completes
- **THEN** `assessment_completed` is tracked with the role key only

### Requirement: Disclosed
The Privacy page SHALL mention visit statistics only when analytics is enabled.

#### Scenario: Enabled
- **WHEN** analytics is enabled
- **THEN** the Privacy page has a "Visit statistics" section

# Multilingual Output Specification

## Purpose
Users write self-assessments in their own language and get the result back in it.

## Requirements

### Requirement: Output follows input language
The assessor SHALL write all free-text result fields (summary, evidence, gaps, recommendations, evidence note) in the language of the self-report. The interface chrome is currently English only.

#### Scenario: Russian input
- **WHEN** the self-report is written in Russian
- **THEN** the free-text fields of the result are in Russian

### Requirement: Informal writing is not penalised
Typos, brevity and casual phrasing SHALL NOT lower a score; only the absence of the underlying activity does.

#### Scenario: Casual report
- **WHEN** the report is informal but describes the activities
- **THEN** evidence is still mapped to the dimensions

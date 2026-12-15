# LLM Provider Specification

## Purpose
Provider-agnostic generation of the assessment, selected by configuration.

## Requirements

### Requirement: Selectable provider
The backend SHALL select its LLM through `LLM_PROVIDER`: `openai` (production default for this project), `gemini` (alternative, default model `gemini-2.5-flash`), `groq`, or `stub` (deterministic fake, used in tests and local development).

#### Scenario: Stub in tests
- **WHEN** `LLM_PROVIDER=stub`
- **THEN** no network call is made and a deterministic result is returned

### Requirement: Strict output contract
Every LLM response SHALL be parsed and validated into AssessResult; invalid output is an error, not a partial result.

#### Scenario: Provider error
- **WHEN** the provider returns an HTTP error
- **THEN** the API responds 502 "The AI service is busy right now" and logs only the status code

#### Scenario: Unexpected failure
- **WHEN** any other exception occurs
- **THEN** the API responds 500 with a generic message and logs only the exception type

### Requirement: Secrets stay out of git
API keys (`OPENAI_API_KEY`, `GEMINI_API_KEY`, `SECRET_KEY`, `DATABASE_URL`) SHALL be set as environment variables on the Render backend service and SHALL NOT be committed.

#### Scenario: Example env
- **WHEN** `.env.example` is read
- **THEN** it contains only empty or placeholder values

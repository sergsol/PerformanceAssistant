# Cold Start Specification

## Purpose
Free hosting sleeps the API after about 15 minutes; users must see why the first request is slow.

## Requirements

### Requirement: Health probe
The API SHALL expose `GET /api/health` returning `{"status": "ok"}`, also used by Render as the health check.

#### Scenario: Warm server
- **WHEN** the endpoint is called
- **THEN** it returns 200 with status ok

### Requirement: Wake banner
On load the frontend SHALL ping `/api/health`; if no answer arrives within 1.5 seconds it SHALL show a wake banner (`wake-banner`) with elapsed seconds, polling every 3 seconds for up to 40 attempts, and hide it once healthy.

#### Scenario: Cold server
- **WHEN** the health check is slow
- **THEN** the banner appears and disappears after the server answers

#### Scenario: Warm server
- **WHEN** the health check answers quickly
- **THEN** the banner is never shown

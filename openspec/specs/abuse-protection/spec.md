# Abuse Protection Specification

## Purpose
Protect the paid LLM budget from abuse.

## Requirements

### Requirement: Per-IP rate limit
`POST /api/assess` SHALL allow at most `ASSESS_RATE_LIMIT_PER_HOUR` requests per client IP (default 20; 0 disables). The client IP is the Nth entry from the right of `X-Forwarded-For` (`TRUSTED_PROXY_HOPS`, default 1), because leftmost entries are spoofable.

#### Scenario: Limit exceeded
- **WHEN** an IP exceeds the hourly limit
- **THEN** the API responds 429

#### Scenario: Spoofed header
- **WHEN** a client prepends fake IPs to `X-Forwarded-For`
- **THEN** the limit still applies to the real peer

### Requirement: Global daily cap
The API SHALL stop serving assessments for the UTC day after `ASSESS_DAILY_CAP` (default 300; 0 disables) and respond 503 with a come-back-tomorrow message.

#### Scenario: Cap reached
- **WHEN** the daily cap is used up
- **THEN** further assessments get 503

### Requirement: Protected metrics
`GET /api/metrics` SHALL return PII-free aggregate counters only with a valid `METRICS_TOKEN` bearer token, and respond 404 otherwise or when the token is unset.

#### Scenario: No token
- **WHEN** the endpoint is called without the token
- **THEN** it responds 404

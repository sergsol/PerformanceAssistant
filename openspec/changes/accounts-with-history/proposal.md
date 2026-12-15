# Proposal

## Why

The free tier is stateless, so people cannot see how their self-assessments change from month to month or year to year without keeping JSON files themselves. We want an optional signed-in tier with saved history, while keeping the promise that the free tier stores nothing. A legacy accounts stack exists (email + password, `self_report` stored in plain text, disabled by `ENABLE_ACCOUNTS=false`); it contradicts that promise and must be replaced, not revived.

## What Changes

- Add optional sign-in with Google and with an email magic link. No passwords anywhere. Sessions are issued by the FastAPI backend (short access token, rotating refresh token).
- Add explicit "Save to history" for a result, a history page with timeline, per-dimension trend and comparison with an earlier entry, with print as the only way out (no JSON download or import).
- Accounts are free for everyone; history is available only on the paid plan (gated by one server-side entitlement check; payment itself comes later, until then the plan is set by the owner). No self-service deletion or export and no automatic deletion; access and erasure are handled on request via privacy@.
- Store accounts and history in Neon Postgres (Frankfurt); send magic-link mail through an EU-only provider (Scaleway). Introduce Alembic migrations.
- **BREAKING (internal, never enabled in production):** remove the legacy password auth, `Profile`, and `Assessment.self_report` storage; the `/api/auth/*`, `/api/history`, `/api/profile` routes are replaced by the new API.
- `POST /api/assess` stays stateless and writes nothing, for anonymous and signed-in callers alike.
- Update the Privacy page and privacy spec to describe two modes: no account (nothing stored) and account (email and saved results only).
- Paid plan also gets a company profile (size, stage, team structure, how performance is judged there, free text) that is sent to the AI as context so assessments fit the kind of company. It is stored content, editable and clearable by the user.
- Paid plan also gets a growth area: a growth plan (target level, per-dimension gaps, next steps) fed by an achievements log that pushes users to record business impact (time saved, defects reduced, cycle time) and not just activity. The log: dated entries, a periodic guided prompt with examples and questions, and one-click insertion of chosen entries into the self-assessment. Stored text with explicit opt-in.
- The anonymous tier remains free. A `plan` field and a single entitlements function gate history now, so Stripe can be added later without a model change.

## Capabilities

### New Capabilities
- `user-auth`: Google and magic-link sign-in, sessions, sign-out, rate limits, enumeration-safe responses.
- `assessment-history`: saving, listing, editing, deleting and comparing saved results for paid accounts; size and count limits; what is and is not stored.
- `account-data-rights`: how access and erasure requests are handled, retention statement, backups.

- `growth-plan`: paid-only target level, per-dimension gaps with achievements as evidence, adoptable next steps.
- `achievements-log`: paid-only log of accomplishments, guided prompt, insertion into the self-assessment.
- `company-context`: paid-only company profile and its use in assessments.

### Modified Capabilities
- `privacy`: replace the "legacy accounts disabled" wording with the two-mode promise; storage inventory now includes browser storage for the pre-login draft and the session cookie; the anonymous no-write guarantee is kept and made testable.

## Impact

- Backend: `app/auth/*`, `app/routes/api_auth.py`, `api_history.py`, `api_profile.py`, `app/db/*`, `app/settings.py` (new vars: `GOOGLE_CLIENT_ID`, `MAIL_API_KEY`, `MAIL_FROM`, `FRONTEND_URL`), CORS and cookie handling, new Alembic setup, scheduled cleanup job.
- Frontend: sign-in dialog, history page, save button, Privacy page text; `VITE_GOOGLE_CLIENT_ID`.
- Infra (needs the owner's accounts; no secrets in git): Neon project, Google OAuth client, Scaleway mail domain, SPF/DKIM on performcompass.com, Postgres service container in CI, encrypted weekly backup.
- Tests: Pytest (unit, API on real Postgres, IDOR, anonymous no-write regression) and Playwright (sign-in with mail stub, save, history, upgrade note).

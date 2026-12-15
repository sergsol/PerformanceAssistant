# Design

## Context

Current state (observed): `app/` holds a disabled legacy stack (`app/auth/*`, `routes/api_auth.py`, `api_history.py`, `api_profile.py`; models `User(password_hash)`, `Profile`, `Assessment(self_report)`, `RefreshToken`). `app/db/session.py` uses SQLModel `create_all`, SQLite by default. CORS has `allow_credentials=False`. API runs at `api.performcompass.com` (Render Frankfurt), static site at `performcompass.com`, so both share the registrable domain. Export/compare (PR #43) is merged: `previous_result` on `/api/assess`, JSON envelope `schema_version` 1. See proposal.md for motivation.

## Goals / Non-Goals

**Goals:**
- Add accounts and history without weakening the anonymous no-storage promise, and prove that with a regression test.
- Keep every auth branch testable in Pytest/Playwright without calling Google or a mail provider.
- Everything ships behind `ENABLE_ACCOUNTS`; with the flag off, production behaves as today.

**Non-Goals:**
- Payments (Stripe), paid-only limits, reminders, passkeys, storing self-report text, sharing history with others, HR integrations.

## Decisions

1. **Own thin auth layer on FastAPI** (`google-auth`, `PyJWT`) over Clerk / Neon Better Auth. Alternatives: Neon Better Auth (kept as fallback if passkeys or MFA are needed; `identities` table keeps the switch cheap), Clerk (vendor lock-in, US profile store). Reason: full control, all branches mockable, users live in the same Postgres as history so export and delete are one query.
2. **Session storage:** access JWT held in page memory; refresh token in an `HttpOnly; Secure; SameSite=Lax` cookie scoped to `api.performcompass.com`, valid because both hosts are same-site. CORS gets an exact origin list with `allow_credentials=True`; state-changing cookie requests (`/refresh`, `/logout`) check the `Origin` header. Alternative: refresh token in localStorage (XSS-exposed), rejected.
3. **Magic link token in the URL fragment** with a confirm button posting to `/api/auth/magic/verify`; token stored as hash, 15 min, single use. Fragment keeps it out of logs and Referer; the button defeats mail scanners.
4. **Replace, don't revive, the legacy stack.** Reuse only refresh-token hashing and dependency helpers. Drop `password_hash`, `Profile`, `Assessment.self_report` via an Alembic migration after confirming production tables are empty.
5. **Schema:** `users(id uuid, email (lower-cased in code, unique; portable instead of citext), plan default 'free', terms_version, created_at, last_login_at)`, `identities(provider, subject)`, `magic_links(token_hash)`, `refresh_tokens(family_id, ...)`, `assessments(user_id, taken_at date, scorecard_role, overall_band, result jsonb, schema_version, source, label)`. `ON DELETE CASCADE` from users. Entitlements go through one function `entitlements(user)`; `can_save_history` is true only for `plan=paid`. Until payments exist the owner sets the plan with an admin command.
6. **Save is a separate call** (`POST /api/me/assessments`), validated with the same models as `previous_result`. Per owner decision, there is no JSON download or import for history; print-to-PDF only. `/api/assess` has no auth dependency that writes.
7. **Postgres everywhere that touches the DB in tests** (service container in CI), because `jsonb`/`citext`/cascades differ in SQLite. Pure unit tests stay DB-free. Alembic replaces `create_all`; migrations run as a deploy step, not at app start.
8. **Mail behind an interface** with Scaleway (EU) implementation and an in-memory stub; a test-only endpoint to read the stub outbox exists only when `APP_ENV=test` and a test asserts it is absent otherwise.
9. **Neon Free, Frankfurt**; `/api/health` runs `SELECT 1` only when accounts are enabled, to warm the DB with the existing wake screen. Weekly `pg_dump` via GitHub Actions encrypted with an age public key (private key held only by the owner), kept 4 weeks.
10. **No automatic deletion.** Erasure and access are manual admin commands (`python -m app.admin erase|dump <email>`) documented in `docs/compliance/`.

11. **Company profile** is one row per user (`company_profiles`, text capped at 2000 chars, JSON for structured fields), loaded server-side from the session and merged into the existing `company` / `tech_context` request context for `/api/assess`. `/api/assess` itself still writes nothing. Prompt changes need eval cases (startup vs enterprise) before launch. Unlike results, this is stored free text, so the Privacy page must say so and the profile is part of manual access/erasure.

12. **Achievements** live in `achievements(user_id, occurred_on, text, dimension, impact)`; insertion happens client-side by copying text into the form, so `/api/assess` stays stateless and the server never learns which entries were used. The prompt cadence (30 days, dismissal) is kept in the user row or local storage, not in logs. Example answers are static content reviewed with the scorecard authors. This is the most privacy-sensitive stored text, so it ships after the launch of history, with the consent step and Privacy page text first.

13. **Growth area = growth plan + achievements, one UI.** Tables `growth_goals(user_id, dimension, target_level, text, status)` plus `achievements`; the gap view is computed from the latest saved assessment and entries, not stored. Suggestions are generated on button press by a separate endpoint that sends only the chosen result and entries to the AI provider; it writes nothing. Both pieces ship together in phase 6.

## Risks / Trade-offs

- [Cold start of Neon adds to Render wake] → health check warms the DB; Starter plan on Render keeps API always on.
- [Google consent screen in "testing" caps at 100 users] → publish the consent screen before launch (owner task).
- [Cookie/CORS misconfiguration] → Playwright test across the two real hostnames in staging; unit tests on Origin check.
- [Anonymous promise regression] → table row-count and `caplog` tests on `/api/assess`, run in CI on every PR.
- [Legacy tables hold real data] → check production DB before the destructive migration; abort if non-empty.
- [Backup copies outlive deletion] → disclosed in Privacy page (4 weeks).
- [Auth code is ours to maintain] → small surface, no passwords, fallback to Neon Better Auth.

## Migration Plan

Phased PRs, each under `ENABLE_ACCOUNTS=false`: (1) DB + Alembic + legacy removal, (2) sign-in, (3) history, (4) privacy text + admin procedures, (5) launch ops (backup, cleanup job, flag on). Rollback: set `ENABLE_ACCOUNTS=false`; data remains in Neon. Downgrade migrations are tested but the legacy-table drop is one-way (tables are empty by precondition).

## Open Questions

Answered by the owner on cards before the affected phase: data controller (person vs company) before phase 4 text; inactive retention (24 months proposed); login free at launch (assumed yes). None changes the data model.

- GDPR Art. 15/17/20: no self-service buttons by owner decision; requests served manually within one month. Confirm with the legal review before phase 4.

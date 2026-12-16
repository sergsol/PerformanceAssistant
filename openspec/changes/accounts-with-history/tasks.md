# Tasks

## 1. Database foundation (PR 1)

- [x] 1.1 Add Alembic, switch off `create_all`, add migration run to the deploy step; verify `alembic upgrade head` and `downgrade base` pass on a clean Postgres (the Render deploy step that runs it is added in phase 6, since the flag is off)
- [x] 1.2 Replace models with `users`, `identities`, `magic_links`, `refresh_tokens`, `assessments` (no passwords, no `self_report`); verify model/schema drift test is green
- [x] 1.3 Migration dropping legacy `profile`/`assessment` tables, guarded to abort if non-empty; verify with a seeded-table test
- [x] 1.4 Add Postgres service container to the CI workflow and a Pytest fixture using it; verify unit-and-api job passes in CI
- [x] 1.5 Add regression test: anonymous `/api/assess` leaves every table unchanged and logs no self-report text (`caplog`); verify it passes

## 2. Sign-in (PR 2)

- [x] 2.1 Mail interface with in-memory stub and Scaleway implementation; test-only outbox endpoint under `APP_ENV=test`; verify a test that the endpoint is absent otherwise
- [x] 2.2 Magic link request/verify with hashed single-use 15-minute tokens, enumeration-safe 202 and 5/hour limits; verify Pytest cases for reuse, expiry, limits and identical responses
- [x] 2.3 Google ID-token endpoint with dependency-overridable verifier; verify Pytest for wrong `aud`, expiry, unverified email
- [x] 2.4 Sessions: access JWT, rotating refresh cookie, family revocation, logout, CORS origin list and Origin check; verify Pytest for refresh reuse and CSRF-style requests
- [x] 2.5 Remove legacy auth/history/profile routes and password code; verify `/api/auth/login` is 404 and ruff passes
- [x] 2.6 Frontend sign-in dialog and confirm page (Google button, email form); verify Playwright magic-link flow using the mail stub and Google via `page.route`
- [x] 2.7 Update `.env.example`, README and docs with new variables (names only, no values); verify docs list every new setting

## 3. History (PR 3)

- [x] 3.0 `entitlements(user)` with `can_save_history` (paid only) and an admin command to set the plan; verify unit tests for free (403) and paid
- [x] 3.1 `/api/me`, `/api/me/assessments` CRUD with schema validation, 32 KB and 200-record limits; verify Pytest for limits and validation
- [x] 3.2 Parameterized IDOR test over every `/api/me/*` route; verify other users' ids return 404
- [x] 3.3 Frontend: Save button, local-storage draft across sign-in (1 hour), history page with trend chart, compare and print view; no JSON download or import, `previous_result` from latest record; verify Playwright end-to-end sign-in, save, chart, compare
- [x] 3.4 Playwright: free account sees the upgrade note and no save button; anonymous path (also assert history has no download/import control) leaves local storage, cookies and `/api/me` calls untouched; verify network assertions pass

## 4. Data rights and privacy (PR 4)

- [x] 4.1 Admin commands `erase <email>` and `dump <email>`; verify Pytest cascade removal across all tables and dump containing only that user's data
- [x] 4.2 Rewrite Privacy page and home note for two modes (including the `pa_signed_in` browser marker and the refresh cookie), sub-processors, storage, retention and backups; verify a Playwright test for the required key phrases
- [x] 4.3 Add `docs/compliance/` (including the request procedure) (processing record, sub-processor register, breach plan, retention); verify files exist and are linked from README

## 5. Company context (PR 5)

- [x] 5.1 `company_profiles` table and `/api/me/company` GET/PUT/DELETE, paid only; verify Pytest for 403 on free, size limit, IDOR
- [x] 5.2 Merge the profile into assessment context in the assessor; verify a unit test that the provider request contains it and the result names the context
- [ ] 5.3 (needs a live LLM key; deferred) Add eval cases (startup vs enterprise, same text) and run them with a live key; verify the output differs sensibly and record results in evals/
- [x] 5.4 Frontend profile form on the account page; verify Playwright save, edit, clear
- [x] 5.5 Privacy page and compliance docs mention the stored profile; verify the key-phrase test

## 6. Growth area: achievements and growth plan (PR 6)

- [x] 6.1 `achievements` table and `/api/me/achievements` CRUD, paid only, 1000-char limit; verify Pytest for 403 on free, IDOR 404 and limits
- [x] 6.2 Consent step and opt-in flag; verify entries cannot be saved before consent
- [x] 6.3 Frontend timeline, entry form with example text, guided prompt popup (30-day cadence, dismissible); verify Playwright for show, dismiss and no repeat
- [x] 6.4 Insert selected entries into the self-assessment field client-side; verify Playwright that nothing is sent until submit and `/api/assess` stays stateless
- [x] 6.5 Impact hint on entries (activity vs outcome, example rewrites); verify Playwright that saving without impact works and shows the hint
- [ ] 6.6 `growth_goals` table, `/api/me/growth` (target level, goals), gap view computed from latest assessment and entries; verify Pytest for 403 on free, IDOR and gap computation
- [ ] 6.7 Suggested-steps endpoint (button-triggered, stateless, sends only chosen result and entries); verify a no-write regression test and an eval case
- [ ] 6.8 Frontend growth page combining gaps, evidence, goals and progress; verify Playwright end to end
- [ ] 6.9 (achievements text done in 6a; growth plan text comes with 6b) Privacy page and compliance docs cover stored entries; verify the key-phrase test

## 7. Launch operations (PR 7)

- [ ] 7.1 Weekly encrypted `pg_dump` GitHub Action (public key only in repo); verify a dry run produces ciphertext
- [ ] 7.2 Health check `SELECT 1` when accounts enabled; verify API test and wake-screen behavior
- [ ] 7.3 Staging smoke test (Neon branch, mail stub): sign-in, save, delete; verify it runs green post-deploy
- [ ] 7.4 Enable `ENABLE_ACCOUNTS` in production after owner sign-off; verify production smoke test and flag rollback

## Workflow follow-up

- Archive the change after the final PR merges.

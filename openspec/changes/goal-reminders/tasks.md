# Tasks

## 1. Data and logic (PR 1)

- [x] 1.1 Alembic 0005: `growth_goals.period`, `due_on`; tables `reminder_prefs`, `reminder_log` (unique user/kind/period); verify upgrade and downgrade on Postgres and the model drift test
- [x] 1.2 Pure due-logic module `app/services/reminders.py` (review, plan, check-in, nudge, caps); verify Pytest table-driven cases incl. month and quarter boundaries, leap year, year rollover
- [x] 1.3 Settings `ENABLE_REMINDERS`, `REMINDERS_TOKEN`; startup check; update `.env.example`, README, render.yaml (names only)

## 2. Sending and API (PR 2)

- [x] 2.1 `Message.headers` and `List-Unsubscribe` support in stub and Scaleway mailers; verify the stub keeps headers and the Scaleway payload is built correctly with `respx`/monkeypatch
- [x] 2.2 Signed unsubscribe token helper; verify valid, tampered and wrong-purpose cases
- [x] 2.3 `GET/PUT /api/me/reminders` (paid only, consent and cadence); verify 403 for free, IDOR test extended
- [x] 2.4 Unsubscribe endpoint (`POST`, no auth, token only); verify idempotent and tamper-safe
- [x] 2.5 `POST /api/internal/reminders/run`: bearer auth, batching, idempotent log, rollback on mail failure; verify Pytest for 404/401, double run, failed send retried, no goal text in outbox
- [x] 2.6 `app/admin.py dump/erase` cover the new tables; verify test

## 3. Frontend (PR 3)

- [x] 3.1 Reminders card on the Growth page (consent checkbox, cadence, review months with the "we assume the first quarter" note, state); verify Playwright opt-in and opt-out
- [x] 3.2 Period picker when adding a goal; verify Playwright
- [x] 3.3 Unsubscribe confirmation page; verify Playwright using a link from the mail stub outbox
- [x] 3.4 Privacy page text; verify the existing privacy UI test is extended

## 4. Scheduling and launch (PR 4)

- [ ] 4.1 `.github/workflows/reminders.yml`: daily cron plus manual dispatch, curl with retries, no secret in logs; verify with a dry-run input
- [ ] 4.2 Launch notes in `docs/LAUNCH-ACCOUNTS.md`: set `REMINDERS_TOKEN` in Render and as a repo secret (owner does it), then `ENABLE_REMINDERS=true`
- [ ] 4.3 Send one real test mail to the owner before enabling for users

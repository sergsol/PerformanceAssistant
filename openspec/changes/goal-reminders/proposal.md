# Proposal

## Why

The growth area (target level, goals, achievements log) only helps if people come back to it. Today the app is passive: nothing reminds a paid user to set goals for the month or quarter, to check what they actually did, or to record achievements. Without a nudge most people will set goals once and never return. We want the product to push users toward progress by email, without weakening the privacy promise.

## What Changes

- Add optional email reminders for paid accounts, **opt-in** (explicit consent, off by default), with a user-chosen cadence: monthly, quarterly, or off.
- Goals get a period (month or quarter, with a due date) so reminders know what "this period's goals" means.
- The user can enter the months when their company runs performance reviews; if they do not know, the app assumes the first quarter of the year. A **review** mail goes out at the start of the month before a review month (or in early January for the default) (collect achievements, run the self-assessment).
- Four kinds of mail: **review** (review season is next month), **plan** (start of period: set your goals), **check-in** (end of period: mark what you did and log achievements), **nudge** (open goals, or no achievement logged for 30 days; at most one per 14 days).
- Every mail has a one-click unsubscribe link (also the `List-Unsubscribe` and `List-Unsubscribe-Post` headers) and a footer with the privacy contact.
- Mail bodies carry only counts and links ("3 goals still open"), never the text of goals or achievements, so stored content never goes to the mail provider.
- A protected endpoint `POST /api/internal/reminders/run`, called once a day by a scheduled GitHub Actions workflow (no paid infrastructure), sends what is due. Sending is idempotent per user, kind and period.
- Everything ships behind `ENABLE_REMINDERS` (default false), on top of `ENABLE_ACCOUNTS`.
- Privacy page and account data export/erasure cover the new tables.

## Capabilities

### New Capabilities
- `goal-reminders`: consent, cadence, goal periods, the three mail kinds, unsubscribe, frequency caps, scheduler endpoint.

### Modified Capabilities
- `privacy`: storage inventory and mail-provider disclosure now include reminder preferences and a send log.

## Impact

- Backend: new `app/services/reminders.py`, `app/routes/api_reminders.py` (user prefs + unsubscribe + internal run), `Mailer` gains optional headers, `GrowthGoal` gains `period` and `due_on`, two new tables (`reminder_prefs`, `reminder_log`), Alembic migration 0005, new settings `ENABLE_REMINDERS`, `REMINDERS_TOKEN`.
- Frontend: reminders card on the Growth page (consent, cadence), period picker when adding a goal, unsubscribe confirmation page.
- Infra: `.github/workflows/reminders.yml` (daily cron) plus repo secret `REMINDERS_TOKEN` and the same value in Render. The owner enters both; nothing is paid.
- Tests: Pytest (due-date logic, idempotency, caps, consent, token auth, unsubscribe, no goal text in mail) and Playwright (opt-in, unsubscribe).

# Design

## Context

Paid accounts have `growth_goals` (dimension, text, status), `achievements`, `user_prefs` and a working Scaleway mailer (`app/auth/mail.py`, plain text only). Backend runs on Render free web service (sleeps when idle), DB is Neon Frankfurt. GitHub Actions already runs the weekly backup and a smoke test.

## Goals / Non-Goals

**Goals:** nudge paid users on a cadence they chose; stay privacy-first; zero extra cost; fully testable without a real mail provider.

**Non-Goals:** push/SMS, per-user time zones, mail templates in several languages (English first, see open questions), AI-written mail, reminders for free users, marketing mail.

## Decisions

1. **Scheduler: GitHub Actions cron (daily, 07:00 UTC) calling a protected endpoint.** Alternatives: Render Cron Job (paid, about $1/month minimum), an in-process scheduler (the free web service sleeps, so it would miss runs). The endpoint is idempotent, so a retry or a duplicate run is harmless. The workflow retries with backoff to cover the cold start.
2. **Auth of the endpoint:** `Authorization: Bearer $REMINDERS_TOKEN`, compared in constant time; empty token disables the endpoint (404), same pattern as `METRICS_TOKEN`. Not reachable from the browser (no CORS credentials).
3. **Consent:** `reminder_prefs(user_id pk, consent_at, cadence 'monthly'|'quarterly', review_months json null, unsubscribed_at)`. No row or `unsubscribed_at` set means never mail. Consent is a checkbox plus cadence on the Growth page; the address is already verified by sign-in so no extra confirmation mail. Revoking is one click in the app or in any mail.
4. **Goal periods:** add `period` ('month'|'quarter') and `due_on` (date) to `growth_goals`, nullable for existing rows (treated as "no period", excluded from plan and check-in logic but counted as open for nudges). Adding a goal defaults to the current period.
5. **Due logic (pure function, UTC dates):**
   - review: in the first 3 days of the month before a review month (the user's `review_months`, or, when unknown, a single heads-up in early January because reviews are assumed in Q1), so a review heads-up always comes ahead of the cycle.
   - plan: in the first 3 days of a new period (so one missed run is caught) matching the cadence (1st of month, or 1st of Jan/Apr/Jul/Oct), if the user has no open goal due in that period.
   - check-in: in the last 3 days of every month (also for quarterly users, so progress is logged as it happens and not rebuilt at the quarter end), if any goal due in the period is open, or no achievement was logged in the period.
   - nudge: if there are open goals and the last achievement is older than 30 days, and no mail of any kind was sent in the last 14 days.
   Hard cap: at most one mail per user per run and per 3 days overall.
6. **Idempotency:** `reminder_log(id, user_id, kind, period_key, sent_at)` with unique `(user_id, kind, period_key)`; insert before sending and roll back the row if the mailer raises, so a failed send is retried next run. The log holds no mail content.
7. **Privacy of content:** bodies contain counts and deep links only. Goal and achievement text never leaves our database for the mail provider.
8. **Unsubscribe:** stateless signed token (HMAC-SHA256 of `user_id|purpose` with `SECRET_KEY`, no expiry, revocable by consent state). `GET /api/reminders/unsubscribe?t=` shows nothing destructive; the frontend page posts `POST /api/reminders/unsubscribe` (also valid as RFC 8058 one-click). Mailer `Message` gets optional `headers` so `List-Unsubscribe` and `List-Unsubscribe-Post` are set (Scaleway TEM supports custom headers; verify in task 2.1).
9. **Batching:** the run processes at most 500 users per call, ordered by user id with a cursor in the response, and sends sequentially with a 10 s per-mail timeout. Fine for the expected scale; revisit if paid users exceed a few thousand.
10. **Flag:** `ENABLE_REMINDERS` (default false) registers the routes and the UI; with it off nothing sends.

## Risks / Trade-offs

- Mail deliverability on a new domain: start with plain text, low volume, SPF/DKIM already in place; watch bounces in Scaleway.
- Cold start can exceed the workflow's first try: retries with backoff (3 tries, 60 s apart).
- Users in far time zones get mail at 07:00 UTC: acceptable first version.

## Review-cycle default

The default (reviews in the first quarter, after the year ends) is the owner's judgement, not measured data; it is shown in the UI as "we assume" and replaced as soon as the user picks months. Priority when several are due: review, plan, check-in, nudge.

## Open Questions

- Mail language: English only at first, or follow the language the user last used in the app (store a `locale`)?
- Should the plan mail also be offered to free accounts as a teaser for the paid plan? (Default: no.)

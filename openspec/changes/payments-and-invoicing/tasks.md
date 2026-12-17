# Tasks

> Owner decision 2026-12-17: Paddle (merchant of record) goes first; sections 1-3 below describe the Stripe + inFakt path and become the later phase if profit justifies it. Section 0 is the first path to build. Details: `docs/PADDLE-LAUNCH-PLAN.md`.

## 0. Paddle-first path

- [ ] 0.1 Ask Paddle (pre-sales, no sign-up) whether a 6.99 EUR monthly plan fits pay-as-you-go pricing; owner records the answer and the final price list in this change
- [x] 0.2 Pages `/pricing`, `/terms`, `/refund`, footer links and support email, with the Paddle merchant-of-record sentence and the seller's legal name; verify a Playwright test that each page opens from the footer and shows the required text
- [x] 0.3 Consent text with Terms and Refund links beside the buy button; verify a Playwright test
- [x] 0.4 Update Privacy page and `docs/compliance/*` for Paddle as processor and merchant of record; verify the key-phrase test
- [x] 0.5 Settings (`ENABLE_BILLING`, `PADDLE_API_KEY`, `PADDLE_WEBHOOK_SECRET`, `PADDLE_ENV`, price id variables, names only) and `billing_accounts`/`billing_events` migration; verify unit tests and model drift test
- [x] 0.6 `PaddleProvider` behind the `BillingProvider` interface with an in-memory fake; verify tests with no network
- [x] 0.7 `POST /api/billing/webhook` verifying `Paddle-Signature`, idempotent by event id, handling transaction, subscription and refund events; verify Pytest with signed payloads: valid, forged, tampered, stale timestamp, duplicate, out-of-order, unknown user
- [x] 0.8 Paid status derived from webhook data with the 7-day grace and the manual override kept; verify Pytest for active, past_due, canceled, expired, grace, override and the one-time 3-month pass
- [ ] 0.9 Paddle.js overlay checkout on `/pricing` with `customData.user_id`, price ids from config, anonymous users sent to sign in; verify Playwright with the Paddle script stubbed and a test that anonymous pages make no Paddle request
- [x] 0.10 `POST /api/billing/portal` using the portal-sessions API; verify 404 for a never-paid user and an IDOR test with two users
- [ ] 0.11 `/billing/return` polling `/api/me`; verify Playwright
- [x] 0.12 `docs/LAUNCH-BILLING.md`: owner steps (live account, domain review, identity, payout details, products, notification destination, Render variables) and the sandbox run (cards, BLIK, countries, renewal, cancel, refund); record results after the run
- [x] 0.13 Regression: anonymous `/api/assess` leaves every table unchanged and makes no outbound payment request with billing enabled

## 1. Billing foundation (PR 1)

- [ ] 1.1 Add settings (`ENABLE_BILLING`, Stripe and inFakt variable names, no values) and `.env.example` entries; verify docs list every new setting
- [ ] 1.2 Alembic migration and models for `billing_accounts`, `billing_events`, `billing_documents`; verify upgrade/downgrade on Postgres and the model drift test
- [ ] 1.3 `BillingProvider` interface with in-memory fake and Stripe implementation; verify unit tests run with no network
- [ ] 1.4 Derive paid status in `entitlements` from `paid_until`/`grace_until` while keeping the manual `plan=paid` override; verify Pytest for active, expired, grace, manual override and that all existing gates still pass
- [ ] 1.5 `POST /api/billing/webhook` with signature check, event-id idempotency and handlers for payment, failure, cancel, refund; verify Pytest with signed payloads: valid, forged, duplicate, out-of-order, unknown user
- [ ] 1.6 Regression: anonymous `/api/assess` leaves every table unchanged and makes no outbound payment request; verify it passes with billing enabled

## 2. Checkout and portal (PR 2)

- [ ] 2.1 `POST /api/billing/checkout {plan}` building the session from configured price ids, user id and locale currency; verify Pytest that body price/amount is ignored, anonymous is 401, billing off is 404
- [ ] 2.2 Consent options (terms link, withdrawal acknowledgement), billing address and optional tax ID collection in the session; verify a unit test on the session parameters
- [ ] 2.3 `POST /api/billing/portal` for the user's own customer; verify 404 for a user who never paid and an IDOR test with two users
- [ ] 2.4 Frontend `/pricing`, checkout redirect, `/billing/return` polling and account billing section; verify Playwright with `page.route` stubbing the checkout call, the return page waiting for `/api/me` to flip to paid, and an anonymous page-load test asserting no request to a Stripe domain
- [ ] 2.5 Manual run in Stripe test mode following `docs/PAYMENTS-COSTS-AND-TESTING.md` section 4 (methods per country, 3DS, declines, BLIK failures and recurring, test clocks): card, Apple/Google Pay where possible, BLIK test code, Przelewy24, failed payment, cancel via portal; record results in `docs/LAUNCH-BILLING.md`

## 3. Invoicing (PR 3)

- [ ] 3.1 `InvoiceProvider` interface, in-memory fake and inFakt client (async create, email, KSeF send and status) with timeouts and no personal data in logs; verify tests using `httpx.MockTransport`, including 402, 422 and 429 handling
- [ ] 3.2 Document state machine from webhook events with idempotent creation and post-commit processing; verify Pytest for repeated events and for inFakt down then recovered
- [ ] 3.3 Buyer rules: consumer (PDF only), Polish NIP (KSeF), EU VAT ID (reverse charge, KSeF per accountant answer); verify a table-driven test per case
- [ ] 3.4 Refund handler flagging `needs_correction` and owner notification; verify Pytest
- [ ] 3.5 Admin commands `billing retry`, `billing show <email>` and `billing report --quarter`; verify Pytest on output and that logs contain no names, emails or tax IDs (`caplog`)
- [ ] 3.5a `VAT_MODE` setting (`exempt` default, `payer`), yearly totals with a manual extra figure, 80% and 100% alerts for the 240,000 zł limit and the 10,000 EUR EU-consumer threshold, and `billing limits` command; verify Pytest for thresholds, notification once, refusal at 100% and that `exempt` invoices carry no VAT
- [ ] 3.6 Sandbox run against the inFakt sandbox with a test key set by the owner; verify one consumer and one NIP invoice reach the expected statuses and record the result in `docs/LAUNCH-BILLING.md`

## 4. Legal, privacy and docs (PR 4)

- [ ] 4.1 Terms of service and Refund policy pages (drafts for legal review); verify a Playwright test that the links open and are the ones passed to Checkout
- [ ] 4.2 Update the Privacy page, `docs/compliance/subprocessors.md`, `processing-record.md` and `retention.md` for Stripe, inFakt, KSeF and invoice retention; verify the Playwright key-phrase test and that docs link from the README
- [ ] 4.3 Write `docs/LAUNCH-BILLING.md`: owner steps for Stripe account and products, BLIK/P24 enablement, Stripe Tax, webhook URL, Render variables, inFakt key and KSeF, accountant checklist; verify every setting name matches `app/settings.py`

## 5. Launch (owner steps, PR 5 for flags only)

- [ ] 5.0 Owner records the year-to-date sales figure (IT B2B plus anything else) and the OSS decision for EU consumers
- [ ] 5.1 Owner answers the accountant questions in Open Questions and records the answers in this change
- [ ] 5.2 Test-mode rehearsal end to end (payment, webhook, inFakt sandbox invoice, KSeF test, refund flag)
- [ ] 5.3 Switch to live keys, set `ENABLE_BILLING=true`, make one real small payment and refund it; verify access unlock, invoice and KSeF status
- [ ] 5.4 Add an hourly retry job on Render and an alert for documents stuck over one hour

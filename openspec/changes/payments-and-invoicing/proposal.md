# Proposal

## Why

The paid tier (history, company profile, growth area) is built, but the plan is still set by hand with `python -m app.admin set-plan`. To launch we need real payments that work for the audience: Polish users expect BLIK, others pay by card or wallet. The seller is a Polish sole proprietorship, so every sale also needs correct VAT treatment and, for business buyers, a structured invoice in KSeF (mandatory for all invoicing taxpayers from 1 January 2027). The owner already issues invoices in inFakt and wants the whole path from payment to invoice automated.

## What Changes

- Add a paid subscription sold through Stripe Checkout: monthly 6.99 EUR, yearly 49 EUR, and a one-time 3-month pass at 14.99 EUR (suggested prices, see Open Questions). Methods: cards, Apple Pay, Google Pay everywhere; BLIK (recurring) and Przelewy24 (one-time) for Polish users priced in PLN.
- Add a server-side billing state per user (customer, status, paid-until) driven only by verified Stripe webhooks. The existing `entitlements` function reads it, so history, company profile and growth area unlock and lock without model changes. The manual `set-plan` override stays for the owner.
- Add an upgrade page, a post-payment confirmation that waits for the webhook, and a link to the Stripe customer portal for changing the card and cancelling.
- Collect the legally required consent before payment: terms, refund policy and, for consumers, the acknowledgement that starting digital content immediately ends the 14-day withdrawal right.
- Add invoicing automation: every paid payment creates a record and an invoice in inFakt through its API, emailed to the buyer; buyers who give a business tax ID get a structured invoice sent to KSeF; refunds are flagged for a corrective invoice.
- The seller is currently exempt from VAT (art. 113, limit 240,000 zł net per year from 2026). Launch in "exempt" mode: no VAT is charged and invoices say so. Add tracking of the limit and of the 10,000 EUR EU-consumer threshold, with alerts, because crossing either one changes prices and obligations from that very transaction. Stripe Tax is switched on only once the owner registers for VAT or OSS. NIP / VAT ID stays an optional checkout field.
- Update the Privacy page, sub-processor register and compliance docs (Stripe, inFakt, KSeF). Card data never touches our servers.
- The anonymous app and the free account are unchanged: no payment cookies, no new writes on `/api/assess`.

## Capabilities

### New Capabilities
- `subscription-billing`: plans and prices, checkout and payment methods, consent, webhook-driven entitlement lifecycle, customer portal, failure handling.
- `invoicing`: invoice creation after payment in inFakt, buyer type rules (consumer, Polish business, EU business), KSeF sending, VAT/OSS record, refunds, retries and owner alerts.

### Modified Capabilities
- `privacy`: payment and invoice data inventory (what we store, what stays with Stripe, inFakt and KSeF), added sub-processors.

## Impact

- Backend: `app/billing/*` (Stripe client wrapper, webhook route, entitlement derivation), `app/invoicing/*` (inFakt client, document pipeline), `app/auth/entitlements.py`, `app/db/models.py` and an Alembic migration (`billing_accounts`, `billing_events`, `billing_documents`), `app/admin.py` (`billing retry`, `billing show`), `app/settings.py` (new vars: `ENABLE_BILLING`, `STRIPE_SECRET_KEY`, `STRIPE_WEBHOOK_SECRET`, `STRIPE_PRICE_*`, `INFAKT_API_KEY`, `INFAKT_BASE_URL`; values only in the Render dashboard).
- Frontend: Upgrade/pricing page, checkout return page, account billing section, Privacy and Terms pages.
- Infra and owner tasks (no secrets in git): Stripe account and products in test then live mode, BLIK and Przelewy24 enabled, Stripe Tax and OSS registration, webhook endpoint on `api.performcompass.com`, inFakt API key with invoice scopes and KSeF connected, accountant sign-off.
- Tests: Pytest with signed fake webhooks and an inFakt stub transport; Playwright with Checkout calls intercepted; manual end-to-end in Stripe test mode with published test cards and BLIK test code.

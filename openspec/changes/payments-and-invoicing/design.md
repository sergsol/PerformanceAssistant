# Design

## Context

Current state (observed): accounts, history, company profile and growth area exist behind `ENABLE_ACCOUNTS`. `User.plan` is `free` or `paid`; `app/auth/entitlements.py` is the single decision point, and the owner sets the plan with `python -m app.admin set-plan`. No payment code exists. Migrations use Alembic on Neon Postgres (Frankfurt); the API runs on Render Frankfurt; mail goes through Scaleway. The seller is a Polish sole proprietorship; invoices are made in inFakt, which exposes a REST API (`X-inFakt-ApiKey`, scopes `api:invoices:read/write`, async invoice creation with a `send_to_ksef` flag, email delivery, KSeF status endpoint, sandbox). Research behind the decisions is in the project notes (payments and invoicing threads).

## Goals / Non-Goals

**Goals:**
- Payment methods that fit Poland (BLIK) and the rest of the world (cards, wallets) with one provider.
- Entitlements that follow real payments, through one verified path, with idempotency and a failure grace period.
- Automatic, correct invoices, with KSeF for business buyers and the data the owner needs for OSS.
- Everything behind `ENABLE_BILLING`; with it off, production behaves as today.

**Non-Goals:**
- Automatic corrective invoices, coupons, teams or seats, invoicing in PLN for foreign buyers, a Ukrainian local method (LiqPay), a merchant-of-record provider, filing OSS or JPK returns from the app.

## Decisions

1. **Stripe Checkout (hosted) + Billing + customer portal.** Alternatives: Paddle (merchant of record, handles all VAT, but 5% + 0.50 USD, BLIK one-time only, no per-payment control of invoices), Polish gateways Przelewy24/Tpay/PayU (cheaper BLIK but separate contracts, weaker cards and subscriptions, no portal). Reason: BLIK recurring works in Stripe Billing (PLN only, up to 2,000 PLN per charge, needs the capability enabled and bank support), hosted Checkout keeps card data off our servers and shows the right methods per country, the portal removes cancellation and card-update code. Cost accepted: about 5-6% on a 6.99 EUR payment (1.5% + 1 PLN card, 1.6% + 1 PLN BLIK, 0.7% Billing, +2% if currency conversion happens). Mitigation: keep an EUR balance. **The provider choice is the owner's open decision; the rest of the design assumes Stripe.**
2. **Prices as Stripe objects**, referenced by id in settings, in two currencies (EUR default, PLN for Poland). Currency is chosen from the Checkout locale or the user's country, not trusted from the client. The 3-month pass is a one-time payment (`mode=payment`, price `STRIPE_PRICE_PASS_3M`), so it needs no cancellation and works with Przelewy24 and BLIK one-time; the subscriptions use `mode=subscription` and BLIK recurring.
3. **Billing state**: table `billing_accounts(user_id pk, stripe_customer_id unique, status, plan_kind, paid_until, cancel_at_period_end, grace_until)`. `entitlements.is_paid(user)` = `user.plan == 'paid'` (manual override stays) OR `billing_account.paid_until > now` OR `grace_until > now`. One function change keeps all existing gates (`require_history`, company, achievements, growth) working.
4. **Webhook route** `POST /api/billing/webhook`: read the raw body, verify the signature with the Stripe library, then insert `billing_events(event_id pk, type, received_at)`; a duplicate primary key means "already processed". Handle `checkout.session.completed`, `invoice.paid`, `invoice.payment_failed`, `customer.subscription.updated|deleted`, `charge.refunded`, `charge.dispute.closed`. User is found by `client_reference_id`/metadata set by the server at session creation, never by email. State change and document row are written in one transaction; the inFakt call happens after commit (BackgroundTasks) so a slow inFakt never fails the webhook.
5a. **VAT status: exempt at launch.** The owner confirmed the firm does not pay VAT on its IT B2B work, so it uses the subjective exemption (art. 113): limit 240,000 zł net, current or previous year (raised from 200,000 zł on 1 January 2026). Consequences carried into the design: (a) `VAT_MODE=exempt` is the launch default; prices shown are final and no VAT line is added; Stripe Tax is not used until a VAT or OSS registration exists. (b) Domestic sales count toward the limit, so app sales add to the IT income; the limit is lost from the transaction that exceeds it, and that whole transaction is taxed at 23%. Tracking and alerts are a requirement, not a nicety (`billing limits`). (c) EU consumer digital services are taxed in the buyer's country only above 10,000 EUR (42,000 zł) a year across the EU; below it they count as Polish supplies, above it OSS applies even to an exempt seller, with foreign VAT rates and without counting toward the 240,000 zł limit (tax authority interpretation, to confirm). Crossing that threshold means registering for OSS and switching `VAT_MODE`/Stripe Tax for EU buyers. (d) Becoming a VAT payer also means gross prices either stay and revenue drops by the VAT share (about 19%), or prices rise; the owner decides when the 80% alert fires. (e) KSeF applies to exempt taxpayers too, from 1 April 2026, with the 10,000 zł a month relief ending 31 December 2026.
5. **Invoicing pipeline**: `billing_documents(id, stripe_invoice_id or payment_intent_id unique, user_id, status pending|created|emailed|ksef_sent|ksef_ok|ksef_error|needs_correction, infakt_uuid, ksef_number, buyer_country, buyer_tax_id, currency, net, vat_rate, vat, gross, last_error, created_at)`. A small state machine moves pending to created by calling inFakt async create, then (if business) `send_to_ksef`, then polls `/ksef2/documents/{uuid}/status`. `python -m app.admin billing retry` re-runs anything not terminal; a Render cron job can call it hourly later. Buyer data comes from Checkout: `billing_address_collection=required`, `tax_id_collection` enabled (optional NIP/VAT ID), name and email. In `payer` mode the rate and reverse charge come from Stripe Tax on the Stripe invoice; in `exempt` mode the pipeline sends the exempt rate to inFakt. It never computes VAT itself. Rule for consumers: invoice every payment (PDF by email), not sent to KSeF, because consumer invoices are outside mandatory KSeF and OSS sales need no invoice; this is cheap to produce and removes a support case. Revisit if inFakt plan limits bite.
6. **Why not a bridge like Stripto**: it would receive buyer data and our inFakt key, has per-month invoice caps (25/100/1000) and no automatic corrections; our own code is about one module and keeps the "nothing leaves our stack except named sub-processors" promise. Fallback if time is short: Stripto Mini/Starter as a temporary bridge; the webhook state machine does not change.
7. **Stripe and inFakt behind thin interfaces** (`BillingProvider`, `InvoiceProvider`) with in-memory fakes, same pattern as the mail stub, so every branch runs in Pytest without network. Webhook tests sign payloads with a test secret using the Stripe library's signing helper; inFakt tests use an `httpx.MockTransport`.
8. **Consent**: Checkout `consent_collection.terms_of_service=required` plus `custom_text` for the withdrawal-right acknowledgement, with Terms and Refund pages hosted on performcompass.com. The accepted flag is stored on the event. Wording is a legal-review item.
9. **Frontend**: `/pricing` (the existing upgrade note links here), plan cards, one button calling `POST /api/billing/checkout {plan}`, redirect; `/billing/return` polls `/api/me` every 2 s up to 30 s; account page shows plan, paid-until, "Manage subscription" (portal). No Stripe JS on any page; redirect only, so the anonymous no-request-to-Stripe guarantee is trivial to test.
10. **Free/anonymous tiers untouched**; `/api/assess` stays stateless. Locked users keep data (read-only), consistent with the manual-erasure decision.
11. **Config names only** in git: `ENABLE_BILLING`, `STRIPE_SECRET_KEY`, `STRIPE_WEBHOOK_SECRET`, `STRIPE_PRICE_MONTHLY_EUR|PLN`, `STRIPE_PRICE_YEARLY_EUR|PLN`, `STRIPE_PRICE_PASS_3M_EUR|PLN`, `INFAKT_API_KEY`, `INFAKT_BASE_URL` (sandbox vs production). Values set by the owner in the Render dashboard; test-mode and live-mode kept strictly separate.

## Risks / Trade-offs

- [BLIK recurring not enabled or unsupported bank] → card fallback shown in Checkout; payment-method capability requested from Stripe early; documented in the launch runbook.
- [Stripe fees on a 6.99 EUR price are high in percentage terms] → yearly and 3-month plans amortise the fixed 1 PLN; price review after real data.
- [VAT mistakes] → in `payer` mode rates come from Stripe Tax, not our code; in `exempt` mode no VAT is added; accountant reviews the first documents and the quarterly report.
- [Crossing the 240,000 zł exemption limit unnoticed] → the owner's IT income also counts, so the app cannot see the whole total; `billing limits` takes a manual figure, alerts at 80%, and billing refuses new purchases at 100% until the owner confirms the mode.
- [OSS/threshold and VAT-exempt status unknown] → blocked on accountant answers (below); the code carries both Stripe-calculated tax and an invoice-level override only if needed.
- [Webhook lost or inFakt down] → idempotent events, `pending` documents, retry command, Stripe's own retries, owner alert on stuck documents older than 1 hour.
- [KSeF rule change or deferred penalties] → penalties may be deferred to 2028 but the duty from 2027 stays; the route sends business invoices regardless.
- [Consumer-law gaps (withdrawal, cancellation button)] → legal review before enabling live mode.
- [Stripe account country/entity] → account must be opened for the Polish sole proprietorship; verified before any live test.

## Migration Plan

Phased PRs, all under `ENABLE_BILLING=false`: (1) billing state, entitlement derivation, webhook with fakes; (2) Checkout, portal, pricing UI, consent; (3) inFakt pipeline, KSeF, report and retry commands; (4) Terms, refund policy, Privacy and sub-processor docs, launch runbook; (5) owner launch steps in test mode, then live mode with one real small payment refunded. Rollback: set `ENABLE_BILLING=false`; paid users keep access until `paid_until`; data remains. The Alembic migration adds tables only and has a tested downgrade.

## Owner decision (2026-12-17)

Launch with Paddle as merchant of record until the app shows profit; revisit Stripe + inFakt with the accountant after a few months. Nothing is registered or paid before the owner says so. Provider choice is Paddle first; decisions below that name Stripe or inFakt apply to the later phase. The provider sits behind the billing layer, so Stripe stays a later swap. Accountant to confirm: one monthly invoice to Paddle, ryczalt on payouts, VAT effect for an art. 113 seller. Comparison: shared doc "Perform Compass: porownanie sposobow oplaty".

## Open Questions

For the accountant (blocking live mode):
- Confirmed by the owner: exempt from VAT (art. 113). Still to confirm: which exact limit year-to-date figure applies (IT income so far this year), whether services to EU businesses count toward the 240,000 zł limit, and how OSS above 10,000 EUR is handled for an exempt seller.
- OSS: register now or only above the 10,000 EUR threshold; who files VIU-DO quarterly; are EUR invoices converted at the NBP rate by inFakt?
- Does the business need a cash register for online card/BLIK sales of this kind, or is an exemption available?
- For a business buyer in another EU country, must the invoice still go through KSeF, and in what form?
- Have the KSeF penalty deferral to 2028 been signed into law, and is KSeF already connected in inFakt?
- Consumer invoices for every payment: acceptable, or only on request?

For the owner:
- Confirm Stripe as provider (versus Paddle for zero VAT admin).
- Confirm prices and the PLN equivalents (for example 29 PLN per month, 199 PLN per year, 59 PLN for 3 months).
- Does the inFakt plan include API access and what are its limits?
- Legal text for Terms, Refund policy and the withdrawal acknowledgement; whether the new EU withdrawal/cancel-button rules apply to this product.

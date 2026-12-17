# Payments: integration needs, fees and test plan

Research notes for the `payments-and-invoicing` change (PR 77). Rates were read from the providers' pages in December 2026; confirm them before signing anything. Calculations assume 1 EUR = 4.25 PLN and 1 USD = 0.93 EUR (rough), and the draft prices 6.99 EUR / 49 EUR / 14.99 EUR (PLN: 29 / 199 / 59 zł). The seller is a VAT-exempt Polish sole proprietorship, so the gross price equals the net price.

## 1. What each option needs

| Option | Methods that matter | Integration for us | Setup for the owner |
|---|---|---|---|
| **Stripe** (Checkout + Billing) | Cards, Apple/Google Pay, BLIK (one-time and recurring), Przelewy24 (one-time) | One SDK, hosted Checkout, webhook, customer portal; BLIK recurring is a separate capability, PLN only, up to 2,000 zł per charge | Account for the JDG, website check, bank account; enable BLIK, P24 and BLIK recurring; EUR bank account for free EUR settlement |
| **Paddle** (merchant of record) | Cards, PayPal, Apple/Google Pay; BLIK for one-time items only | Paddle.js or hosted checkout, webhooks, no portal code needed for tax | Account plus website and product approval (software only); payouts monthly, EUR by SEPA free |
| **Przelewy24 direct** | BLIK, bank transfer, cards, wallets in PLN | Own REST integration, no portal, own subscription scheduling; recurring is "set individually" | Contract, 59 zł activation (refunded after 10 transactions), payouts 4 free a month |
| **Tpay** | BLIK, transfers, cards, BLIK recurring | REST API; recurring cards through tokenisation | Starter 99 zł activation, or Business 99 zł a month |
| **PayU** | BLIK, transfers, cards; BLIK recurring after an annex to the contract | REST API; merchant owns retries and fraud liability for recurring BLIK | Contract; 29 zł promo activation (199 zł normal) |
| Mollie, Revolut Business | No BLIK recurring (Mollie), no BLIK at all (Revolut) | not considered further | |

Recommendation stays: Stripe for everything. A Polish gateway only for BLIK would save a few euros a month (section 3) and cost a second integration, a second reconciliation and a second set of invoices.

## 2. Fees per payment

All fees are charged to the seller. The buyer pays exactly the shown price, except for their own bank's foreign-currency charges on cards in another currency, and (with Paddle only) VAT, see below.

| Method (price point) | Stripe | Paddle | P24 direct | Tpay Starter | PayU (after promo) |
|---|---|---|---|---|---|
| Rate | EEA card 1.5% + 1 zł, BLIK 1.6% + 1 zł, P24 1.9% + 1 zł, UK card 2.5% + 1 zł, other cards 3.25% + 1 zł, Billing +0.7% on subscriptions, premium EEA cards 1.9%, disputes 90 zł | 5% + 0.50 USD per checkout, all methods | 1.29% + 0.30 zł (BLIK, cards, transfers) | BLIK 1.59% + 0.41 zł, cards 1.59% + 0.39 zł, payout 2 zł | BLIK 1.49% + 0.32 zł, cards 1.49% + 0.30 zł |
| Monthly 6.99 EUR, Polish BLIK | 0.39 EUR (5.6%) | n/a (no BLIK in subscriptions) | 0.16 | 0.20 | 0.18 |
| Monthly 6.99 EUR, EEA card | 0.39 EUR (5.6%) | 0.81 EUR (11.7%) | n/a | n/a | n/a |
| Monthly 6.99 EUR, UK / other card | 0.46 / 0.51 EUR (6.6% / 7.3%) | 0.81 EUR | n/a | n/a | n/a |
| Yearly 49 EUR, EEA card | 1.31 EUR (2.7%) | 2.92 EUR (5.9%) | n/a | n/a | n/a |
| 3-month 14.99 EUR, EEA card | 0.46 EUR (3.1%) | 1.21 EUR (8.1%) | n/a | n/a | n/a |

Notes:
- The fixed 1 zł fee is what makes the 6.99 EUR plan expensive; yearly and 3-month plans amortise it.
- Currency conversion adds 2% on Stripe only if a payment is settled in a different currency. EUR payments settled into a EUR bank account are free of that (multi-currency settlement is free for EUR in Poland). Keep a EUR account; otherwise add 2% on every non-PLN payment.
- Paddle also charges more on tiny tickets and, as merchant of record, charges VAT to EU consumers. Because the seller is VAT-exempt, Stripe lets the buyer pay VAT-free prices; with Paddle either the buyer's price rises by the VAT rate or the seller nets about 17-20% less before Paddle's fee. This difference is larger than the fee gap.
- Stripe Tax (0.5%) and invoice fees (0.4% Invoicing) are not used in `exempt` mode. Stripe Billing's 0.7% already covers subscription invoices.
- Passing card fees on to consumers as a surcharge should be assumed not allowed in the EU; confirm with the accountant.

## 3. What it adds up to per month

Assumptions: payments per month N; plan mix 60% monthly, 20% yearly, 20% 3-month pass; buyer mix 35% Polish BLIK, 15% Polish card, 30% EEA card, 10% UK, 10% other; all EUR/PLN as above.

| Payments a month | Revenue | Stripe fees | Net with Stripe | Paddle fees | Net with Paddle (before VAT effect) |
|---|---|---|---|---|---|
| 10 | 170 EUR | 6.3 EUR (3.7%) | 163.6 EUR | 13.1 EUR (7.7%) | 156.8 EUR |
| 50 | 850 EUR | 31.6 EUR (3.7%) | 818.0 EUR | 65.7 EUR (7.7%) | 783.9 EUR |
| 100 | 1,699 EUR | 63.3 EUR (3.7%) | 1,635.9 EUR | 131.5 EUR (7.7%) | 1,567.7 EUR |

Hybrid check (Polish BLIK and card payments through P24 instead of Stripe): saves about 1.5, 7.6 and 15.2 EUR a month at 10, 50 and 100 payments. Tpay Business saves a bit more per payment but its 99 zł (about 23 EUR) monthly fee exceeds the saving until well past 100 payments a month. The saving does not justify a second integration at this scale; revisit above about 200 payments a month.

## 4. Test plan

### 4.1 Layers

| Layer | What | Where it runs |
|---|---|---|
| L1 unit/API (Pytest) | Signed fake webhooks, fake Stripe and inFakt providers, state machines, entitlement, VAT mode, limit alerts | CI on every PR |
| L2 sandbox integration (Pytest + Stripe test API) | Real Stripe sandbox objects, test clocks, Stripe CLI forwarding to a local app; inFakt sandbox | Manual or nightly, keys only in environment variables, never in CI by default |
| L3 UI (Playwright) | Pricing page, redirect to Checkout, return page polling, portal button, consent text; Stripe calls intercepted with `page.route` | CI |
| L4 live smoke | One real small payment per method class in live mode, then refund | Manual, owner present |

Keep Stripe's hosted Checkout out of CI: its pages change and may block automation. A single optional Playwright smoke against the sandbox Checkout (card 4242...) is acceptable but may be flaky.

### 4.2 Methods and countries (sandbox)

Stripe decides which methods appear from currency and billing country, so test both the parameters we send and what Checkout shows.

| Case | How to test | Expected |
|---|---|---|
| Poland, PLN, monthly | Create session with the PLN price; open Checkout with a Polish locale; pay with BLIK code 123456 | BLIK, card, Apple/Google Pay shown; mandate created; subscription active |
| Poland, one-time pass | PLN pass price | Przelewy24 and BLIK shown; P24 test page authorise/fail |
| Poland card | `4000006160000005` (PL Visa) | EEA-rate card payment succeeds |
| EEA cards | DE `4000002760000016`, FR `4000002500000003`, NL `4000005280000002`, others from Stripe's country list | Succeeds in EUR; no BLIK shown |
| UK debit | `4000058260000005` | Succeeds; fee class UK |
| US / other international | `4242424242424242` | Succeeds; fee class international |
| Ukraine | No Ukrainian test card exists; use an international card, then confirm with one real small payment from a Ukrainian-issued card in L4 | Succeeds or is declined by the issuer; record the result |
| 3D Secure | `4000002760003184` (always), `4000002500003155` (unless set up) | Authentication dialog; success pays, failure leaves invoice open |
| Declines | `4000000000000002` generic, `4000000000009995` insufficient funds, `4000000000000069` expired | Clear message on Checkout; no entitlement |
| Renewal failure | Attach `4000000000000341` (attach succeeds, charge fails), advance a test clock | `invoice.payment_failed`, 7-day grace, then lock |
| BLIK failures | Any 6-digit code with email patterns `invalid_code@`, `expired_code@`, `insufficient_funds@`, `limit_exceeded@`, `customer_declined@`, `bank_declined@`, `customer_timeout@` | Immediate, delayed (8 s) and timeout (60 s) failures; no entitlement, user-friendly retry |
| BLIK recurring | Subscription with BLIK in sandbox, then advance test clock | Renewal charged off-session without a new code; decline codes handled |
| Wallets | Apple/Google Pay in test mode on a real device with a real card (not charged) | Wallet shown on supported browsers |
| Currency | Same plan in PLN and EUR; EUR account settlement | Correct price; no 2% conversion fee on EUR |
| Language and locale | Polish and English Checkout locale | Consent text and links shown |

### 4.3 End-to-end flow, each step asserted

1. Signed-in free user opens pricing, presses buy: server creates the session (price from config, user id attached); Playwright asserts the request body has only the plan name.
2. Checkout: consent (terms, withdrawal acknowledgement) required; buyer enters NIP optionally.
3. Webhook `checkout.session.completed` / `invoice.paid` arrives with a valid signature: plan becomes paid, `paid_until` set; replaying the event changes nothing; a forged signature gets 400.
4. Return page polls `/api/me` and shows access.
5. A billing document is created, the inFakt invoice is created (stub in L1, inFakt sandbox in L2) and emailed; a NIP buyer's invoice is sent to KSeF and the status reaches `success`; a consumer's is not sent.
6. Renewal (test clock): `invoice.paid` extends `paid_until`, second invoice created.
7. Failure: `invoice.payment_failed`, grace, lock, then recovery by updating the card in the portal.
8. Cancel in the portal: access until period end, no new charge.
9. Refund (`stripe refunds create`): `paid_until` reduced, document flagged `needs_correction`, owner notified.
10. Limits: feed totals past 80% and 100% of 240,000 zł and of 10,000 EUR; alerts and block assert as specified.
11. Regression: anonymous page load makes no request to Stripe and `/api/assess` writes nothing.

### 4.4 Tools

- Stripe sandbox plus Stripe CLI (`stripe listen --forward-to .../api/billing/webhook`, `stripe trigger invoice.payment_failed`), test clocks for renewals.
- Pytest builds signed payloads with the Stripe library's signature helper using a test secret; no network.
- inFakt sandbox (`api.sandbox-infakt.pl`) with a separate key; note its rate limits.
- Paddle (if ever chosen) has a separate sandbox with its own test cards and BLIK codes (`200201`, `500500`, `777xxx`); P24, Tpay and PayU each have a sandbox and BLIK codes beginning `777`.

## 5. Open items for the owner

- Confirm Stripe and the PLN prices; open the Stripe account and a EUR bank account.
- Ask Stripe support to enable BLIK recurring and confirm it for a sole proprietorship.
- Decide whether to run a live Ukrainian-card check before launch.

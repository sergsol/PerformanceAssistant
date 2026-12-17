# Paddle-first launch plan

Owner decision (2026-12-17): start with Paddle as merchant of record (MoR) until the app shows profit, then reconsider Stripe + inFakt with the accountant. See `docs/PAYMENTS-COSTS-AND-TESTING.md` for fees and the shared comparison doc for the full trade-off. Nothing here has been registered, paid for or submitted.

## 1. What Paddle checks before you can sell

Sources: Paddle Help Center (domain review, business and identity verification, payouts), Paddle developer docs (setup and go-live checklists). Checked 2026-12-17.

| Step | What Paddle asks | Our situation |
| --- | --- | --- |
| Domain review (live only) | Live HTTPS site; description of the product; pricing page (a screenshot is accepted before launch); key features; Terms, Refund Policy and Privacy Policy reachable from navigation; legal name of the sole proprietor in the Terms. Review is automatic for most, 5-7 business days if manual. Each checkout domain must be approved. | Site is live on https://performcompass.com. We have the Privacy page only. Missing: pricing page, Terms, Refund policy, footer navigation links, support email shown. |
| Business verification | Not required for sole traders. | Seller is a sole proprietorship, so skipped. |
| Identity verification | Owner uploads government ID and proof of address through Sumsub; may include a short liveness video. Usually instant, 1-3 business days if manual. | Owner step (Serge). |
| Payout details | Bank wire or Payoneer; monthly payout on the 1st if balance is over the threshold (min 100 EUR); no fee for most countries, 15 USD SWIFT fee possible when currencies differ. | Owner chooses a EUR-capable account so SEPA payout needs no conversion. |
| Policies Paddle imposes | Terms contain the sentence that Paddle is the Merchant of Record and handles customer service and returns; buyer accepts Terms and Refund policy before purchase; clear product and subscription description; support email (the handbook also mentions phone); statement descriptor equal to the site or product name; never send a raw checkout link; fulfilment right after payment; 30-day refund recommended. | All to be written into Terms, Refund policy and the pricing page. |
| Restrictions | Software and digital services only; unsupported-products list; seller country list excludes 28 countries (Poland is not one). | Fine. |
| Sandbox | Separate sandbox account, no domain approval needed, test cards only. | Use for all development. |

Risk to check before building pricing: Paddle's public pay-as-you-go rate (5% + 0.50 USD) is stated for ordinary products; third-party summaries say Paddle asks sellers of products under 10 USD to contact sales for custom pricing. Our monthly plan is 6.99 EUR. Ask Paddle (a pre-sales question, no sign-up) or consider a higher monthly price. Do this before committing to the price list.

## 2. What the site has and what it needs

| Item | Status | Task |
| --- | --- | --- |
| Public HTTPS domain | Present | none |
| Privacy page `/privacy` | Present, needs Paddle added as a processor | update text, `docs/compliance/*` |
| Pricing page `/pricing` | Missing | build; shows plans, features, what the free tier keeps |
| Terms of service `/terms` | Missing | draft for legal review; includes the Paddle MoR sentence and the seller's legal name and NIP |
| Refund policy `/refund` | Missing | draft: 30 days recommended by Paddle; subscription cancel rules |
| Footer links to the three pages and support email | Missing | add to the layout |
| Consent before paying | Missing | checkbox or text next to the buy button linking Terms and Refund |

## 3. Pricing setup in Paddle (draft, to enter later by the owner)

All prices are tax-inclusive so the buyer sees the same number everywhere; Paddle removes VAT from the amount and the seller receives the net. Final prices wait for the under-10-USD answer.

| Product | Price | Type | Notes |
| --- | --- | --- | --- |
| Perform Compass Plus monthly | 6.99 EUR | subscription, monthly | PLN override 29 zl |
| Perform Compass Plus yearly | 49 EUR | subscription, yearly | PLN override 199 zl |
| Perform Compass 3-month pass | 14.99 EUR | one-time | PLN override 59 zl; one-time lets Polish buyers use BLIK, which Paddle supports only for one-time payments |

Settings to review in the dashboard: default currency EUR, local currency conversion on, checkout payment methods (card, Apple/Google Pay, PayPal, BLIK), statement descriptor, checkout success URL `/billing/return`, approved domain, notification destination `https://api.performcompass.com/api/billing/webhook`, tax category "standard digital goods / SaaS".

## 4. App integration (behind `ENABLE_BILLING`)

- Checkout: Paddle.js overlay opened from `/pricing` with `Paddle.Checkout.open({ items: [{priceId, quantity: 1}], customer: {email}, customData: {user_id}, settings: {displayMode: "overlay", successUrl} })`. Price ids come from configuration, never from the browser body. Anonymous users are sent to sign in first, so `customData.user_id` is always present.
- Webhook: `POST /api/billing/webhook`, verify the `Paddle-Signature` header (`ts` and `h1`; HMAC-SHA256 over `ts:rawBody` with the destination secret, reject old timestamps), store the event id for idempotency, then update `billing_accounts`. Events used: `transaction.completed` (pass purchase and first payment), `subscription.created`, `subscription.updated` (renewals, past_due, pause, cancel), `subscription.canceled`, and adjustment events for refunds. The Paddle Python SDK (`paddle-python-sdk`, imports as `paddle_billing`) ships a `Verifier`; if we avoid the dependency the manual check is 15 lines.
- Entitlement: paid status derived only from webhook data (`paid_until` plus the existing 7-day grace); the manual `plan=paid` override stays. The return page polls `/api/me`.
- Customer portal: `POST /api/billing/portal` calls `POST /customers/{id}/portal-sessions` and returns the temporary link; never cached, never in an iframe.
- Invoices: Paddle issues the buyer's receipt or invoice as MoR, so the inFakt per-sale flow is not built in this phase. Paddle emails the seller an invoice with each payout; accountant confirms how it is booked.
- Secrets: API key and webhook secret are set by the owner in Render; names only in the repo.

## 5. Tests (Python, Pytest, Playwright)

| Layer | What | Where |
| --- | --- | --- |
| Unit | Signature check: valid, forged, tampered body, old timestamp; event mapping to paid_until; idempotent duplicates; out-of-order events; unknown user | `tests/unit`, fake `BillingProvider`, no network |
| API | Webhook with signed payload flips `/api/me`; refund removes access; portal returns 404 for never-paid user and blocks other users (IDOR); billing off gives 404; anonymous `/api/assess` writes nothing | `tests/api` |
| UI (Playwright) | `/pricing`, `/terms`, `/refund` open from the footer; Terms link next to the buy button; buy button calls the stubbed checkout (`page.route` for the Paddle.js script); no Paddle request on anonymous pages | `tests/ui` |
| Sandbox, manual with owner's sandbox account | Test cards in the sandbox docs (4242 4242 4242 4242 no 3DS; 4000 0038 0000 0446 with 3DS; 4000 0000 0000 0002 declined; 4000 0027 6000 3184 first payment ok, renewal declined); BLIK one-time with sandbox codes; a buyer from PL, DE, FR, UK, US via checkout country field; renewal and cancel via portal; refund; webhook delivery to a tunnel or the staging backend | recorded in `docs/LAUNCH-BILLING.md` |

Sandbox BLIK codes and the list of countries to try come from the earlier test plan; verify them in the sandbox docs before the run.

## 6. Order of work

1. Owner questions (no cost): Paddle under-10-USD pricing; accountant answers (one monthly invoice, ryczalt on payouts, art. 113 effect).
2. Build pricing, Terms, Refund pages and footer, update Privacy (can ship with accounts, no payments yet).
3. Owner signs up for Paddle live account, submits the domain, finishes identity verification and payout details (owner steps, nothing paid).
4. Owner creates a sandbox account and API key; we implement the billing layer against sandbox behind `ENABLE_BILLING`.
5. Sandbox rehearsal, then live products and prices, live webhook destination, one real small purchase by the owner, refund it, switch the flag on.

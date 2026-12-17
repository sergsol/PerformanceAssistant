# Launch runbook: Paddle billing

Owner steps (you do these in your own browser; nothing here is done yet). Secrets go only into the Render dashboard, never into git or chat. Background: `docs/PADDLE-LAUNCH-PLAN.md`.

## 1. Before signing up

- Ask Paddle whether a 6.99 EUR monthly plan fits standard pricing (products under 10 USD may need custom pricing). Record the answer and the final prices in `openspec/changes/payments-and-invoicing/`.
- Ask the accountant: one monthly invoice to Paddle, ryczalt on payouts, effect of art. 113 exemption. Record the answers.

## 2. Sandbox (development, no approval needed)

1. Create a Paddle sandbox account (separate from live).
2. Developer tools: create an API key (permission `customer_portal_session.write`, plus read/write for products and prices), a client-side token, and a notification destination pointing to `https://api.performcompass.com/api/billing/webhook` with the events `transaction.completed`, `subscription.created`, `subscription.updated`, `subscription.canceled`, `adjustment.created`, `adjustment.updated`. Copy its secret key.
3. Create the products and prices (monthly, yearly, 3-month one-time pass) and note the three `pri_...` ids.
4. In Render, on the backend service set `PADDLE_ENV=sandbox`, `PADDLE_API_KEY`, `PADDLE_WEBHOOK_SECRET`, `PADDLE_CLIENT_TOKEN`, `PADDLE_PRICE_MONTHLY`, `PADDLE_PRICE_YEARLY`, `PADDLE_PRICE_PASS`, then `ENABLE_BILLING=true`. The migration (0006) runs in pre-deploy. The app refuses to start with billing on and a missing value.

## 3. Sandbox test run (record results here)

| Case | How | Expected | Result |
| --- | --- | --- | --- |
| Card, no 3DS | 4242 4242 4242 4242 | plan becomes paid | |
| Card with 3DS | 4000 0038 0000 0446 | plan becomes paid after 3DS | |
| Declined | 4000 0000 0000 0002 | no access | |
| Renewal declined | 4000 0027 6000 3184 | first payment ok; at renewal status past_due, access for 7 days, then free | |
| BLIK one-time (3-month pass, PL) | sandbox BLIK code from Paddle docs | pass grants about 3 months | |
| Other countries | checkout country DE, FR, UK, US | price and tax shown, payment ok | |
| Cancel | customer portal | access until period end, then free | |
| Refund | refund in dashboard | access ends | |
| Duplicate delivery | resend an event in Paddle | status "duplicate", no double extension | |

## 4. Live

1. Create the live account, submit the domain `performcompass.com` for review (pricing, terms, refund and privacy pages are live), finish identity verification, set payout details (EUR account, SEPA).
2. Recreate the three products and prices live; create the live notification destination (it has its own secret) and a live client-side token and API key.
3. In Render switch `PADDLE_ENV=production` and replace all values with the live ones.
4. Make one real small purchase yourself, check access, refund it, check access ends.
5. Only then link the Buy buttons on `/pricing`.

## 5. Operations

- A lapsed purchase drops to the free plan the next time the user is seen. Users with a manual plan (set with `python -m app.admin set-plan`) and no purchase are never changed.
- Paddle emails you an invoice with each payout; forward it to the accountant.
- Webhook logs record only event type and outcome.

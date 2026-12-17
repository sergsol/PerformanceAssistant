# Spec Delta

## Purpose

Let a signed-in user buy the paid plan with the payment method that suits their country, and keep their access in step with what they actually paid for.

## ADDED Requirements

### Requirement: Plans and prices
The system SHALL offer a monthly subscription, a yearly subscription and a one-time 3-month pass, each defined by a configured Stripe price id (`STRIPE_PRICE_MONTHLY`, `STRIPE_PRICE_YEARLY`, `STRIPE_PRICE_PASS_3M`), never by prices hard-coded in code. Polish visitors SHALL see prices in PLN and everyone else in EUR. Billing SHALL be off unless `ENABLE_BILLING=true`.

#### Scenario: Billing switched off
- **WHEN** `ENABLE_BILLING` is false
- **THEN** the checkout and webhook routes answer 404 and the upgrade page shows no purchase button

#### Scenario: Currency by country
- **WHEN** a visitor from Poland opens the upgrade page
- **THEN** the prices are shown in PLN and BLIK is offered at checkout

### Requirement: Checkout with local payment methods
A signed-in free user SHALL be able to start a hosted Stripe Checkout session for a chosen plan. Cards, Apple Pay and Google Pay SHALL be available for every plan; BLIK recurring SHALL be available for subscriptions in PLN and Przelewy24 for the one-time pass in PLN. The server SHALL create the session itself, tie it to the user, and never accept an amount or price id from the browser.

#### Scenario: Create session
- **WHEN** a signed-in user chooses the yearly plan
- **THEN** the server returns a Checkout URL for the configured yearly price linked to that user

#### Scenario: Anonymous visitor
- **WHEN** a request to create a Checkout session carries no valid sign-in
- **THEN** the server answers 401 and creates nothing

#### Scenario: Client tries to set the price
- **WHEN** the request body contains an amount or a price id
- **THEN** it is ignored or rejected and only the plan name chooses the price

### Requirement: Consent before payment
Before a consumer pays, Checkout SHALL show links to the terms and refund policy and SHALL require acknowledgement that access starts immediately and the 14-day right of withdrawal for digital content is lost once it starts. The acknowledgement SHALL be recorded with the billing event.

#### Scenario: Consent missing
- **WHEN** the buyer does not accept the terms and acknowledgement in Checkout
- **THEN** the payment cannot be completed

### Requirement: Webhook is the only source of entitlement
Paid access SHALL be granted, extended and removed only from Stripe webhook events whose signature is verified with `STRIPE_WEBHOOK_SECRET`, never from the browser redirect after payment. Each event id SHALL be processed once. Events with a bad or missing signature SHALL get 400 and change nothing.

#### Scenario: Valid payment
- **WHEN** a verified `checkout.session.completed` or `invoice.paid` event arrives for a user
- **THEN** the user's paid-until date is set or extended and `/api/me` reports the paid plan

#### Scenario: Forged event
- **WHEN** a webhook request has an invalid signature
- **THEN** the server answers 400 and no state changes

#### Scenario: Duplicate delivery
- **WHEN** Stripe sends the same event id twice
- **THEN** the second delivery answers 200 and changes nothing

#### Scenario: Return page before the webhook
- **WHEN** the buyer returns from Checkout before the webhook was processed
- **THEN** the page shows "confirming payment" and polls until the plan becomes paid or a timeout message appears, without granting access itself

### Requirement: Entitlement lifecycle
The paid plan SHALL be active while `paid_until` is in the future or the plan was set manually by the owner. A failed renewal SHALL keep access for a grace period of 7 days, then lock paid features. Cancelling SHALL keep access until the end of the paid period. A 3-month pass SHALL extend `paid_until` by three months and SHALL NOT renew automatically. Locked users SHALL keep their saved data, read-only and exportable only through the manual request procedure.

#### Scenario: Failed renewal
- **WHEN** an `invoice.payment_failed` event arrives and no later success follows
- **THEN** access continues for 7 days and then paid endpoints answer 403

#### Scenario: Cancel
- **WHEN** a user cancels in the customer portal
- **THEN** access remains until the end of the paid period and then ends without a new charge

#### Scenario: Refund or dispute
- **WHEN** a verified refund or lost dispute event arrives
- **THEN** `paid_until` is reduced accordingly and the owner is notified

### Requirement: Customer portal
A paying user SHALL be able to open the Stripe customer portal from the account page to change the payment method, see Stripe receipts and cancel. The server SHALL create the portal session for that user only.

#### Scenario: Open portal
- **WHEN** a paid user presses "Manage subscription"
- **THEN** the server returns a portal URL for that user's own Stripe customer

#### Scenario: No customer yet
- **WHEN** a free user who never paid requests a portal session
- **THEN** the server answers 404

### Requirement: No card data and no payment cookies
Card or bank details SHALL never reach our servers or logs. The anonymous app and the free account SHALL load no payment scripts; Stripe is contacted only after the user chooses to buy.

#### Scenario: Anonymous page load
- **WHEN** an anonymous visitor opens the home page
- **THEN** no request goes to a Stripe domain

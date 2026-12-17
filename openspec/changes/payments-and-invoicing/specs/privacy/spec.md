# Spec Delta

## Purpose

Keep the privacy promise true after payments are added.

## ADDED Requirements

### Requirement: Payment and invoice data is disclosed
The Privacy page SHALL state that card and bank details are handled only by Stripe and SHALL name Stripe, inFakt and the Ministry of Finance KSeF as recipients of payment and invoice data, with the invoice retention period required by Polish accounting law.

#### Scenario: Privacy page content
- **WHEN** a visitor opens the Privacy page after billing is enabled
- **THEN** it names Stripe, inFakt and KSeF and states the invoice retention period

### Requirement: Payment data stored is minimal
The app SHALL store only a Stripe customer id, subscription status, paid-until date and processed event ids, plus per invoice the Stripe and inFakt ids, buyer country, tax ID if given, currency, amounts, VAT and KSeF status. Invoices SHALL be excluded from erasure requests for the legally required retention period.

#### Scenario: Erasure request after a purchase
- **WHEN** a paying user's erasure request is processed
- **THEN** account data is removed and invoice records are kept only for the legal retention period

### Requirement: Anonymous no-write guarantee with billing
With billing enabled, anonymous use SHALL still write nothing and contact no payment provider.

#### Scenario: Anonymous no-write guarantee
- **WHEN** an anonymous user requests an assessment with billing enabled
- **THEN** no table changes and no request goes to a payment provider

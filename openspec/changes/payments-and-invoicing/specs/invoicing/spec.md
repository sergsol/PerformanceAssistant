# Spec Delta

## Purpose

Produce a correct sales document for every payment automatically, with the VAT treatment and e-invoicing route the buyer's status requires.

## ADDED Requirements

### Requirement: Invoice after every successful payment
For every paid Stripe invoice or one-time payment the system SHALL record a billing document and create an invoice in inFakt through its API using `INFAKT_API_KEY`, then email it to the buyer. Creation SHALL be idempotent per Stripe invoice or payment id, so a repeated event never produces a second invoice.

#### Scenario: Paid renewal
- **WHEN** a verified `invoice.paid` event arrives
- **THEN** one billing document is stored and one inFakt invoice is created and emailed to the buyer

#### Scenario: Repeated event
- **WHEN** the same payment is delivered again
- **THEN** no second inFakt invoice is created

#### Scenario: inFakt unavailable
- **WHEN** inFakt answers with an error or times out
- **THEN** the document stays `pending` with the error kept, the webhook still answers 200, and `python -m app.admin billing retry` processes it later

### Requirement: Buyer type decides the route
The invoice SHALL carry the buyer data given at Checkout. A buyer without a business tax ID is a consumer: the invoice is created and emailed as PDF and is not sent to KSeF. A buyer with a Polish NIP or an EU VAT ID is a business: the invoice SHALL be sent to KSeF, and for a valid EU VAT ID outside Poland the invoice SHALL carry the reverse-charge or not-subject-to-Polish-VAT marking the accountant confirms, with no VAT.

#### Scenario: Consumer
- **WHEN** a payment has no tax ID
- **THEN** the invoice is created with the VAT treatment of the current `VAT_MODE` and no KSeF submission is made

#### Scenario: Polish business
- **WHEN** a payment includes a Polish NIP
- **THEN** the invoice is created with buyer name and NIP and submitted to KSeF, and the KSeF number is stored on the document when accepted

#### Scenario: EU business
- **WHEN** a payment includes a valid VAT ID from another EU state
- **THEN** the invoice shows reverse charge and zero VAT

### Requirement: VAT mode follows the seller's status
The system SHALL run in one of two modes set by `VAT_MODE`: `exempt` (seller uses the art. 113 exemption; no VAT is added to any price and invoices carry the exempt marking) or `payer` (VAT is calculated by Stripe Tax from the buyer's country and status). The mode SHALL be changed only by the owner after the accountant confirms the status. The billing document SHALL store country, currency, net, VAT rate, VAT amount and gross so the owner can produce VAT, OSS and JPK data from it. Filing returns is the owner's task and is outside the app.

#### Scenario: Exempt mode, Polish consumer
- **WHEN** a Polish consumer pays in `exempt` mode
- **THEN** the invoice shows no VAT, is marked as exempt, and the gross price equals the displayed price

#### Scenario: Payer mode, consumer in another EU country
- **WHEN** a consumer in Germany pays in `payer` mode with OSS registration
- **THEN** the document records country DE, the German rate and the VAT amount

### Requirement: Exemption limit and EU threshold are tracked
The system SHALL keep a running total, per calendar year, of net sales recorded in billing documents, and the owner SHALL be able to add other sales (for example IT services) as a manual figure. When the total reaches 80% of the 240,000 zł exemption limit, or EU consumer sales reach 80% of the 10,000 EUR threshold, the owner SHALL be notified. Reaching 100% SHALL block switching billing on for new purchases until the owner confirms the mode, because the exemption is lost from the transaction that exceeds the limit.

#### Scenario: Approaching the limit
- **WHEN** the yearly total including the manual figure passes 80% of 240,000 zł
- **THEN** the owner is notified once with the current totals

#### Scenario: Limit reached
- **WHEN** a payment would take the total above the limit
- **THEN** the owner is alerted immediately and the document is flagged for accountant review

#### Scenario: Report
- **WHEN** the owner runs `python -m app.admin billing limits`
- **THEN** the yearly totals, the manual figure and the percentages of both limits are printed

#### Scenario: Export report
- **WHEN** the owner runs `python -m app.admin billing report --quarter 2027Q1`
- **THEN** a table of documents with country, rate and amounts for that quarter is printed

### Requirement: KSeF status is tracked
After submission the system SHALL read the KSeF status from inFakt until it is `success` or `error`. An error SHALL leave the document flagged and notify the owner; nothing is submitted twice.

#### Scenario: KSeF rejects
- **WHEN** KSeF returns an error for an invoice
- **THEN** the document status is `ksef_error` with the description, and the owner gets a notification

### Requirement: Refunds need a corrective invoice
A verified refund event SHALL mark the matching document `needs_correction` and notify the owner. Corrective invoices are created manually in inFakt in the first release.

#### Scenario: Refund
- **WHEN** a charge is refunded
- **THEN** the related document is flagged `needs_correction` and no automatic credit note is issued

### Requirement: Secrets and failures stay private
API keys SHALL be read only from environment variables and never logged. Logs and alerts SHALL contain document ids and error codes, not buyer names, emails or tax IDs.

#### Scenario: Error log
- **WHEN** invoice creation fails
- **THEN** the log line holds the document id and the HTTP status without personal data

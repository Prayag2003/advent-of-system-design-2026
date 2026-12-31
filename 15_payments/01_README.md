# Day 15 · Payment Service

[Interview questions](02_INTERVIEW_QA.md) · [Worked answers](03_solution.md)
## Problem

A customer taps Pay on a $100 marketplace order. The card provider captures the payment, but the mobile connection drops the reply. The customer taps again. The service must return the original result and credit the seller $90 and the marketplace $10 exactly once. Finance must be able to trace the payment from capture to the provider’s settlement report and explain any difference.

## Requirements

### Functional

- Accept card payments at checkout through a provider, using provider-issued payment tokens or references.
- Reuse one idempotency key for repetitions of the same attempt and show pending payments as processing.
- Record captures, refunds, fees, and settlements in an append-only double-entry ledger.
- Reconcile the nightly settlement file and route unresolved differences to operations.

### Non-functional

- Handle 1,000,000 payments per day. Size peak traffic separately from the daily average.
- Permit at most one successful charge per order, including concurrent tabs and recovery after a crash.
- Keep the result and journal atomic locally. Make replay of provider notifications and settlement imports safe.
- Audit money movements in integer minor units, balanced per currency. Track outstanding unknowns and reconciliation differences.

## Back of the envelope

**Given:** 1,000,000 payments per day, one provider timeout per 1,000 calls, and five minutes per manual check. Assume one initial provider call per payment for sizing.

| Find | Calculation | Result |
| --- | --- | --- |
| Average initial payments per second | 1,000,000 ÷ 86,400 | ≈ 11.6/s |
| Unknown results per day | 1,000,000 ÷ 1,000 | 1,000/day |
| Manual review per day | 1,000 × 5 ÷ 60 | ≈ 83.3 staff-hours |
| Eight-hour shifts | 83.3 ÷ 8 | ≈ 10.4 shifts, or 11 whole shifts |

Automate status recovery and nightly matching. Reserve manual review for ambiguous or aged exceptions.

## High-level design

```mermaid
flowchart LR
    Client[Checkout] -->|Card data in hosted form| PSP[Payment provider]
    Client -->|Payment reference and attempt key| API[Payment service]
    API -->|Claim or read attempt| DB[(Attempts and journal)]
    API -->|Stable provider key| PSP[Payment provider]
    PSP --> Networks[Card networks]
    PSP -->|Verified event| Recover[Outcome recovery]
    Recover -->|Query status| PSP
    Recover -->|Finalize once| DB
    PSP -->|Nightly settlement file| Recon[Reconciler]
    DB -->|Journal and provider references| Recon
    Recon -->|Post verified movements once| DB
    Recon --> Exceptions[Exception queue]
```

- The **payment service** owns checkout identity, request validation, and provider submission.
- The **database** owns attempt state and balanced journal transactions. The provider owns the external charge outcome.
- The **recovery worker** resolves timeouts and late events. The **reconciler** compares the ledger with provider settlement independently of the checkout response.

## API and data model

```text
POST /orders/{order_id}/payments   Idempotency-Key: checkout-attempt-id
GET  /orders/{order_id}/payments/{attempt_id}

PaymentAttempt {order_id, attempt_id, request_fingerprint, provider_key,
                provider_payment_id, status, stored_result}
Journal       {journal_id, payment_attempt_id, source_event_id, currency}
Entry         {journal_id, account_id, direction, minor_amount}
```

Scope an attempt to the authenticated customer and order. Bind the key to the intended operation and immutable request fields. Enforce one unresolved or successful charge attempt per order in durable state. Key provider-originated postings by their provider transaction or movement identifiers to deduplicate a single capture observed through the API, webhook, and settlement file.

## Request paths and trade-offs

### Lost reply and concurrent Pay taps

Check for a stored attempt result first. If absent, atomically claim the attempt before any provider call. A concurrent repeat can receive processing while the claimant submits the charge with the stable provider key recorded for that attempt. On confirmed capture, write the journal and terminal result in one database transaction, then reply. If the reply disappears, the next request returns the committed result. Storing the result also protects retries that arrive after the provider forgets its key. [Stripe idempotency](https://docs.stripe.com/api/idempotent_requests) · [Airbnb’s duplicate-payment design](https://medium.com/airbnb-engineering/avoiding-double-payments-in-a-distributed-payments-system-2981f6b070bb)

![Attempt A17 records the provider’s single charge and saves the payment result with the ledger.](assets/saved-result.jpg)

If the receipt gets lost, a retry with key `A17` can return the saved result for order 1042.

### Provider timeout and crash recovery

Represent the timeout as **unknown** and show **Processing**. Recover via provider lookup, verified callbacks, or a retry with the same provider operation identity while its guarantee still applies. A worker crash after submission can leave an in-progress attempt, so sweep stale claims into recovery. Never issue a fresh charge while the first could still succeed. Stripe can cache errors as well as successes, and keys can be pruned after at least 24 hours. After expiry or an ambiguous cached response, use provider status and reconciliation to establish the outcome. Keep fulfillment on hold until success is confirmed. [Stripe idempotency](https://docs.stripe.com/api/idempotent_requests)

### Capture, refund, and settlement

On the $100 capture, debit provider clearing $100, credit seller payable $90, and credit commission revenue $10. Clearing is an asset representing what the provider owes before settlement. For a full refund before seller payout under the example split, debit seller payable $90 and commission revenue $10 and credit provider clearing $100. Partial refunds post the relevant amounts under the marketplace’s allocation policy. Every journal balances and remains immutable. [Square’s immutable double-entry ledger](https://developer.squareup.com/blog/books-an-immutable-double-entry-accounting-database-service/)

### Reconcile every night

Archive the source report and import its rows idempotently. Join by provider payment or balance-transaction references and currency. Compare gross, fee, net, settlement window, and adjustment types. A separate example with $10 gross, $0.59 fee, and $9.41 deposit produces a settlement journal debiting cash $9.41 and fee expense $0.59 and crediting provider clearing $10. Provider-only captures, overdue missing settlements, possible duplicate captures, and unexplained amounts go through evidence-based recovery or an exception queue. Confirm timing and payout eligibility before releasing seller funds. [Stripe payout reporting](https://support.stripe.com/questions/find-what-transactions-were-included-in-or-impacted-a-payout-amount)

### Hosted card entry and PCI DSS

Use a PCI DSS-validated provider’s hosted checkout or hosted payment fields. The browser sends card data directly to the provider and the marketplace uses the payment-method reference, order ID, and amount. Store references for customer-authorized reuse and use the original charge reference for refunds. A qualifying integration can reduce PCI DSS scope and may qualify for SAQ A. Review the actual integration and eligibility criteria with the payment provider or acquirer, including protections against script attacks for embedded forms. [PCI SSC on hosted forms](https://www.pcisecuritystandards.org/faqs/1438/) · [PCI SSC on embedded form eligibility](https://www.pcisecuritystandards.org/faqs/1588/)

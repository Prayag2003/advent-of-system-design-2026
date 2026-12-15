# Day 15 · Payment Service worked answers

[Design notes](01_README.md) · [Interview questions](02_INTERVIEW_QA.md)

## Q1 · Retry a dropped checkout reply

**A.** Reuse one idempotency key per checkout attempt and return its stored outcome on a repeat. A key generated independently for each arrival cannot identify the repeat. An amount-and-card heuristic can reject legitimate separate orders, and disabling retries leaves the customer uncertain.

## Q2 · Order the payment steps

1. Look up the key and return the stored result when available.
2. Atomically claim the key as in progress. If another request won the claim, return its known state.
3. Call the provider with the same stable operation key.
4. On confirmed capture, commit the ledger entries and terminal result in one database transaction.
5. Reply to the app.

The provider call and the database commit are separate operations. A crash between them requires recovery of the same attempt.

## Q3 · Handle a provider timeout

**A.** Store Unknown and show Processing. Query the status or retry the same provider operation within its idempotency guarantee. A refund requires a confirmed charge, fulfillment requires confirmed success, and a fresh charge risks charging the customer twice.

## Q4 · Estimate the daily manual workload

1,000,000 ÷ 1,000 = **1,000 unknown payments/day**. At five minutes each this is 5,000 minutes, or **83.3 staff-hours/day**, about **11 whole eight-hour shifts**. Automate the recovery checks and reconcile residual cases.

## Q5 · Record the $100 split

**D.** Append balanced double-entry postings. The exercise calls the debit cash. Use provider clearing at capture when the bank cash has yet to settle.

| Account | Debit | Credit |
| --- | ---: | ---: |
| Provider clearing | $100 | |
| Seller payable | | $90 |
| Commission revenue | | $10 |
| **Total** | **$100** | **$100** |

Post refunds, fees, and corrections as new journals. A mutable status or balance can summarize activity, while the append-only entries explain it.

## Q6 · Match settlement mismatches

| Prompt mismatch | Most likely cause in the exercise |
| --- | --- |
| Provider has a charge missing from the ledger | The charge succeeded, but a timeout hid the outcome. |
| Ledger shows a payment absent from settlement | It may be pending or outside the cutoff. If declined, an internal paid posting is an error to investigate. |
| The provider shows two charges for one order | A retry may have used a fresh idempotency key. |
| A $10 payment settled as $9.41 | The provider likely retained a $0.59 fee. Verify the fee in the report and post it separately. |

Treat these matches as investigation hypotheses. Verify provider records before posting corrections.

## Q7 · Reduce card-data scope

**A.** Use a PCI DSS-validated provider’s hosted or embedded payment form. Card data goes directly to the provider, and the marketplace uses a payment-method reference. Use the original payment reference for refunds and an eligible saved payment method for later charges. Hashing, truncating, or encrypting a number after your API receives it still exposes the API to card data. A qualifying hosted integration can reduce scope and may qualify for SAQ A. Eligibility depends on the full integration and applicable requirements, including the embedded page’s script protections. [PCI SSC on hosted forms](https://www.pcisecuritystandards.org/faqs/1438/) · [PCI SSC on embedded form eligibility](https://www.pcisecuritystandards.org/faqs/1588/)

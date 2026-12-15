# Day 15 · Payment Service interview questions

[Design notes](01_README.md) · [Worked answers](03_solution.md)

1. **What does the client retry after a dropped reply?** The same checkout attempt with the same idempotency key. The API reads the original durable result. A different key must still go through the order-level guard.
2. **What if two requests both see no result?** A conditional insert or unique constraint lets only one claim the attempt before the provider call. Other requests observe processing or the stored outcome.
3. **What if the provider charges the card just before the worker crashes?** Recover the existing attempt using its provider identity. Post the confirmed capture and result once in the same local transaction.
4. **What status should a 30-second provider timeout produce?** Unknown internally and Processing at checkout. Hold fulfillment and keep recovery tied to the existing provider operation.
5. **What happens after the provider’s idempotency window?** Resolve via lookup, events, or reconciliation. An expired key alone cannot establish that the original charge failed.
6. **How much manual work would the timeout rate generate?** One thousand unknowns a day at five minutes each is about 83.3 staff-hours. Automate routine recovery.
7. **Where does the captured $100 go in the ledger?** Debit provider clearing $100. Credit seller payable $90 and commission revenue $10. Cash is posted on settlement.
8. **How do you handle duplicate provider events?** Deduplicate delivery and use a unique reference for the underlying financial movement. The capture response and webhook may describe the same charge even when their event IDs differ.
9. **How do you record a partial refund?** Post a new, balanced reversal for the agreed share of the seller payable and commission. Deduplicate the refund by its own operation identity.
10. **How do you investigate a payment missing from the nightly report?** Check the settlement cutoff and lifecycle status first, then escalate aged discrepancies. Compare provider references, gross, fees, net, and currency before adjusting the ledger.
11. **How can checkout reduce its PCI DSS scope?** Use card fields served by a validated provider and keep card data on the provider path. Tokenization can help meet SAQ A eligibility when the full integration qualifies. Hashing or encrypting at your server still requires handling the raw card number there. [PCI SSC on embedded forms](https://www.pcisecuritystandards.org/faqs/1588/)

# Day 23 · Worked checkout answers

[Design notes](01_README.md) · [Interview questions](02_INTERVIEW_QA.md)

| Question | Answer |
| --- | --- |
| Q1 | **A** · Refund the charge, then release the stock. |
| Q2 | **B** · Reserve at checkout with a 10-minute hold. |
| Q3 | **540,000 orders** waiting. |
| Q4 | **D** · Reuse the ID created when checkout opens and enforce uniqueness. |
| Q5 | Reserve → release. Charge → refund. Book → cancel. Receipt → send last. |

## Q1 · Courier booking fails after a charge

**A. Refund the card, then release the stock.** Inventory and Payments already committed changes. For `ord_2048`, issue one refund for the $399 charge `ch_814` and release the `hold_42` inventory allocation after the refund is confirmed. The courier returned a definite rejection, so there is no booking to cancel. The receipt is never sent for this failed checkout. The orchestrator persists the failure, refund, and release so another worker can resume. [Azure Saga pattern](https://learn.microsoft.com/en-us/azure/architecture/patterns/saga)

- **B** would require the payment provider and each participant to support two-phase commit.
- **C** postpones a routine recovery and leaves shoppers waiting. A person can handle unresolved exceptions.
- **D** can help a transient error. A confirmed rejection or expired retry window needs compensation.

## Q2 · When stock stops being available

**B. At checkout, under a 10-minute hold.** An atomic conditional update reserves a unit only while stock is available. On payment success the live reservation becomes a paid allocation. An expiry worker returns abandoned stock through a conditional transition. An in-flight payment with an unknown result needs reconciliation before the inventory and money are finalized.

- **A** ties up consoles in abandoned carts.
- **C** allows more shoppers to be charged than there are units available.
- **D** holds a database lock while waiting for a shopper and a payment provider. The hold is a committed record that expires, so the lock can be released immediately.

## Q3 · Orders waiting after the rush

1. Each second, **2,000 − 1,100 = 900 orders** join the backlog.
2. Ten minutes is **600 seconds**.
3. **900 × 600 = 540,000 orders** waiting when the rush ends.
4. With arrivals stopped, **540,000 ÷ 1,100 ≈ 491 seconds**, or about **8 minutes 11 seconds**. With continuing arrivals, use the difference between the provider’s capacity and the new arrival rate.

The immediate capacity shortfall is **900 ÷ 2,000 = 45%** during the surge. A durable queue lets the app acknowledge accepted work as pending while charging happens later. This is the separate rate exercise supplied with the prompt. The 500-console sale admits only orders that have a valid reservation for that item.

## Q4 · Retry Place order after a lost response

**D. Keep the same checkout ID under a unique key.** Send `ck_8R2A` on both tries. Checkout inserts under a unique `(shopper_id, idempotency_key)` and creates the first command in that transaction. The retry finds `ord_2048`, so there is one order and one stock reservation. The charge command uses its own stable key, `ord_2048:charge`, on every provider retry. A refund has a separate stable key. [Stripe on idempotent requests](https://docs.stripe.com/api/idempotent_requests)

- **A** prevents a second tap. Network retries can still happen.
- **B** creates a fresh identity for the same intent.
- **C** relies on timing and cart similarity, and can both reject legitimate purchases and miss retries.

## Q5 · Match each step to its compensation

| Checkout step | Match | What it means for this order |
| --- | --- | --- |
| Reserve stock | **Release the hold** | Return one console to available stock. If paid, release its allocation once the refund is confirmed. |
| Charge the card | **Refund the charge** | Refund $399 against `ch_814`, keeping the charge and refund in the audit history. |
| Book a courier | **Cancel the booking** | Cancel `book_77` if it was created and is still cancellable. Q1 had no successful booking. |
| Email the receipt | **Can’t be taken back, so it runs last** | Send after the order is confirmed. Retry a failed send independently. |

For the Q1 failure, the sequence is **refund → release**. For a reversible cancellation after a successful booking, a checkout can use **cancel booking → refund → release** under the business rules in this lesson. Once delivery or email has gone out, a return or correction can handle the new business state. [Azure compensating transaction pattern](https://learn.microsoft.com/en-us/azure/architecture/patterns/compensating-transaction)

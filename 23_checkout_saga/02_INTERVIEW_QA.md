# Day 23 · Checkout saga interview questions

[Design notes](01_README.md) · [Worked answers](03_solution.md)

## 1. What is a saga, and why does checkout need one?

One checkout is several actions performed by different services. Each action saves its own result. If the courier rejects the delivery, the hold and the $399 charge still exist. The saga uses the saved results to refund the original charge and release the console. When an operation fits entirely inside one database, that database can roll back all uncommitted writes together.

## 2. Why does the example refund before releasing stock?

The courier never made a booking, so the completed work is the charge and stock allocation. This checkout unwinds the charge first and releases the item after the refund is confirmed. Other workflows can use a different compensation order when business dependencies permit it.

## 3. Which undo applies when the courier call times out?

First find out whether the provider booked a slot. Use the same booking key, lookup by merchant reference, or process a verified result event. Cancel a booking that exists if cancellation is still allowed. An explicit no-slot rejection with no booking needs no courier compensation.

## 4. How do two shoppers avoid taking the last console?

Inventory decrements stock with `available >= 1` and inserts the hold in the same short transaction. The database lets just one decrement succeed when one unit remains. The transaction ends before the shopper pays. The expiry worker releases a hold through a conditional transition and increments stock only when that transition succeeds.

## 5. What happens if payment succeeds just as the hold expires?

Make payment claim a live hold before it calls the provider. The expiry worker skips in-flight holds during a bounded reconciliation window. The system reconciles ambiguous payments and uses guarded transitions to allow a single final allocation or release. If the item is already released and a charge arrives late, issue an idempotent refund and skip fulfillment.

## 6. How do you recover after a worker dies during compensation?

Read the persisted saga steps for `ord_2048` and resume the pending command. If the refund result is unknown, look it up by reference or retry with `ord_2048:refund` when deduplication is guaranteed. Save the refund result before moving to the release. Alert on a compensation that remains stuck beyond its retry window.

## 7. How do you make Place order safe to retry?

Generate `ck_8R2A` once per checkout and reuse it on timeout. The server atomically claims `(shopper_id, key)` and creates the order and first command. A retry with the same payload returns `ord_2048`. A different payload with the same key is a conflict. Payment has its own stable key for each operation.

## 8. Where does the outbox help?

Checkout can save an order and then crash before publishing the first command. Persist both the order state and the outbound command in one transaction. A relay reads committed outbox rows and may publish more than once, so the receiving worker checks a stable command ID before applying work.

## 9. What does the app show after a failed courier booking?

Show that delivery failed and report whether a refund is pending or complete. After the refund and inventory release are verified, the saga reaches `CANCELLED`. A refund can be confirmed by the provider before it appears on a bank statement. Preserve references for support.

## 10. What if the receipt fails to send?

Keep the order confirmed and retry the email independently. Send from the committed order confirmation event, with a stable receipt identifier. A message delivered to a mailbox cannot be recalled reliably. If the order later changes, a correction or cancellation notice can communicate the new state.

## 11. What is the queue size after the 10-minute surge?

The provider is short by 900 charges/s. Over 600 seconds the queue grows to **540,000 orders**. At 1,100 charges/s with arrivals stopped, draining takes about **491 seconds**. In the console sale, only inventory-backed orders enter the charge queue, and the worker checks hold validity before payment.

## 12. Where would two-phase commit fit?

Two-phase commit needs every participant to support the protocol and can hold resources while the coordinator waits. This example includes outside payment and courier APIs. Their own operations and compensation endpoints make the saga a better fit. A single local database transaction still protects each service’s authoritative state.

## 13. If the steps are sequential, what does the saga buy you?

It preserves the result of each step across service boundaries and gives the workflow a recovery path. If the courier rejects delivery, Checkout can refund the correct charge and release the correct console. Those dependencies are per order. While order A waits for its payment result, order B can reserve a different item. Independent steps within one order can overlap when the workflow defines a safe dependency and compensation plan.

## 14. What is the difference between a command and an event?

`ChargeCard` is a request for the Payments service to do work. `PaymentSucceeded` reports a result that has already happened. In the orchestrated checkout, Checkout uses the result to choose its next command. In the choreographed checkout, Inventory subscribes directly to that result and allocates the held unit.

## 15. How does a choreographed checkout undo a failed booking?

Shipping publishes `CourierRejected` once it knows there is no booking. Payments consumes that event, refunds the original charge, and publishes `PaymentRefunded` after the result is confirmed. Inventory then releases the allocation and publishes `StockReleased`. Orders records cancellation. Each subscriber makes its own write durable and recognizes duplicate deliveries.

## 16. Which coordination model would you choose for this order?

Use orchestration if the team needs one place to see status, deadlines, and compensation paths. Keep decision logic with Checkout and domain rules with the service that owns the data. Choreography fits a small group of services with clear event dependencies. Adding several failure cases makes the full flow harder to trace across subscribers.

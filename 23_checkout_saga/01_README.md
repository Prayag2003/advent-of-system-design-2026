# Day 23 · Checkout sagas in microservices

[Slides](dist/checkout-saga/index.html) · [Interview questions](02_INTERVIEW_QA.md) · [Worked answers, including Q5](03_solution.md#q5--match-each-step-to-its-compensation) · [Editable slide project](video-projects/checkout/README.md)

## 1. Problem

A shopper places an order for the last console. Inventory sets one aside. Payments charges the shopper **$399**. Then the courier says there are no slots. Inventory, Payments, and Shipping each own a database, and the payment provider has already taken the money. Checkout must give the shopper a clear outcome and undo the effects that are still reversible.

A **saga** is a sequence of steps that commit separately. A **compensation** is a new business action that counteracts an earlier step. For this order, Checkout records the failed delivery, refunds the charge, and returns the console to stock. The original charge and its refund both stay in the history. A **saga orchestrator** is the part of Checkout that reads the saved progress and decides what to do next. [Azure Architecture Center on sagas](https://learn.microsoft.com/en-us/azure/architecture/patterns/saga)

We follow order `ord_2048` for one console at $399 throughout the lesson.

## 2. Requirements

### Functional

- Reserve stock when the shopper starts checkout. An unpaid hold lasts up to **10 minutes**. An abandoned cart holds nothing.
- Charge the card for the server-calculated total. Create a courier booking only after the charge is confirmed and the item is allocated to this order.
- Confirm checkout only after stock, payment, and delivery are in place. Send the receipt after that decision is saved.
- Recover from failures and timeouts. Retry temporary failures within a deadline and compensate completed steps if fulfillment cannot proceed.
- Return the same order when the app resends the same checkout request. Offer a status endpoint while payment or compensation is running.

### Non-functional

- Prevent overselling even when many shoppers compete for the final unit. Enforce the stock constraint in Inventory.
- Keep the charge and refund safe to retry. A worker restart, duplicate message, or lost response must preserve the business outcome.
- Respect the provider’s **1,100 charges/s** limit in the sizing scenario. Keep accepted work durable when the queue grows. Track how long the oldest order has waited, since holds expire.
- Keep a record of the money, stock, and delivery operations by order ID. Surface unresolved operations for reconciliation.

## 3. Back of the envelope

**Given:** **10,000 shoppers** for **500 consoles**, and **10-minute holds**. The queue question gives a separate aggregate-capacity exercise with **2,000 eligible orders/s**, capacity of **1,100 charges/s**, and a **600 s** rush. Start with an empty queue, assume both rates hold during the rush, and count work waiting to be charged.

| Quantity | Calculation | Result |
| --- | --- | --- |
| Queue grows each second | 2,000 − 1,100 | 900 orders/s |
| Backlog at rush end | 900 × 600 | **540,000 orders** |
| Drain time with arrivals stopped | 540,000 ÷ 1,100 | **491 s, about 8 min 11 s** |
| Immediate capacity shortfall | 900 ÷ 2,000 | **45%** of arrivals |

With continued arrivals, divide the backlog by `service rate − new arrival rate`. If the rate gap is zero or negative, the queue cannot drain. In the console sale, reserve the inventory before admitting an order for charging. Limit the number of accepted orders and check the hold before dispatching payment. A queue smooths a burst, while stock and payment capacity determine how much work the system can accept.

## 4. High-level design

```mermaid
flowchart LR
    Shopper[Shopper app] -->|Place order and check status| API[Checkout API]
    API --> OrderDB[(Orders, saga steps, outbox)]
    OrderDB -->|Relay pending work| Queue[Durable work queue]
    Queue --> Saga[Checkout orchestrator]
    Saga -->|Save progress and next work| OrderDB
    Saga -->|Reserve, allocate, release| Inventory[Inventory service]
    Saga -->|Charge, look up, refund| Payments[Payments service]
    Saga -->|Book, look up, cancel| Shipping[Shipping service]
    Inventory --> Stock[(Stock and hold records)]
    Payments --> PayDB[(Payment operations)]
    Shipping --> ShipDB[(Booking records)]
    Payments --> PSP[Card provider]
    Shipping --> Courier[Courier provider]
    Queue -->|Order confirmed| Mail[Receipt worker]
```

| Owner | What it knows |
| --- | --- |
| Checkout | Shopper request, current order status, completed steps, provider references, and which command is due next. The queue delivers work. The order database tracks its progress. |
| Inventory | Available stock and the reservation or allocation for each order. A short local transaction protects the last console. |
| Payments | The charge, refund, and their provider operation IDs. External results are reconciled through provider lookups and verified events. |
| Shipping | Whether a booking exists and whether cancellation completed. A timeout may leave the booking outcome unknown. |
| Receipt worker | The confirmation event and its delivery result. An email failure can be retried after checkout succeeds. |

The **transactional outbox** is a table for messages that still need publishing. When Checkout saves an order or moves a saga forward, it saves the associated message in the same local transaction. A relay publishes committed rows and retries on failure. If it publishes twice, a worker can recognize the same command ID and return the saved result. Apply the same principle to service-local result events when they are published asynchronously. [AWS Prescriptive Guidance on the transactional outbox](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html)

## 5. API and data model

```http
POST /orders
Idempotency-Key: ck_8R2A
Content-Type: application/json

{"cart_id":"cart_17","cart_version":4}
```

Checkout authenticates the shopper, snapshots the cart, and calculates the price. It creates `ord_2048` under a unique `(shopper_id, idempotency_key)` and saves the first command in the same transaction. A suitable response is `202 Accepted` with the order ID, `RECEIVED` status, and `Location: /orders/ord_2048`. Once the order exists, the same key and request returns that order reference. A changed payload under the same key returns a conflict. Separate checkout attempts get separate keys. `GET /orders/ord_2048` reports current state.

| Record | Example fields |
| --- | --- |
| `orders` | `order_id=ord_2048`, `shopper_id`, `idempotency_key=ck_8R2A`, `request_fingerprint`, `amount_minor=39900`, `currency=USD`, `status`, `version` |
| `saga_steps` | `order_id`, `operation`, `command_id`, `status`, `external_ref`, `next_attempt_at`, `last_error`. One stable command per logical operation. |
| `stock_holds` | `hold_id=hold_42`, `order_id`, `sku=console`, `qty=1`, `expires_at=12:10`, `status=HELD` |
| `payment_operations` | `order_id`, `command_id`, `kind`, `provider_ref=ch_814` for the charge, `status` |
| `outbox` | `message_id`, `order_id`, `type`, `payload`, `published_at` |

Availability can be decremented with one conditional update inside the transaction that inserts the hold.

```sql
UPDATE stock
SET available = available - 1
WHERE sku = 'console' AND available >= 1;
```

Zero rows updated means sold out. Inventory writes the hold only after a successful decrement, enforces one hold per order and SKU, and returns the same hold on replay. A duplicate that loses the insert race must roll back the decrement and read the winner. Release or expiry increments availability only if it also changes that hold from the expected live state in the same local transaction. This keeps duplicate commands and the expiry worker from returning the same unit twice.

## 6. Follow one order

### Why use a saga if the steps are sequential?

The step order reflects the checkout rules. One order needs a valid reservation before charging and a confirmed payment before booking delivery. The saga makes that sequence recoverable across services. When delivery fails after payment, the saved steps tell a worker exactly which charge to refund and which unit to release. Each service commits locally, so inventory holds no database lock while the order waits on a provider.

The dependencies apply **within an order**. While order A waits for payment, another worker can reserve a different item for order B. Both orders can be in progress at once, subject to available stock and provider capacity. Independent work inside a more complex saga can also run concurrently when its business rules allow it. The saga gives the team a way to recover from partial success. Each order still pays the latency of its dependent steps. [Azure Architecture Center on sagas](https://learn.microsoft.com/en-us/azure/architecture/patterns/saga)

### Orchestration and choreography

A **command** asks a particular service to do something, such as `ChargeCard`. An **event** reports what happened, such as `PaymentSucceeded`. Both carry `order_id=ord_2048`. The command also carries a stable operation ID such as `ord_2048:charge`. The result includes that operation ID and the provider reference `ch_814`, which gives Checkout an exact charge to look up or refund.

#### Orchestration · Checkout decides

1. Checkout saves `ord_2048` and writes `ReserveStock` to its outbox. A relay delivers the command to Inventory.
2. Inventory commits `hold_42` in its own database and returns `StockReserved`. Checkout saves the result and queues `ChargeCard` in the same transaction.
3. Payments confirms `ch_814` and returns `PaymentSucceeded`. Checkout asks Inventory to allocate the reserved unit. After that result is saved, Checkout queues `BookCourier`.
4. If Shipping returns `CourierRejected`, Checkout saves `COMPENSATING` and queues `RefundCharge`. A confirmed refund lets it queue `ReleaseStock`. It saves `CANCELLED` after the release.

The saved workflow gives support one place to inspect progress and makes recovery rules explicit. Checkout owns the decisions, so its state store and workers need to be available. Replicas can take over work by claiming an order or advancing it only from the expected version. Duplicate replies should leave the state and next command unchanged. [AWS on saga orchestration](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/saga-orchestration.html)

![Checkout asks Shipping to book a courier and receives CourierRejected for order ord_2048.](assets/courier-rejection.jpg)

#### Choreography · Services react to events

Each service commits its own change and records the corresponding event in its local outbox. Subscribers use the order ID to relate events to the right purchase. The broker delivers those events, while each subscriber decides which action its event triggers.

| Event published | Subscriber and action |
| --- | --- |
| Orders publishes `OrderPlaced` | Inventory reserves one unit and publishes `StockReserved`. |
| Inventory publishes `StockReserved` | Payments charges $399 and publishes `PaymentSucceeded`. |
| Payments publishes `PaymentSucceeded` | Inventory allocates the held unit and publishes `StockAllocated`. |
| Inventory publishes `StockAllocated` | Shipping books a courier. It publishes `CourierBooked` or a definite `CourierRejected` after checking the result. |
| Shipping publishes `CourierBooked` | Orders confirms the order and publishes `OrderConfirmed`. The receipt worker subscribes to that event. |
| Shipping publishes `CourierRejected` | Payments refunds `ch_814` and publishes `PaymentRefunded` when confirmed. |
| Payments publishes `PaymentRefunded` | Inventory releases `hold_42` and publishes `StockReleased`. Orders can then mark this failed checkout cancelled. |

This version has no workflow controller. The dependency rules live in subscriptions, so a short flow can be simple to add, but a timeout or compensation branch requires investigating several services. Keep correlation IDs across events, deduplicate delivery, and guard local state transitions against stale or out-of-order events. Orders still owns the status shown to the shopper. A broker outage can delay either design. [AWS on saga choreography](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/saga-choreography.html)

For this lesson’s checkout, orchestration makes refund deadlines, booking checkbacks, and recovery easier to see together. Choreography uses the same business rules and may suit a small flow whose event dependencies stay easy to follow.

### When every step succeeds

1. At **12:00**, Inventory creates `hold_42` for one unit. The hold expires at **12:10** if it remains unpaid.
2. A worker moves the live hold to `PAYMENT_PENDING` before dispatching the charge. On a timely, confirmed charge `ch_814`, Inventory turns the reservation into an allocation for this order.
3. Shipping books a slot and returns `book_77`. Checkout saves `CONFIRMED` and its receipt event together.
4. The receipt worker sends the email. It uses the confirmation event as a deduplication key and uses provider-side deduplication if available. An ambiguous email delivery may still require reconciliation.

### When the courier says there are no slots

![After the courier rejects the booking, Payments refunds $399 and Inventory releases the console.](assets/compensation.jpg)

The courier never booked a slot. Checkout refunds the charge first, then returns the console to stock.

```mermaid
sequenceDiagram
    participant C as Checkout orchestrator
    participant I as Inventory
    participant P as Payments
    participant S as Shipping
    C->>I: Reserve console, ord_2048
    I-->>C: hold_42
    C->>P: Charge $399, ord_2048:charge
    P-->>C: ch_814 succeeded
    C->>I: Allocate console to paid order
    C->>S: Book courier, ord_2048:book
    S-->>C: No slot, no booking created
    Note over C: Save COMPENSATING
    C->>P: Refund ch_814, ord_2048:refund
    P-->>C: Refund succeeded
    C->>I: Release hold_42 allocation, ord_2048:release
    I-->>C: One unit returned
    Note over C: Save CANCELLED
```

There is no booking to cancel after an explicit rejection. The completed steps are reversed in this order because that is the checkout policy for this example. If a booking completed and the order is cancelled while shipment is still reversible, cancel it before refunding the charge and releasing the item. A delayed compensation is still work in progress. The app can show **Delivery unavailable · refund pending** until the refund is confirmed. Even after confirmation, the shopper’s bank can take time to reflect it. [Azure Architecture Center on compensation order and recovery](https://learn.microsoft.com/en-us/azure/architecture/patterns/compensating-transaction) · [Stripe on refund states](https://docs.stripe.com/refunds)

### When a reply or worker is lost

- **Place order timed out.** Retry with `ck_8R2A`. Both requests resolve to `ord_2048`. The server enforces the unique key so simultaneous submissions cannot both create an order.
- **Charge or booking timed out.** Start with an unknown outcome. Check the provider reference or verified result event, or replay with the same operation key while the provider guarantees deduplication. If the courier actually created a booking, include its cancellation in the compensation plan.
- **Refund went through, but the worker died.** Checkout finds `refund` pending in the saga log. Look up the existing refund, or retry `ord_2048:refund` under the provider’s idempotency contract. Save its outcome before issuing the release. A durable `COMPENSATING` state supports backoff, retry, and escalation. [Stripe API on idempotent requests](https://docs.stripe.com/api/idempotent_requests)
- **The hold expires while payment is unresolved.** The expiry worker releases only genuinely unpaid `HELD` rows. A bounded `PAYMENT_PENDING` window moves unknown payments into reconciliation. If checkout has expired and the item has been released, a late charge is refunded and shipping is skipped. Use conditional state transitions so neither the payment worker nor the expiry worker can finalize the same hold twice.

### Where the design choices matter

- The checkout key identifies the shopper’s request. `ord_2048:charge` and `ord_2048:refund` identify two distinct operations on the same order. Each retry of an operation uses its original key and payload. Retain your own results and references long enough to reconcile beyond a provider’s key retention window.
- If the provider supports authorizing then capturing, a production flow can authorize first and capture at a later business step. This lesson uses a successful charge followed by a refund because the prompt starts with money already charged.
- Once the item has been handed to a courier or a receipt has been sent, use a domain action such as a return or correction notice. Keep the audit history and distinguish automated recovery from cases that need support.

[Original lesson reference supplied with the prompt](https://www.devmaxx.dev/articles/sagas-and-checkout) · [Stripe on designing retry-safe APIs](https://stripe.com/in/blog/idempotency)

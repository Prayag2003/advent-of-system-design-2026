# Day 9 · Ticket Sale System Design

[Interactive roadmap](roadmap/index.html) · [Box-office slides](slides/index.html) · [Interview practice](02_INTERVIEW_QA.md) · [Worked answers](03_solution.md) · [Checkpoint clips](media/README.md) · [Editable project](video-projects/box-office/README.md)

## 1. Problem

Tickets for the biggest stadium tour of the year go on sale **online at 10:00**. Last year the site sold some seats twice before it fell over. This year, each numbered seat has one inventory row, fans can hold a seat while they pay, and the website has to stay available through the opening rush.

Follow Seat A12. Maya and Ravi both see it available and request it from different checkout servers. The database must choose a single winner. If Maya leaves or her payment arrives too late, Ravi should be able to claim the released seat.

## 2. Requirements

### Functional requirements

- Let fans join a waiting room, retain their place across refreshes, and enter checkout when admitted.
- Show seat availability and let an admitted fan hold one numbered seat for 10 minutes.
- Make abandoned holds claimable as soon as they expire.
- Complete payment and confirm the sale only for the current, unexpired hold. Handle retries and late payment results.

### Non-functional requirements

- **Inventory correctness.** Zero double bookings. The authoritative seat row can have at most one successful sale.
- **Availability during the rush.** Keep the sale site and waiting room responsive at the estimated opening-minute average of **≈333,333 incoming requests/s**. Load-test bursts above that average.
- **Predictable admission.** Admit fans in arrival order at checkout’s measured pace. The worked example yields **500 fans/s before headroom**, assuming checkout handles 3,000 requests/s and each admitted fan generates six checkout requests. Use load tests to set the actual rate.
- **Recoverability.** Resolve retries and delayed callbacks to the same order outcome, with **zero duplicate charges or tickets**.

The lesson deals with one seat per order. Group bookings, cancellations after sale, and resale are outside this design.

## 3. Back of the envelope

**Given:**

- Fans online at 10:00 · **2,000,000 fans**
- Requests per fan in the first minute · **10 requests/fan**
- First-minute window · **60 seconds**
- Seat hold · **10 minutes (600 seconds)**

| Measure | Calculation | Result |
| --- | --- | ---: |
| Opening-minute requests | 2,000,000 fans × 10 requests/fan | 20,000,000 requests |
| Average arrival rate in that minute | 20,000,000 requests ÷ 60 seconds | **≈333,333 requests/s** |

This is an average across the opening minute. Individual seconds can run higher. The input includes site requests. The request mix and fraction that reach checkout are unspecified.

**Admission example.** If load tests show checkout can safely serve 3,000 requests/s and an admitted fan generates six checkout requests on average, 3,000 ÷ 6 gives an initial estimate of 500 fans/s before further headroom. Measure burstiness and in-flight work, include retries and payment completion traffic, then tune admission. The exercise’s 10 requests/fan belong to the opening-minute estimate. Seat count and actual checkout throughput are unspecified, so the prompt cannot give a sellout time or queue wait.

## 4. High-level design

~~~mermaid
flowchart LR
  F[Fans visit the website at 10:00] --> S[Sale site at the edge]
  S --> W[Waiting room]
  W -->|Signed admission pass| C[Checkout]
  C -.->|Optional claim filter| R[(Redis)]
  C -->|Conditional writes| D[(Seats, one row per seat)]
  C <-->|Payment attempt and verified result| P[Payment provider]
  C <--> O[(Orders and payment attempts)]
~~~

| Component | Responsibility |
| --- | --- |
| Sale site | Serve static pages and indicative seat maps at the edge. Send fans to the waiting room before checkout. |
| Waiting room | Assign a stable position per sale session. Admit the front of the queue at a controlled rate and issue a signed, short-lived pass scoped to the sale and session. |
| Checkout | Validate admission on new checkout entry and hold requests. Apply session limits, own the order workflow, and protect capacity for existing holds and verified payment callbacks. |
| Redis, optional | Reject many concurrent attempts early with a short-lived key per event and seat. |
| Seat database | Store one row per `(event_id, seat_id)`. Serialize competing writes on that row and return the result of each conditional change. |
| Orders and payments | Persist the hold ID, order ID, payment attempt and outcome. Reuse stable keys for retries and reconcile ambiguous provider outcomes. Keep orders and inventory in the same transactional store for finalization. |

Model the waiting room as a separate service and keep its status reads away from inventory. Persist each session’s place and issue a signed queue ticket. Make joining idempotent and have clients poll with a server-directed interval and jitter. Admission passes expire, are bound to the session, and can be redeemed idempotently. Enforce admission at checkout so direct requests cannot bypass the queue. Give existing checkouts enough time to finish their holds.

## 5. API and data model

| Endpoint | Result |
| --- | --- |
| `POST /events/{eventId}/queue` | Return an existing or new queue ticket for the sale session. |
| `GET /events/{eventId}/queue/status` | Return waiting status and poll interval, or an admission pass. |
| `POST /events/{eventId}/seats/{seatId}/hold` | Require admission and an idempotency key. Return the hold ID and expiry after commit, or `409 Conflict` if the seat is unavailable. |
| `POST /orders/{orderId}/payment` | Start or resume the order’s payment attempt using the current hold. |
| `POST /payments/webhook` | Verify the provider signature, resolve the matching attempt, and process the result idempotently. |
| `GET /orders/{orderId}` | Return the owner’s order state, including pending or confirmed. |

- `Seat(event_id, seat_id, state, hold_id, held_by, held_until, order_id)` with primary key `(event_id, seat_id)`. States are `open`, `held`, `pending_capture`, and `sold`.
- `Order(order_id, event_id, seat_id, buyer_id, hold_id, status)` and `PaymentAttempt(attempt_id, order_id, provider_payment_id, amount, currency, status)`. Give each provider payment ID a unique mapping and store idempotency results with the mutation they represent.
- A fresh hold gets a unique ID even when the same fan reacquires the same seat. This keeps callbacks for an older attempt from claiming a new hold.

### Atomic seat hold

This PostgreSQL example changes one seat only if it is open or if the current hold has expired. A sold seat and a seat awaiting payment capture are outside the predicate.

~~~sql
UPDATE seats
SET state = 'held',
    hold_id = :hold_id,
    held_by = :fan_id,
    held_until = clock_timestamp() + INTERVAL '10 minutes'
WHERE event_id = :event_id
  AND seat_id = :seat_id
  AND (
    state = 'open'
    OR (state = 'held' AND held_until <= clock_timestamp())
  )
RETURNING hold_id, held_until;
~~~

One committed row grants the hold. Zero rows means the seat was unavailable. At PostgreSQL’s Read Committed isolation level, a concurrent updater waits for the first writer and reevaluates its predicate against the updated row after that writer commits. Keep the transaction short and persist the idempotency result with the hold. Start payment after the transaction commits. [PostgreSQL transaction isolation](https://www.postgresql.org/docs/18/transaction-iso.html#XACT-READ-COMMITTED)

![Maya’s update changes one row and holds A12. Ravi’s update changes zero rows.](assets/seat-race.jpg)

### Redis as a first check for competing holds

Use a single Redis command to acquire a temporary claim before running the database update. The key identifies one seat at one event. The value is a unique hold token.

~~~redis
SET seat:hold:tour-1:A12 hold-maya-7f2 NX EX 600
~~~

- **`NX`** creates the key only if it is absent. Two competing commands against the same Redis primary can get at most one `OK` while that key remains present. A nil result means a claim already exists.
- **`EX 600`** sets a 600-second TTL in the same command. Redis starts this clock when it sets the key. The database sets its own deadline and remains the authority on when a committed hold expires.
- **After `OK`**, run the conditional SQL update. Only its committed result grants the hold. If Redis loses the key during failover, its TTL expires, or a timeout makes its result uncertain, the database still serializes claims. During a Redis outage, the guarded SQL path can run under the same admission limits if the database has capacity.

[Redis SET command](https://redis.io/docs/latest/commands/set/) · [Redis lock ownership and failover](https://redis.io/docs/latest/develop/clients/patterns/distributed-locks/)

If the SQL claim fails or the database confirms a cancellation, remove the Redis key only when it still carries that token. This comparison and deletion run atomically. A stalled request for Maya cannot delete a key Ravi acquired after her lease expired.

~~~redis
EVAL "if redis.call('GET', KEYS[1]) == ARGV[1] then return redis.call('DEL', KEYS[1]) else return 0 end" 1 seat:hold:tour-1:A12 hold-maya-7f2
~~~

On a lost SQL response, resolve the original idempotency key before deciding whether to release the Redis claim. A payment callback uses the durable hold ID and order state even when the Redis key is gone. [Redis lock release pattern](https://redis.io/docs/latest/develop/clients/patterns/distributed-locks/)

## 6. Request paths

### Happy path · Maya buys A12

1. Maya joins the waiting room. When the gate has capacity and her turn arrives, she receives a signed admission pass.
2. Checkout validates her pass and conditionally holds A12. The row now carries Maya’s unique hold ID and its deadline.
3. Maya submits payment. The provider authorizes it and the server verifies the result against the correct order, payment attempt, amount, and currency.
4. In a short database transaction, checkout locks the seat row and checks that the state is `held`, the hold ID and owner match, and the deadline is still in the future using database time sampled after acquiring the lock. If all checks pass, it sets `pending_capture` and records a durable capture task for the order in the same transaction.
5. A worker captures the payment with a stable idempotency key. Once capture is confirmed, checkout commits `sold` and the confirmed order together. The ticket becomes available after that commit.

This flow assumes an eligible payment method with separate authorization and capture. A simpler exercise flow may receive a captured payment before the final seat check. If that check loses, the completed charge needs a refund. In either flow, the seat database decides ownership. [Example of separate authorization and capture](https://docs.stripe.com/payments/place-a-hold-on-a-payment-method)

### Expired hold · Ravi takes over

1. Maya holds A12 at **10:02**. Its deadline is **10:12**.
2. At **10:12** or later, Ravi’s conditional update can replace the expired hold with a different hold ID. The expired hold becomes claimable even if its fields still exist in the row.
3. At **10:13**, Maya’s authorization result arrives. Finalization rejects it because her hold is expired or has been replaced. Void the authorization. If funds were already captured, refund idempotently. Ravi’s hold stays intact.
4. A duplicate callback for a confirmed order returns the recorded outcome. A callback for an older attempt cannot confirm a later hold. [Handling duplicate provider events](https://docs.stripe.com/webhooks#handle-duplicate-events)

## 7. Failure handling and trade-offs

| Situation | Handling |
| --- | --- |
| Two servers see A12 as open | Both can show the same snapshot. The database writes one committed hold. The other fan gets a conflict and can pick another seat. |
| Checkout or the database slows | Reduce or pause admissions and preserve capacity for in-flight checkouts. Keep serving the waiting-room page and give fans updated status. |
| A response is lost after a hold or payment succeeds | Use the original idempotency key to read or resume the durable result. Reject a reused key with different request parameters. |
| A read replica or cache is stale | Use it for display. Decide holds and sales on the authoritative writer. During failover, fence the old writer and preserve acknowledged commits before resuming sales. |
| The service crashes after capture | Recover the persisted attempt and reconcile with the provider. Keep the seat reserved for that order while capture is uncertain. Finalize after confirmed capture. Release only after confirmed failure or cancellation with no charge. |
| Demand outlasts available inventory | Slow or stop admissions when inventory is exhausted. If some seats are still held, show that availability may reopen. |

Use a waiting room for paced admission and stable queue order. A CDN helps serve the waiting room and read-only data. Rate limits still help with abuse and excessive polling. Prewarmed capacity and autoscaling can help sustain traffic after the first burst.

Track queue age, join and poll rates, admission rate, active checkout sessions, database latency and lock waits, hold conflicts and expirations, and orders stuck in payment reconciliation.

## 8. Follow-up topics

| Follow-up | Design choice |
| --- | --- |
| Seat-map freshness | Cache the venue layout at the edge. Serve short-lived availability snapshots by section and batch updates to avoid one poll per fan per seat. If a snapshot is stale, return a conflict on the guarded hold and refresh that section. |
| Bot resistance and queue fairness | Bind one queue ticket and admission pass to the sale session. Enforce purchase limits per eligible buyer or account, with IP-based limits as a secondary signal. Decide how to order pre-opening arrivals and give reconnecting fans a way to resume their position. |
| Multi-seat bookings | If the product offers them, acquire row locks in a consistent seat order and validate all seats before committing one transaction. Roll back the entire hold if any seat is unavailable. Keep the external payment call outside the transaction. [PostgreSQL locking and deadlocks](https://www.postgresql.org/docs/18/explicit-locking.html#LOCKING-DEADLOCKS) |
| One hot event | Partition independent events by event ID. If one event still exceeds a single inventory writer’s capacity, measure per-section contention and consider section-level routing. Keep each seat under one write authority and account for the cost of cross-section group holds. |

## 9. Design assumptions to confirm

- How many seats and events are live at once?
- What checkout request mix, concurrency, and payment latency does load testing show?
- How should pre-opening arrivals be ordered, and what queue policy applies to reconnects?
- Which payment methods permit separate authorization and capture?

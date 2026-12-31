# Day 30 · Design review

[Interview practice](02_INTERVIEW_QA.md) · [Worked answers](03_solution.md)

## 1. Problem

A design can look healthy at the box-and-arrow level and still fail at one narrow point: a single Redis node logs everyone out, a retry transfers money twice, or a date-based shard key sends every write to one machine. A design review should find the weakest assumption in each request path and connect it to a concrete failure.

This lesson reviews eight small systems. They are independent examples, not components of one deployed product. The shared task is to identify where availability, correctness, throughput, or latency breaks down, then choose the smallest design change that addresses the cause.

## 2. Requirements

### Functional requirements

- Identify the specific bottleneck or correctness gap in each described design.
- Explain the failure with a request, state transition, or capacity calculation.
- Choose a remedy that preserves the intended behavior: retries must not repeat a transfer, a coupon must be consumed once, and committed orders must reach downstream consumers.
- Distinguish the quiz's best answer from useful caveats that depend on product requirements.

### Non-functional goals

- **Availability:** avoid a single unreplicated node for state needed by every user.
- **Correctness:** make money movement, coupon consumption, and event publication recoverable and safe under retries or concurrency.
- **Capacity:** spread concurrent writes across shards; do not confuse total fleet capacity with capacity of the busiest shard.
- **Latency and isolation:** keep noncritical email delivery out of checkout and avoid retry policies that multiply load during an outage.
- **Freshness:** use authoritative current data for decisions that affect the amount charged.

These are review goals, not numerical service-level objectives. The prompts do not specify latency budgets, recovery targets, replication lag, or downstream capacity.

## 3. Back of the envelope

**Given:**

- Login service: **6** app servers, a managed load balancer across **3** zones, and **1** Redis node for sessions.
- Analytics ingestion: **50,000 writes/second**, **16** shards, and **10,000 writes/second/shard**.
- Retry chain: **4** service hops, each making up to **3 attempts** (the initial call plus **2** retries).
- Product-price cache: **1-hour TTL**; prices change a few times a day.

| Check | Calculation | Result |
| --- | --- | --- |
| Nominal aggregate shard capacity | 16 shards × 10,000 writes/second | **160,000 writes/second** |
| Uniform average shard load | 50,000 writes/second ÷ 16 shards | **3,125 writes/second/shard** |
| Load on the date-keyed shard | All of today's 50,000 writes share today's key | **50,000 writes/second**, or **5×** its stated capacity |
| Database attempts after retry amplification | 3 attempts per hop × 3 attempts per hop × 3 attempts per hop × 3 attempts per hop | **81 attempts** per original request |

The shard average is only a comparison: the date key prevents the system from achieving it. A hash of a high-cardinality identifier could approach a uniform spread, but actual skew and query patterns must be measured. No capacity numbers are given for the login service, transfer service, or database in the retry-chain question.

## 4. High-level design: a review map

The diagram groups failure classes and their remedies. It is a review checklist, not one request topology.

```mermaid
flowchart LR
  R[Review the full request and state path] --> A[Availability]
  R --> C[Correctness under retry or concurrency]
  R --> K[Capacity distribution]
  R --> L[Latency and dependency isolation]
  R --> D[Durable cross-system delivery]

  A --> A1[Replicate session state and fail over]
  C --> C1[Idempotency key for transfer retries]
  C --> C2[Conditional atomic coupon update]
  K --> K1[Distribute writes across shard keys]
  L --> L1[Use authoritative checkout price]
  L --> L2[Queue email outside checkout]
  L --> L3[Retry in one layer with backoff and jitter]
  D --> D1[Commit event to outbox with order]
  D1 --> D2[Relay to Kafka; consumer deduplicates]
```

### A practical review sequence

1. Trace one request from client through every service to the database or external provider.
2. Find state that exists in only one place, or an operation split across a read and a later write.
3. Ask what a timeout means: did the operation fail, succeed with a lost reply, or remain unknown?
4. Calculate load at the busiest partition or dependency, not just total fleet capacity.
5. Mark synchronous external calls and retry loops. Work out how many attempts reach the deepest dependency.
6. For every pair of writes across systems, ask what happens if the process stops between them.
7. State what the proposed fix guarantees and what it does not.

## 5. Interfaces and data patterns

These are illustrative shapes for the fixes, not APIs required by the prompts.

### Idempotent money movement

```http
POST /transfers
Idempotency-Key: tr_8b1...
Content-Type: application/json

{"from_account":"acct_1","to_account":"acct_2","amount_minor":2500}
```

Persist the key, request identity, and completed result atomically with the transfer record. A repeated key with the same request returns the stored result; a reused key with a different request is rejected. Retain the record for at least the supported retry window.

### Atomic coupon consumption

```sql
UPDATE coupons
SET used = TRUE
WHERE code = :code
  AND used = FALSE;
```

Apply the discount only if exactly one row changed. If consuming the coupon and creating the order must succeed or fail together, include both in one database transaction.

### Transactional outbox

```text
orders(order_id, ...)
outbox(event_id, aggregate_id, event_type, payload, published_at)
```

Write the order and its `OrderPlaced` outbox row in one database transaction. A relay publishes pending rows and records progress; the shipping consumer deduplicates by stable `event_id`.

## 6. Request paths and trade-offs

### Retry-safe transfer

The client creates one random idempotency key for a logical transfer and reuses it for each attempt. The server claims the key and records the transfer outcome once. If the response is lost, a retry returns that outcome rather than moving the money again. A timeout by itself cannot establish whether the original request committed.

![The first transfer commits but the reply is lost. A retry with the same key returns the saved result.](assets/transfer-retry.png)

### Concurrent single-use coupon

Two checkouts can both read `used = false` before either writes. A conditional update serializes the decision at the database: only the request that changes the row applies the coupon. If the order fails after the update, transaction boundaries determine whether the coupon is restored or remains consumed; choose this behavior explicitly.

### Retry amplification

If every service retries its downstream call independently, each attempt from one layer invokes the complete retry behavior below it. With four retrying hops and three attempts at each hop, the database can receive `3⁴ = 81` attempts for one original request. Put retry ownership in one layer where possible, use exponential backoff with jitter, and bound attempts and total deadline. Retries should be safe for the operation being retried.

![Four layers making three attempts each can turn one request into 81 database calls.](assets/nested-retries.png)

### Async work and durable events

Queue email so checkout can return without waiting on the provider. For order events, write the event to an outbox in the same transaction as the order, then publish asynchronously. The outbox prevents the commit/publish gap; it does not by itself provide exactly-once delivery, so downstream processing must tolerate duplicates.

### Availability, freshness, and shard distribution

- A shared session store lets any app server read the session, but a single Redis node is still a failure point. Add a replica with automatic failover or use a suitably replicated shared store.
- Keep cache reads for product pages if appropriate; checkout should validate against authoritative current price or a versioned quote to prevent charging a stale value.
- A date-only shard key concentrates writes for the active date. Hashing a device ID or another high-cardinality key spreads concurrent writes, at the cost of making some date-range queries less direct.

## 7. Failure cases and review caveats

| Risk | Failure to ask about | Mitigation and boundary |
| --- | --- | --- |
| Single Redis node | What happens to all sessions when it fails? | Replication and automatic failover reduce the outage; they do not guarantee zero interruption or zero data loss without suitable replication semantics. |
| Transfer timeout | Did the server commit before the reply was lost? | Idempotency returns the stored result for the same logical operation. |
| Stale cached price | Can a display cache become the price charged? | Read or validate current authoritative price at checkout; define what happens when it changed after the customer viewed it. |
| Hot shard | Does one key value dominate current writes? | Choose a higher-cardinality distribution key; assess skew and query costs. |
| Nested retries | Can a failure multiply work at every hop? | Centralize retry policy, add backoff/jitter, and use a deadline and retry budget. |
| Coupon race | Can two requests both observe unused state? | Conditional atomic update; couple to order creation when required. |
| Email dependency | Does checkout wait for an unrelated provider? | Enqueue and send asynchronously; define how send failures are retried. |
| Order/publish gap | Can the process crash after the order commits but before Kafka gets the event? | Transactional outbox plus an idempotent consumer. |

A distributed lease helps ensure only one worker owns a scheduled job at a time, but lease expiry can overlap a slow or paused worker. Protect the actual side effect with an idempotency key or fencing mechanism when duplicate sends matter.

## 8. References

- [Transactional outbox pattern](https://microservices.io/patterns/data/transactional-outbox.html)
- [PostgreSQL transaction isolation](https://www.postgresql.org/docs/current/transaction-iso.html)
- [Design review checklist](https://www.devmaxx.dev/articles/design-review-checklist)
- [DynamoDB partition key design](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/bp-partition-key-design.html)

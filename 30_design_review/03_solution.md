# Day 30 · Design review worked answers

[Design notes](01_README.md) · [Interview practice](02_INTERVIEW_QA.md)

## Q1. Which part is the weak point?

**A. The single Redis node holding the sessions.** The load balancer spans three zones, six app servers can lose one and continue, and Postgres has a standby that takes over. Redis has no second node, so its failure removes every session at once and can trigger a login surge when users return.

Give Redis a replica that can take over automatically, or use a shared session store with appropriate replication and failover. Automatic failover can still cause a brief interruption or lose recent writes depending on replication and promotion guarantees.

- **B** is not the stated weakest point: Postgres has a standby that takes over, though failover may cause a short interruption.
- **C** mistakes a managed, multi-zone service for one underlying machine.
- **D** leaves five app servers after one fails; no capacity limit is stated.

## Q2. What is the flaw in retrying `POST /transfers`?

**C. A slow first attempt can succeed, then the retry transfers the money again.** The client cannot distinguish a failed operation from a committed operation whose response was delayed or lost.

Generate one idempotency key per logical transfer and send that same key on all attempts. The server stores the result with the operation and returns the original result for a repeated key. It must reject reusing the key for a different request.

- **A** is a possible usability concern, but the more serious flaw is a duplicate transfer.
- **B** is false: the app explicitly retries, regardless of whether the network does.
- **D** is not the main risk; the scenario's retry count is bounded, while the duplicate financial action is incorrect.

## Q3. What is the flaw in using the page cache's price at checkout?

**C. Checkout can charge an old price for up to the cache's one-hour TTL.** A price update does not necessarily invalidate a cached value, so the shopper may be charged an obsolete amount.

Keep the cache for product-page display if useful. At checkout, read the authoritative current price or validate a versioned quote and clearly handle a changed price.

- **A**: individual prices are small; no memory pressure is specified.
- **B**: entries generally expire based on when they were cached, not all at one instant. A stampede is a separate performance risk, not the stale charge itself.
- **D**: cache reads are intended to speed product pages; that is not the correctness flaw.

## Q4. What is the flaw in using the event date as the shard key?

**B. All writes for today land on one shard while the other 15 are mostly idle.** The cluster's nominal capacity is `16 × 10,000 = 160,000 writes/second`, enough in aggregate, but the active shard receives 50,000 writes/second—five times its 10,000-write limit.

If writes were evenly distributed, the average would be `50,000 ÷ 16 = 3,125 writes/second/shard`. A hash of device ID or another high-cardinality key can spread writes toward that average, subject to real-world skew. The trade-off is that a date query may need a secondary index or reads across partitions.

- **A**: whether a date is represented as text or a number is not the cause.
- **C**: the aggregate stated capacity is 160,000 writes/second.
- **D**: putting one day's rows together can make a single-day read convenient; it is the write concentration that fails here.

## Q5. How many database attempts reach the database for one user request?

**81 attempts.** Each of the four hops tries its downstream call three times: the first attempt plus two retries. Retries below a retrying service run again for each upstream attempt:

```text
3 × 3 × 3 × 3 = 3⁴ = 81 database attempts
```

This is the worst-case amplification described, assuming each layer retries all downstream failures. Let one layer own retries, use exponential backoff with jitter, and cap attempts and total time. During an outage, immediate retries make recovery harder.

## Q6. What is the flaw in the single-use coupon flow?

**A. Two checkouts can both read `used = false` and both apply the discount.** The read and later write are separate operations, so concurrent requests can pass the check before either marks the coupon used.

Make the decision atomic:

```sql
UPDATE coupons
SET used = TRUE
WHERE code = :code
  AND used = FALSE;
```

Apply the discount only if one row changed. If coupon consumption and order creation must commit together, perform them in one transaction.

- **B**: caching adds a potentially stale copy and does not close the concurrency gap.
- **C**: a timestamp can help auditing, but does not make check-and-use atomic.
- **D**: the issue is correctness under concurrency, not the latency of an indexed read and write.

## Q7. Match each design to the fix it needs

| Design | Match | Fix |
| --- | --- | --- |
| A cron job on one server sends every invoice at 2 AM | **P1** | Run it on several workers that take a lease, so one worker owns the scheduled run. |
| Sessions live in each app server's memory | **P2** | Move them to a shared store any server can read. |
| Checkout waits for the email provider to answer | **P3** | Put the email on a queue and send it after checkout returns. |
| A page loads 100 items, then asks for each price one at a time | **P4** | Fetch all the prices in one query. |

A lease reduces duplicate ownership, but an expired lease can overlap a slow worker. Make invoice sending idempotent or use fencing if duplicate sends would be harmful; a lease alone is not a universal exactly-once guarantee.

## Q8. What is the flaw in committing the order and then publishing to Kafka?

**D. A crash between the database commit and Kafka publish can leave a committed order with no event.** Shipping never hears about the order, and there is no durable retry record.

Write the order and an `OrderPlaced` row to an outbox table in the same database transaction. A relay publishes pending rows to Kafka and retries failures. Since the relay can publish the same event more than once, shipping deduplicates by a stable event ID.

- **A**: Kafka retention is configurable; it is not the commit/publish gap.
- **B**: Kafka preserves order within a partition. Keying events by order ID keeps one order's events together.
- **C**: the important failure is losing the event, not the small latency of publishing.

## References

- [Transactional outbox pattern](https://microservices.io/patterns/data/transactional-outbox.html)
- [PostgreSQL transaction isolation](https://www.postgresql.org/docs/current/transaction-iso.html)
- [Design review checklist](https://www.devmaxx.dev/articles/design-review-checklist)
- [DynamoDB partition key design](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/bp-partition-key-design.html)

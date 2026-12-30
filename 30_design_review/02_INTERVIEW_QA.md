# Day 30 · Design review interview practice

[Design notes](01_README.md) · [Worked answers](03_solution.md)

## 1. What is the difference between a single point of access and a single point of failure?

A load balancer can be the route every request uses without being one machine. Check whether the managed service spans failure domains and what health checks and failover do. A lone Redis node is a single point of failure because the session state has no second copy to take over.

## 2. Why isn't retrying a timed-out transfer automatically safe?

A timeout only tells the client it did not receive a response in time. The server may already have committed the transfer. The client should reuse one idempotency key for every retry of that logical transfer, and the server should return the first stored result.

## 3. Should checkout use a cache for price reads?

Not as the final authority for the amount charged when the cache can be stale. Checkout can read the current database price or validate a versioned quote. A page cache can still improve browsing; the decision changes if the product explicitly guarantees a time-limited price quote.

## 4. How can a shard key be both correct and useful?

It must spread concurrent writes while supporting the important reads. A date key helps fetch one day's data but can funnel every current write to one shard. A hash of a high-cardinality identifier spreads writes, but may require a secondary index or fan-out for date-based reporting.

## 5. How do you estimate retry amplification?

Trace one attempt at each layer and multiply the maximum number of attempts at every independently retrying hop. Four layers with three attempts each can call the database 81 times. A retry budget, deadline, backoff, and one clear retry owner limit the blast radius.

## 6. Why is a conditional update safer than read-then-write for a coupon?

The database tests and changes `used` as one atomic operation. Concurrent checkouts cannot both change the same unused row successfully. The caller applies the discount only when exactly one row was updated.

## 7. Is a lease enough to guarantee that a scheduled email is sent exactly once?

No. A lease coordinates active ownership, but a worker can pause, the lease can expire, and another worker can start while the first is still running. Use idempotency or fencing at the side effect boundary, and accept that an external email provider may not support exactly-once delivery.

## 8. What does a transactional outbox guarantee, and what does it not?

It commits the business record and the event-to-publish together, so a crash cannot leave a committed order with no durable event record. The relay can publish more than once, so consumers still need stable event IDs and deduplication.


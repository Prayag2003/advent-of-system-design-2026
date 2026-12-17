# Day 17 · Database Sharding Interview Practice

[Design notes](01_README.md) · [Worked answers](03_solution.md) · [Interactive lesson](dist/database-sharding/index.html)

Try answering each question aloud before reading the response. The first seven correspond to the worked exercise; the remaining questions explore design choices and operational edge cases.

## 1. Why can month-based sharding overload one database?

**Answer.** If the shard key is the order month, every new order in the current month maps to the same range or shard. That owner can hit its write limit while older shards sit mostly idle.

- The strategy still helps a historical date-range query because nearby months are colocated.
- A customer-led or hashed key may distribute current writes if customers have enough independent traffic.
- If month-local range scans are essential, distribute the current month into subranges/buckets or accept fan-out for some queries.
- The right choice changes with the dominant reads, write skew, and retention policy.

## 2. What shard key would you use for chat messages?

**Answer.** Start with `conversation_id`, because the common request already supplies it and usually asks for the latest messages in one conversation.

- Hash the conversation ID to a stable position, route to its owner, and query a local `(conversation_id, created_at, message_id)` index.
- This keeps a conversation’s normal read local and spreads independent conversations.
- It does not spread a single celebrity conversation’s writes. For extreme conversations, consider time buckets or another partitioning layer, knowing that reads can touch multiple buckets.
- Reconsider the key if cross-conversation analytics or writes by user become the dominant access pattern.

## 3. Why use consistent hashing rather than `hash(key) % N`?

**Answer.** Consistent hashing minimizes the expected ownership changes when the set of shards changes. Modulo routing changes the divisor for every key, so most keys are reassigned.

- With ten to eleven balanced owners, a new owner takes roughly one eleventh of keyspace.
- Virtual nodes give each physical shard multiple ring positions and usually improve balance.
- Consistent hashing still requires copying the affected rows and changing routing safely.
- It does not solve a hot individual key or guarantee perfectly equal bytes, traffic, or storage.

## 4. What moves when 500 million rows are rebalanced from 10 shards to 11?

**Answer.** On a balanced consistent-hash ring, expect the new shard to own about `1/11`, or **45.45 million rows**. With plain modulo changing from 10 to 11, expect about `10/11`, or **454.55 million rows**, to change owner.

- These are expected values, not guarantees; real key sizes and traffic are uneven.
- Keep old token assignments stable when estimating consistent-hash movement.
- Row count alone does not predict migration duration; row size, log volume, network, throttling, and live traffic matter.
- Use a measured copy rate and headroom to plan the actual operation.

## 5. Does adding a shard fix a hot celebrity counter?

**Answer.** Not if all increments still use the same shard key. That one key still has one owner.

- Split the counter into multiple independently routed buckets; eight equal buckets turn 40,000 writes/s into about 5,000 writes/s each.
- Assign each logical operation to a stable bucket and deduplicate retries.
- Place buckets on distinct physical shards deliberately; logical buckets can otherwise collide.
- Reads now aggregate the buckets. Define whether a slightly stale total is acceptable or whether an exact snapshot is required.

## 6. What does scatter-gather do to request latency?

**Answer.** The router sends local work to relevant shards in parallel and combines replies, but if every reply is required, the slowest shard determines the completion time.

- For ten independent shards each slow 1% of the time, the chance at least one is slow is `1 − 0.99^10 ≈ 9.56%`.
- Router work, queueing, network, and result merging add latency beyond the shard response.
- Bound fan-out, response size, concurrency, and deadline.
- Partial results help only when the API clearly marks them incomplete; otherwise consider an index or precomputed aggregate.

## 7. How do you move data while requests continue?

**Answer.** Establish a snapshot and durable change stream, backfill to the destination, replay changes, verify at a common watermark, fence the source at cutover, then publish the new owner and epoch.

- Capture deletes as tombstones and prevent stale snapshot rows from overwriting newer changes.
- Keep one authoritative writer; do not make uncoordinated dual writes to both databases.
- Keep the old copy during a rollback window. Preserve target-side writes through reverse replication/replay if rollback is required.
- Database snapshot/log semantics determine the exact implementation.

## 8. How do you keep stale routers from writing to the previous shard?

**Answer.** Version ownership entries with monotonically increasing epochs and have the write path enforce the current epoch/fencing token.

- The old owner rejects a write carrying a stale epoch after cutover.
- The router refreshes its cached map and retries with the same idempotency/operation ID.
- A map update alone is insufficient if an old owner can still accept writes.
- The fencing mechanism must be enforced at the authoritative write boundary, not only in application cache logic.

## 9. What should the system do when one shard is slow during a global query?

**Answer.** Apply a deadline and follow the API’s explicit completeness contract: either fail the query or return a clearly marked partial result.

- Do not silently interpret a missing shard as zero.
- Limit concurrent fan-out so broad queries cannot overwhelm the cluster.
- A common global query may justify a materialized aggregate or a secondary index.
- Hedging can reduce tail latency for replicated reads, but it increases load and must respect consistency and capacity.

## 10. When is it safe to delete the old shard copy?

**Answer.** After the destination is authoritative, validation passes under production traffic, the rollback window has closed, and all required writes made after cutover are recoverable.

- If rolling back means returning to the old owner, replicate or replay destination-side writes first.
- Keep a defined cleanup and retention policy for backups and change logs.
- Deletion is a separate irreversible step; do not combine it with ownership publication.
- The appropriate waiting period depends on recovery objectives and observed failure rates.

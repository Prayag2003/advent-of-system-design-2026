# Day 17 · Database Sharding Worked Answers

[Design notes](01_README.md) · [Interview practice](02_INTERVIEW_QA.md) · [Interactive lesson](dist/database-sharding/index.html)

These answers follow the seven-question exercise in order. Where the source answer key supplies a multiple-choice letter, it is retained; the option text is summarized rather than reconstructed where the full choice list is not included in the lesson materials.

## 1. What happens when orders are sharded by month?

**C. The current month’s shard receives every new order.**

If the shard key is the order month, all orders created in the current month map to that month’s range. Its write load can reach the shard’s capacity while older month shards remain underused. A query for a historical week can still be efficient because the relevant rows are in one or a few month ranges.

This is a write-skew trade-off, not an automatic reason to reject range sharding. If current write throughput is more important than date-range locality, hash or customer-led placement may spread writes better. A time range that is too broad can then require fan-out.

## 2. Which shard key fits the common chat-message read?

**B. `conversation_id`.**

The normal request asks for the latest 50 messages in one conversation, so it already carries `conversation_id`. Use it as the shard key so those messages route to one owner. A local index such as `(conversation_id, created_at DESC, message_id DESC)` returns the requested page.

Message ID or sender ID is a weaker fit for this query: messages from the same conversation may be spread across shards. A leading timestamp can concentrate new inserts. Conversation ID distributes independent chats, but one unusually active chat can still be a hot key. If that skew is material, partition the conversation further (for example by time bucket) and accept the additional read/merge work. [Discord message storage](https://discord.com/blog/how-discord-stores-billions-of-messages)

## 3. How many rows move when adding shard 11?

For a balanced consistent-hash ring, the expected share for the new shard is `1/11`:

```text
500,000,000 rows ÷ 11 ≈ 45,454,545 rows
45,454,545 ÷ 500,000,000 ≈ 9.09%
```

**Expected consistent-hash movement: about 45.45 million rows, or 9.09%.**

With plain modulo routing, changing the shard count from 10 to 11 keeps only about `1/11` of keys on the same numbered owner under a uniform-hash assumption. The other `10/11` change owner:

```text
500,000,000 × 10/11 ≈ 454,545,455 rows
```

**Expected modulo movement: about 454.55 million rows, or 90.91%.** These estimates assume uniformly distributed keys and balanced ring ownership. Actual bytes and traffic can differ from row-count shares. Consistent hashing determines which ranges change ownership; it does not perform the data copy. [Amazon Dynamo paper](https://www.allthingsdistributed.com/files/amazon-dynamo-sosp2007.pdf)

## 4. How should the system scale a hot counter?

**A. Split it into eight sub-counters deliberately placed on distinct physical shards.**

For 40,000 increments/s and eight evenly loaded buckets:

```text
40,000 writes/s ÷ 8 = 5,000 writes/s per bucket
```

Each like should have a stable identity so a retry goes to the same bucket and can be deduplicated. Sum the eight bucket values to read the total. Ensure the buckets are placed on different physical shards; eight logical buckets are not useful if they all land on one owner.

This exchanges a single-key write bottleneck for read aggregation. Replicas and caches can help read load, but do not distribute primary writes for one unsplit key.

## 5. What is the chance a ten-shard fan-out hits a slow response?

Assume each shard independently has a 1% chance of taking 200 ms rather than 10 ms, and the query must wait for all ten:

```text
P(all ten are fast) = 0.99^10 ≈ 0.9044
P(at least one is slow) = 1 − 0.99^10 ≈ 0.0956
```

**About 9.56% of searches wait for at least one slow shard**, before adding router, network, and merge overhead. The approximation `10 × 1% = 10%` is close for this small probability but slightly overestimates the exact independent probability. Correlated shard slowdowns invalidate the independence assumption. [The Tail at Scale](https://research.google/pubs/the-tail-at-scale/)

## 6. In what order should a live migration proceed?

The supplied action order is **2 → 1 → 3 → 5 → 4**, with a controlled write handoff at cutover and old-copy deletion deferred until after verification/rollback.

The safe sequence represented by those actions is:

1. Establish a consistent snapshot position and durable change capture before copying.
2. Backfill the snapshot while the source continues to serve traffic.
3. Replay inserts, updates, and deletes that occurred after the snapshot; compare at a common watermark.
4. Fence source writes for the range, apply the final changes, verify the destination, and publish the destination owner with a new epoch.
5. Retain the source copy through the rollback window; delete it only after the new owner is validated and rollback is no longer needed.

The critical properties are more important than step labels: changes cannot fall between snapshot and log capture, stale backfill cannot overwrite newer writes, and the two shards must not both accept authoritative writes after ownership changes. Avoid independent dual writes because partial success leaves divergent owners. Use the database’s consistent snapshot and durable log positions when implementing this flow. [Notion’s sharding case study](https://www.notion.com/blog/sharding-postgres-at-notion)

## 7. Match each technique with its purpose

| Technique | Purpose | Important limitation |
| --- | --- | --- |
| **P1 · Virtual nodes** | Give each physical shard multiple positions on a hash ring to improve expected keyspace balance. | They do not fix a hot individual key or move data automatically. |
| **P2 · Key-to-shard lookup table** | Map a tenant/key to an explicitly chosen shard, enabling targeted reassignment. | The directory needs versioning, availability, safe cache invalidation, and migration coordination. |
| **P3 · Scatter-gather** | Query relevant shards in parallel and merge results when the shard key is unavailable. | The slowest required response sets the tail; bound fan-out and handle incomplete results explicitly. |
| **P4 · Range sharding** | Keep adjacent values together to serve a range scan such as a week of data. | Monotonic inserts can overload the newest range. |

The selection depends on the query and traffic distribution: range placement optimizes locality for spans, hash placement spreads distinct keys, directory routing provides operational control, and scatter-gather is a query execution pattern rather than a placement strategy.

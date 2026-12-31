# Day 17 · Database Sharding

[Interview questions](02_INTERVIEW_QA.md) · [Worked answers](03_solution.md) · [Interactive lesson](dist/database-sharding/index.html)

## 1. Problem

A database with 500 million messages has outgrown the largest machine available. Sharding splits the rows across multiple databases, with each database owning a different slice. The application must find the right owner for each request and keep serving traffic as capacity is added.

Use one chat request throughout the design: a user opens conversation `42` and asks for its latest 50 messages. A useful placement keeps that conversation’s messages together, so the common read can go to one shard. A request to count yesterday’s messages across every conversation is different: its time filter does not identify a shard, so it may require fan-out.

Sharding is horizontal partitioning across independent owners. It is not the same as replication: replicas hold copies of a shard’s data, while different shards own different rows.

## 2. Requirements

### Functional requirements

- Route a request with a shard key to the shard that owns its data.
- Keep the rows used by the common query together where practical; retrieve a conversation’s messages in time order.
- Support approved queries without the shard key using bounded scatter-gather or a separate index/aggregate.
- Add capacity and move selected rows while the service remains available.
- Preserve acknowledged writes and prevent stale routers or former owners from writing after ownership changes.

### Non-functional requirements

- **Scale:** the exercise starts with 500 million rows on 10 balanced shards. A shard can handle about 10,000 writes/s in the exercise.
- **Latency:** keep the common request to one shard. The exercise gives one shard a 10 ms usual reply and a 200 ms reply 1% of the time; it does not give a complete end-to-end latency objective.
- **Availability and correctness:** keep one authoritative writer for each range and avoid losing acknowledged changes during migration.
- **Headroom:** leave room for uneven traffic, shard failure, replication, and data movement. The exercise does not specify their capacity cost.

These are exercise inputs, not production SLOs. Row size, read/write mix, replication factor, growth rate, and acceptable migration duration are unspecified and would need to be measured or agreed.

## 3. Back of the envelope

**Given:**

- **500 million rows**
- **10 initially balanced shards**
- **10,000 writes/s per shard** as the exercise capacity
- **10 ms** usual response and **200 ms** response on **1%** of shard requests
- A 40,000 writes/s hot counter in the separate celebrity-key example

| Find | Calculation | Result |
| --- | --- | ---: |
| Mean rows per initial shard | 500 million ÷ 10 | **50 million rows/shard** |
| Ideal aggregate write capacity | 10 shards × 10,000 writes/s | **100,000 writes/s** before headroom |
| Expected rows owned by a balanced 11th shard | 500 million ÷ 11 | **≈45.45 million rows** |
| Expected rows moved by modulo 10 → modulo 11 | 500 million × 10/11 | **≈454.55 million rows** |
| Chance at least one of 10 shards has a slow reply | 1 − 0.99^10 | **≈9.56%** |
| Load per bucket for eight equal hot-counter buckets | 40,000 writes/s ÷ 8 | **≈5,000 writes/s/bucket** |

The move estimates assume uniformly distributed keys and, for consistent hashing, balanced ownership with stable existing tokens. The modulo estimate assumes uniform hashes. The fan-out probability assumes independent shard response times and that every response is required; correlated slowdowns and router/merge overhead change the result. The 100,000 writes/s figure is an ideal sum, not a safe provisioned limit.

## 4. High-level design

```mermaid
flowchart LR
    App[Application] -->|Query + shard key| Router[Shard-aware router]
    Router -->|Resolve key| Map[(Versioned ownership map)]
    Map -->|Range → owner + epoch| Router
    Router -->|Single-shard read/write| S1[(Shard 1)]
    Router --> S2[(Shard 2)]
    Router --> S3[(Shard 3)]
    S1 -. replica of same slice .-> R1[(Shard 1 replica)]
    Controller[Migration controller] -->|Copy + replay + verify| S3
    S1 -->|Snapshot + durable change stream| S3
    Controller -->|Publish new owner, increment epoch| Map
```

The diagram shows three example shards, not the exercise’s initial count of ten. Each shard owns a disjoint slice and may have replicas for failover or eligible read traffic. The ownership map is versioned; the router uses the shard key to resolve an owner and includes its epoch when issuing a write. The migration controller changes ownership only after the destination is ready and the old owner can be fenced.

### Component responsibilities

| Component | Responsibility |
| --- | --- |
| Application | Includes the shard key in normal requests and uses stable operation IDs on retryable writes. |
| Router | Extracts the key, hashes or looks up its range, forwards to the owner, and refreshes stale routing metadata. It bounds fan-out for supported keyless queries. |
| Ownership map | Maps token ranges or directory entries to an owner and epoch. It is replicated/cached, but updates have a clear authoritative version. |
| Shard | Owns and indexes its assigned rows. A shard’s replicas copy that same slice; they are not additional independent owners. |
| Migration controller | Coordinates snapshot, change capture, replay, validation, write fencing, route publication, rollback window, and eventual cleanup. |
| Query aggregator | Runs approved local queries in parallel, merges results, enforces deadlines, and reports partial results only if the API contract permits them. |

## 5. API and data model

The interface is illustrative; the exercise does not prescribe an application API.

```http
GET /conversations/42/messages?limit=50&before=msg_900
```

```text
Message(conversation_id, message_id, created_at, body)
Index: (conversation_id, created_at DESC, message_id DESC)
Route(token_range, owner_shard, epoch)
Move(token_range, source, destination, snapshot_position,
     replay_position, status, owner_epoch)
```

`conversation_id` is the shard key for this access pattern. A deterministic hash maps `42` to an example position, `41`; the ownership map resolves that position to shard 2. A local composite index can then return the latest messages without asking other shards. The same key must be included in writes so messages for one conversation are routed consistently.

The shard key should make the dominant query local, but it does not make every query local. It also does not guarantee balanced load: one exceptionally active conversation can still overload its owner. A compound key or time-bucketed layout can bound a very large conversation, but then a recent-message query may need more than one partition.

## 6. Request paths and trade-offs

### Read one conversation

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Application
    participant R as Router
    participant M as Ownership map
    participant S as Shard 2
    C->>A: Latest 50 messages for conversation 42
    A->>R: Query with conversation_id=42
    R->>R: Hash 42 → example position 41
    R->>M: Resolve position 41
    M-->>R: Shard 2, epoch 7
    R->>S: Indexed query, limit 50
    S-->>R: Ordered messages
    R-->>A: Result
    A-->>C: Messages
```

This is the desired hot path: one route lookup and one shard query. If the router discovers that its cached epoch is stale, it refreshes the map and retries safely. A write retry should carry an operation ID so a lost response does not create a second logical operation.

### Choose the placement strategy

| Strategy | Strength | Cost or failure mode |
| --- | --- | --- |
| Range sharding | Nearby values stay together; range scans can touch few shards. | Ordered or time-based inserts can concentrate on the newest range. |
| Hash sharding | Spreads distinct keys with high cardinality and makes equality routing predictable. | Range scans become fan-out; an individual hot key remains hot. |
| Consistent hashing | Adding a node changes ownership mainly in ranges around its tokens, rather than remapping almost every key. | Balance is probabilistic; token management, data movement, and hot keys still need operations. |
| Directory-based routing | An operator can move a large tenant or key to a chosen shard by changing its mapping. | The directory must be highly available, versioned, cached carefully, and updated consistently with migration. |

For chat, `conversation_id` is a sensible starting key because opening one conversation already supplies it. Range-by-month is useful for time scans but all new writes may land in the current month. Hashing distributes separate conversations, not writes within one exceptionally busy conversation.

### Modulo and consistent hashing

With modulo routing, `hash(key) % shard_count` changes for many keys when the shard count changes. For example, `41 % 3 = 2`, while `41 % 4 = 1`.

Consistent hashing places shard tokens and key hashes on a ring. A key belongs to the first token clockwise from its hash, wrapping at the end. In the illustrative ring, tokens A, B, and C sit at 15, 55, and 85. Position 41 belongs to B. Adding D at 48 makes position 41 belong to D, while position 68 still belongs to C. D takes only the interval between A and D from B. Virtual nodes give each physical shard multiple tokens to reduce imbalance in expected ownership.

![Adding token D at 48 moves position 41 from B to D. Position 68 stays with C.](assets/hash-ring.jpg)

Consistent hashing reduces the amount of ownership that changes; it does not move the rows by itself. A separate copy/replay/cutover process is needed to move the data safely.

### Query without a shard key

```mermaid
sequenceDiagram
    participant A as Application
    participant R as Router / aggregator
    participant S1 as Shard 1
    participant S2 as Shard 2
    participant S3 as Shard 3
    A->>R: Count messages from yesterday
    par Local query
        R->>S1: Count matching local rows
        S1-->>R: 12
    and Local query
        R->>S2: Count matching local rows
        S2-->>R: 18
    and Local query
        R->>S3: Count matching local rows
        S3-->>R: 10
    end
    R->>R: Sum 12 + 18 + 10
    R-->>A: 40
```

A query filtered only by time may match rows on every shard because placement is by conversation. Parallel scatter-gather reduces the sequential wait, but the result still waits for the slowest required shard. For a global top 50, each shard can return its local top 50 under the same filter/order and the aggregator can merge and trim; this is correct when each local result is ordered consistently and the candidate limit is sufficient for the requested global top K.

Bound concurrency, query scope, result size, and deadlines. A partial response is a product/API choice, not a transparent optimization: identify missing shards and mark the result incomplete if partial results are allowed. A separate index or precomputed aggregate can avoid repeated broad fan-out when the query is common.

### Split a hot key

Adding a shard does not divide the writes for one unsplit key. For a 40,000 writes/s celebrity counter, use eight independently addressable counter buckets placed across distinct physical shards. A stable like ID determines its bucket, so a retry targets the same bucket and can be deduplicated. A read sums the eight values.

The example assumes even traffic and deliberate placement; eight logical buckets can collide on one physical shard if routing is uncontrolled. Sharding the counter trades write throughput for read aggregation and may require an explicit consistency contract. If exact point-in-time totals are required, define a coordinated read or a separately maintained aggregate rather than implying the sum is automatically atomic.

### Move a range online

```mermaid
sequenceDiagram
    participant App as Application
    participant Src as Source shard
    participant Dst as Destination shard
    participant C as Migration controller
    participant Map as Ownership map
    App->>Src: Continue reads and writes
    C->>Src: Establish snapshot + durable change position
    C->>Dst: Copy snapshot
    Src-->>Dst: Stream subsequent inserts, updates, deletes
    C->>Dst: Replay until caught up
    C->>Src: Fence writes for this range
    Src-->>Dst: Final changes through cutover position
    C->>Dst: Verify data at common watermark
    C->>Map: Publish destination owner, increment epoch
    App->>Dst: New requests use new epoch and owner
```

1. Establish a consistent snapshot position and durable capture of every later insert, update, and delete. The source remains authoritative.
2. Copy the snapshot in the background. Replay the change stream in order; use versions/tombstones so an older backfill cannot overwrite a newer update or resurrect a delete.
3. Check counts/checksums at a common watermark, inspect replay lag, and reserve capacity for both the copy and normal traffic.
4. At cutover, fence writes to the source for this range, apply the last captured changes, verify the destination, and publish the new owner with a higher epoch. Retry or briefly buffer writes during the handoff.
5. Keep the old copy for a defined observation/rollback window. If rollback must retain writes accepted by the destination, arrange reverse replication or a replay path before cutover. Delete the old copy only after verification and rollback expiry.

Avoid independent dual writes to both shards as the migration protocol: one side can succeed while the other fails. Durable change capture plus a short, fenced handoff gives the system a clear owner at each stage. The exact copy/verification/cutover process depends on the database’s snapshot and log guarantees.

## 7. Failure cases and operational signals

| Failure | Expected behavior |
| --- | --- |
| Stale router sends a write to the old owner | Owner checks the epoch/fencing token, rejects stale ownership, and router refreshes the map. The client retries using the same operation ID. |
| Destination falls behind during copy | Do not cut over. Throttle copying or add capacity; alert on replay lag and protect source workload. |
| Source or destination fails during migration | Pause or resume from durable snapshot/log positions. Do not publish ownership until the destination is verified. |
| A shard is slow during scatter-gather | Enforce a deadline and concurrency budget; return an explicit error or contractually marked partial result. |
| One key overloads its shard | Measure per-key skew; isolate, split, or redesign the hot-key operation. Adding a normal shard alone does not help. |
| Ownership-map replicas disagree | Use monotonic epochs and a single authoritative update path; reject stale epochs rather than allowing two writers. |

Monitor per-shard read/write throughput, utilization, storage growth, key/range skew, router cache age, map refreshes, cross-shard query rate and latency, migration throughput/lag, failed validations, retries, and stale-epoch rejections. Alert before a shard reaches its write or storage limit; cluster averages can hide a saturated owner.

## 8. Open questions

- What is the row size, growth rate, read/write ratio, and replication factor?
- What latency and availability targets apply to single-shard reads and scatter-gather queries?
- Which global queries are required, and can they use an index, precomputed aggregate, or bounded fan-out?
- How much per-conversation skew is expected, and may a large conversation be split by time bucket?
- What snapshot, change-data-capture, fencing, and point-in-time restore guarantees does the chosen database provide?
- How long may a migration run, how much source/target headroom is available, and what rollback window is required?
- Can a request tolerate an incomplete cross-shard result, or must every shard respond?

## Further reading

- [Sharding and consistent hashing](https://www.devmaxx.dev/articles/sharding-and-consistent-hashing)
- [Amazon Dynamo paper](https://www.allthingsdistributed.com/files/amazon-dynamo-sosp2007.pdf)
- [Discord: How Discord Stores Billions of Messages](https://discord.com/blog/how-discord-stores-billions-of-messages)
- [Google: The Tail at Scale](https://research.google/pubs/the-tail-at-scale/)
- [Notion: Sharding Postgres at Notion](https://www.notion.com/blog/sharding-postgres-at-notion)

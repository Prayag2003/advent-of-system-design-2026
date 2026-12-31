# Day 19 · Design a Redis leaderboard

[Interview questions](02_INTERVIEW_QA.md) · [Worked prompt answers](03_solution.md) · [Animated Redis course](video-projects/leaderboards/index.html) · [Redis CLI workbook](04_REDIS_LAB.md) · [Episode files](video-projects/leaderboards/README.md)

A player should be able to finish a match, see their score change, and immediately find their place among millions of players. Use a Redis sorted set per live board so updating a score also updates the order used by rank and range queries. Keep match awards durable and copy final standings to a database at season close.

## Index

1. [Design problem and requirements](#1-design-problem-and-requirements)
2. [Back-of-the-envelope estimates](#2-back-of-the-envelope-estimates)
3. [Architecture and board keys](#3-architecture-and-board-keys)
4. [How Redis finds a rank](#4-how-redis-finds-a-rank)
5. [Trace one match end to end](#5-trace-one-match-end-to-end)
6. [Redis command reference and coursework](#6-read-the-board)
7. [Break ties by time](#7-break-ties-by-time)
8. [Close and archive a season](#8-close-and-archive-a-season)
9. [Scaling and failure cases](#9-scaling-and-failure-cases)
10. [References](#10-references)

## 1. Design problem and requirements

The original leaderboard takes seconds to load. Each match adds a trusted number of points to a player's season total. The page needs three views of the ranking without waiting for a large database scan.

### Functional requirements

- Add each confirmed match award to the player's regional and global boards.
- Return the top **100**, the viewer's current rank, and up to **5** players on either side, for either board.
- Rank by descending points. At equal points, rank the player who reached that total earlier higher.
- Start new seasons at **0** points and keep past standings available.

### Non-functional requirements

| Goal | Design consequence |
| --- | --- |
| Low read latency | Bound the size of each response. Seek to a rank or a range in Redis. |
| Fresh scores | Project accepted awards promptly. Retrieving an immediately current rank requires the primary and a completed projection for the requested board. |
| Correct ordering | Compute tie terms centrally and use the same comparator for both live and archived standings. |
| Durable scoring | Deduplicate by match award ID, persist awards, and rebuild the live index by replaying them. |
| Safe seasonal reset | Isolate keys by season so traffic for the previous season cannot modify the new one. |

The prompt gives season population and play cadence but no simultaneous player count or read rate. Track p95 read latency, projection lag and board-specific traffic against workload measurements.

## 2. Back-of-the-envelope estimates

| Input | Value |
| --- | ---: |
| Players in one season | 50,000,000 |
| Entries per player | 2 |
| Estimated memory per entry | 100 B |
| Total entries | 100,000,000 |
| Raw live board memory | **10,000,000,000 B ≈ 10.0 GB (9.31 GiB)** |

The global set has up to **50,000,000** members. Regional sets combined hold another **50,000,000**. A full replica holds another raw **10.0 GB**, on its own host. Size primary and replicas for actual member IDs and key encodings, allocator fragmentation, version metadata, replication or persistence buffers, and overlapping seasons. A suitably sized node may hold the boards. Benchmark the large global key and peak traffic separately from memory.

If **U** players are active concurrently and finish one match per player every **T** seconds, estimate **U / T** awards per second and **2 × U / T** Redis updates per second. With an illustrative **600,000** active players and **180 seconds** between finishes, that is roughly **3,333** awards and **6,667** board writes per second. This assumes each counted finish represents one player award.

## 3. Architecture and board keys

```mermaid
flowchart LR
    P[Players] -->|Read ranking| S[Score service]
    M[Trusted match server] -->|Confirmed award| S
    S -->|Commit award and outbox| D[(Durable score database)]
    D -->|Publish committed total| W[Board projector]
    W -->|Update EU board| R[(Redis sorted sets)]
    W -->|Update global board| R
    S -->|Rank and ranges| R
    R -->|Export frozen standings| A[(Past-season archive)]
    S -->|Historical reads| A
```

| Logical board | Redis key | Membership |
| --- | --- | --- |
| Season 12, EU | `lb:s12:eu` | EU players in season 12 |
| Season 12, global | `lb:s12:global` | All players in season 12 |
| Season 13, EU | `lb:s13:eu` | EU players in season 13 |
| Season 13, global | `lb:s13:global` | All players in season 13 |

Each set uses a stable player ID as the member. The score is a single sortable number. Players join with an implicit score of **0**. In this design their first valid award creates their ranked entries. Keep the chosen region stable for the season, or define a move explicitly and remove the old regional membership. Queries select their exact board key up front.

## 4. How Redis finds a rank

Small sorted sets may use a compact encoding. A large Redis sorted set uses a dictionary for member lookup and a **skip list** for order. Level 0 contains every member in score order. Higher levels contain progressively fewer members, giving the search longer shortcuts. Each link records a **span**, the number of base-level positions crossed, including the position it lands on.

For the ascending search on slide 9, the example scores are **10, 20, 30, 40, 50, 60, 70, 80**. Assume a unique score for each player in this example.

| Step | Level | Move | Running span total |
| --- | ---: | --- | ---: |
| Start at the head | 2 | Jump to 30, crossing 3 positions. The next link lands at 80 and would overshoot 60. | 3 |
| Drop one level | 1 | Jump from 30 to 50, crossing 2 positions. The next link still lands at 80. | 5 |
| Drop to the base | 0 | Step from 50 to 60, crossing 1 position. | 6 |

The span total counts the target, so **ZRANK = 6 − 1 = 5**. To calculate the highest-first index with **8** players, use **8 − 1 − 5 = 2**, equivalent to **ZREVRANK**. The game displays **#3**. When equal scores exist, Redis applies its member ordering to determine the exact position.

![Redis crosses spans of three, two and one to reach score 60, giving zero-based rank five.](assets/skip-list.jpg)

Expected sorted-set rank lookup is **O(log N)**. `log₂(50,000,000) ≈ 26` illustrates the scale of logarithmic growth. Real traversals depend on the shape of Redis's skip list. [Redis sorted sets](https://redis.io/docs/latest/develop/data-types/sorted-sets/), [ZREVRANK](https://redis.io/docs/latest/commands/zrevrank/).

## 5. Trace one match end to end

Ana begins at **9,750**. Kai leads globally, Mira and Ben are ahead, and Jo has **9,800**. Finishing match `m-482` adds **100**. Ana passes Jo and ties Ben at **9,850**. Ben reached that score earlier, so Ana moves from **#5 to #4** globally and from **#4 to #3** in the EU. Kai is outside the EU.

```mermaid
sequenceDiagram
    participant M as Match server
    participant S as Score service
    participant D as Durable score DB
    participant W as Board projector
    participant R as Redis
    M->>S: m-482, s12, ana, eu, +100
    S->>D: Insert award once and commit total 9,850
    D-->>S: Committed, player version 8
    S-->>M: Award accepted
    D-->>W: Outbox event, total 9,850, tick 138,000, version 8
    W->>R: Set EU and global entries from version 8
    W->>R: Retry missing or failed projections
```

1. Validate the match server, season, roster, and award. Commit the unique award, authoritative cumulative total, achievement tick, player version and outbox record together. An award ID can be `(season, match_id, player_id)`.
2. Publish an event containing the absolute total and version, for example `{season: "s12", region: "eu", player: "ana", total: 9850, tick: 138000, version: 8}`.
3. Project both entries. With points-only scores, `ZINCRBY` adds a match delta after deduplication. With the tie policy enabled, use `ZADD` with the absolute packed score. Record and compare the player version atomically with each board's update or use an ordered projection with equivalent stale-event protection.
4. A duplicate award does not change the total. If only one board was updated, retry the unfinished projection. A newer version wins if updates arrive out of order. Reads served before both projections finish can briefly show different freshness across boards.

## 6. Read the board

The [Redis CLI workbook](04_REDIS_LAB.md) builds a 15-player board, traces each command with expected replies, and gives you exercises to try on both the score and rank. The examples use `arena:s12:global` for a points-only practice board. Production keys use `lb:s12:global` and `lb:s12:eu`.

| Player needs | Redis operation | Example or cost |
| --- | --- | --- |
| Load scores | `ZADD arena:s12:global 9750 ana 9850 ben` | Add or replace scores. By default, the reply counts new members. **O(log N)** per member. |
| Read one score | `ZSCORE arena:s12:global ana` | Returns **9750** before the match. **O(1)**. |
| Count players | `ZCARD arena:s12:global` | Returns **15** for the full practice board. **O(1)**. |
| Count a score band | `ZCOUNT arena:s12:global 9800 10000` | Returns **3** before the match and **4** after. **O(log N)**. |
| Ascending rank | `ZRANK arena:s12:global ana` | Before the match, returns **10** from the low-score end. **O(log N)**. |
| Top 100 | `ZRANGE lb:s12:global 0 99 REV WITHSCORES` | Highest first. The stop is inclusive. **O(log N + M)** for **M** returned entries. |
| Own rank | `ZREVRANK lb:s12:global ana` | Returns **3**, which the UI displays as **#4**. **O(log N)**. |
| Neighbours | Get reverse rank `r`, then run `ZRANGE key max(0,r-5) r+5 REV WITHSCORES` | Up to **11** rows, including the player. Clip at both ends of the board. |
| Points-only update | `ZINCRBY lb:s12:global 100 ana` | Moves the member to its updated position. **O(log N)**. |
| Packed score update | `ZADD lb:s12:global 98509999861999 ana` | Sets Ana's complete Redis sort score. **O(log N)** per member. |

If rank returns nil, show **Unranked** and omit the window. Clamp the starting index to zero because Redis interprets a negative index from the end of the set. Redis clips an end beyond the board. For a coherent window under writes, use a bounded server-side read script on the same key to get the rank and range together. Decode displayed points from stored scores. [ZRANGE](https://redis.io/docs/latest/commands/zrange/), [ZREVRANK](https://redis.io/docs/latest/commands/zrevrank/), [ZINCRBY](https://redis.io/docs/latest/commands/zincrby/), [ZSCORE](https://redis.io/docs/latest/commands/zscore/), [ZCARD](https://redis.io/docs/latest/commands/zcard/), [ZCOUNT](https://redis.io/docs/latest/commands/zcount/).

## 7. Break ties by time

Use a higher score to mean a better position. Reserve low digits for the time and place points in the high digits so **1** extra point beats every tie-break value.

```text
B = 10,000,000,000
C = B - 1
tick = trusted milliseconds since the season started, 0 <= tick <= C

packed = points * B + (C - tick)
display_points = floor(packed / B)
```

| Player | Points | Achievement tick | Low part `C − tick` | Packed score |
| --- | ---: | ---: | ---: | ---: |
| Ben | 9,850 | 120,000 | 9,999,879,999 | **98,509,999,879,999** |
| Ana | 9,850 | 138,000 | 9,999,861,999 | **98,509,999,861,999** |

Ben's tick is smaller, his low part is larger, and he sorts first. At equal packed scores Redis uses lexicographic member order, reversed for descending reads. Give same-tick awards a documented fallback, or allocate trusted distinct ticks and validate their range if exact same-tick ordering matters. Use season-relative ticks. **10¹⁰** milliseconds cover about **115.7 days**. For longer seasons choose a coarser unit or a different ordering representation. Apply the same rules if the game permits adjustments that return a player to an earlier total.

Redis uses IEEE 754 doubles for scores and can represent every integer through **2⁵³ = 9,007,199,254,740,992** exactly. At **900,000** points with the maximum low part the score is **9,000,009,999,999,999**, inside that bound. Enforce the points and tick limits before packing. A compact formula cannot fix missing or untrusted achievement times. [ZADD](https://redis.io/docs/latest/commands/zadd/).

## 8. Close and archive a season

```mermaid
flowchart LR
    A[Accept S12 awards] --> B[Cutoff and drain S12]
    B --> C[Freeze and export S12]
    C --> D[Verify counts and final ranks]
    D --> E[Retire old Redis keys]
    B --> F[Accept S13 awards under new keys]
```

At cutoff, route new matches to `s13` and apply an explicit grace policy to eligible `s12` matches already in flight. Drain the old season through an agreed cutoff watermark and freeze the boards. Export each board in rank order, persisting rank, member, points, and tie metadata. Use an index on `(season, board, rank)` for historical ranges and one on `(season, board, player)` for historical personal rank. Verify counts and sample ordering before routing historical reads to the archive and retiring keys. Use asynchronous removal for large sets, such as `UNLINK`. Keep historical boards accessible while live scores begin at **0**. [UNLINK](https://redis.io/docs/latest/commands/unlink/).

## 9. Scaling and failure cases

| What happens | Response |
| --- | --- |
| Duplicate or out-of-order award | Deduplicate the durable award and project versioned absolute totals. Track replication and projection lag separately. |
| Redis failover loses recent projected writes | Replay from durable results and reconcile the boards. A replica can lag, so route freshness-sensitive reads to the primary after projection. |
| Global key saturates a node | One Redis key stays on one shard. Separate regional boards, cache popular top pages, limit read fan-out, and measure the global key. An exact partitioned global rank needs counts from each shard under the same ordering. |
| Region changes mid-season | Apply the game's season eligibility policy. If migration is permitted, remove the old entry and publish a versioned replacement. |
| Redis evicts a board | Size live ranking separately from disposable caches, alert on memory, and rebuild missing live data from authoritative totals. |
| Archive fails halfway | Keep the frozen keys, rerun export idempotently, and verify before switching reads or releasing memory. |

## 10. References

- [Redis sorted sets](https://redis.io/docs/latest/develop/data-types/sorted-sets/)
- [Redis ZRANK](https://redis.io/docs/latest/commands/zrank/) and [ZREVRANK](https://redis.io/docs/latest/commands/zrevrank/)
- [Redis ZRANGE](https://redis.io/docs/latest/commands/zrange/) and [ZADD](https://redis.io/docs/latest/commands/zadd/)
- [Leaderboard article supplied with the prompt](https://www.devmaxx.dev/articles/leaderboards-with-sorted-sets)

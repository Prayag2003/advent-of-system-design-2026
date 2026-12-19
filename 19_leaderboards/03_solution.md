# Leaderboards · Worked prompt answers

[Design notes](01_README.md) · [Interview questions](02_INTERVIEW_QA.md) · [Animated lesson](video-projects/leaderboards/index.html)

## Q1 · D · Count about 25 million entries

The B-tree seeks to the start of the score range. A regular range count then traverses roughly **25,000,000** qualifying index entries for the midpoint of **50,000,000** players with roughly distinct scores. A span in a large Redis sorted set counts how many positions a link crosses. The rank search adds those distances in expected **O(log N)** time. **log₂(50,000,000) ≈ 26** is a scale comparison. [Redis sorted sets](https://redis.io/docs/latest/develop/data-types/sorted-sets/).

## Q2 · 10.0 GB for the live boards

**50,000,000 players × 2 entries × 100 B = 10,000,000,000 B**, or **10.0 GB** decimal (**9.31 GiB**). The primary estimate excludes replica copies, allocator and persistence overhead, and old live keys held during rollover.

## Q3 · Match the actions to the operations

| ID | Action | Sorted-set job |
| --- | --- | --- |
| P1 | A match ends | Add the points. Use `ZINCRBY` for a points-only board or set the complete packed score with `ZADD` when tie time is part of the order. |
| P2 | Your rank badge | `ZREVRANK key player` counts from the highest score. Display its result plus 1. |
| P3 | The top 100 page | `ZRANGE key 0 99 REV WITHSCORES` returns the first 100 positions. |
| P4 | Players around you | Find reverse rank `r` and read `max(0, r−5)` through `r+5` descending. This gives up to 10 neighbours plus your own row. |

## Q4 · B · One sorted set per season and board

A match in EU season 12 updates `lb:s12:eu` and `lb:s12:global`. A reader queries the appropriate key directly. Season 13 starts on new keys. Freeze and export season 12, verify the final results, then retire those keys.

## Q5 · A · Put reversed achievement time in the low digits

For `B = 10,000,000,000`, store `points × B + (B − 1 − seasonTick)`. Ben's **9,850** at tick **120,000** encodes to **98,509,999,879,999**. Ana's **9,850** at **138,000** encodes to **98,509,999,861,999**. Ben ranks higher. Floor the division by **B** to recover **9,850** for display. With a maximum of **900,000** points and **0 ≤ seasonTick < B**, the composite remains within the exact integer range of Redis scores. [ZADD precision](https://redis.io/docs/latest/commands/zadd/).

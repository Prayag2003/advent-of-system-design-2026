# Leaderboards · Interview questions and answers

[Design notes](01_README.md) · [Worked prompt answers](03_solution.md)

## 1. Why can indexed SQL ranking still be slow?

**Answer.** A B-tree finds the boundary for a score quickly. A plain `COUNT(*) WHERE score > player_score` still visits the entries above the player. A midpoint player on a 50,000,000-player board can require approximately 25,000,000 visits. [Rank walkthrough](01_README.md#4-how-redis-finds-a-rank).

## 2. How do sorted sets compute a position?

**Answer.** Large sorted sets use skip-list links that store the distance they cover. Add the spans along the search path to compute rank in expected logarithmic time. The dictionary gives Redis the player's score so it can locate that member in the ordered structure.

## 3. Which commands power the page?

**Answer.** Use `ZRANGE key 0 99 REV WITHSCORES` for the top 100 and `ZREVRANK key player` for personal rank. Redis returns a zero-based index. For neighbours, use another descending range around that index and clamp the start to zero.

## 4. How do you stop the personal rank and its neighbours from disagreeing?

**Answer.** Between a rank lookup and a range lookup, a match may move the player. Execute both reads on the same primary in a bounded read-only script so they see one board state. Return an unranked state for a missing member.

## 5. Where do you keep the live boards, and how much memory do they use?

**Answer.** Use a sorted set per season and region plus one global set per season. At 50,000,000 players, 2 entries per player, and 100 B per entry, the estimate is 10.0 GB of raw live data for the primary. A full replica holds its own copy. Size both for operational headroom and validate the per-entry estimate.

## 6. How do you make the earlier of two equal scores rank higher?

**Answer.** Use an integer composite score with points in the high digits and a reversed season-relative tick in the low digits. An earlier tick produces a larger composite at equal points. Bound both fields to fit the exact Redis integer range, and define what happens when both ticks match. [Tie example](01_README.md#7-break-ties-by-time).

## 7. What makes a Redis increment unsafe to retry?

**Answer.** If Redis already applied the increment, a lost reply can make the retry add the same points again. Deduplicate the durable match award, then publish an absolute total with a monotonic version. Redis can ignore repeated and stale versions for each board.

## 8. What happens if only one of the two boards is updated?

**Answer.** Treat the boards as projections with independent completion. Retry the unfinished projection from the durable event and show the relevant board's freshness if required. In Redis Cluster a multi-key atomic update generally requires the keys to be in the same slot.

## 9. How does the league reset without losing old standings?

**Answer.** Route new season awards to new keys. Finish processing eligible old season awards, freeze the old keys, export final standings, and verify the archive. Move historical reads to the database before retiring the Redis keys.

## 10. Does Redis Cluster automatically distribute one giant global sorted set?

**Answer.** The key belongs to one hash slot. Regional boards can spread across nodes independently, while the global board stays on one shard. If that board must be partitioned, exact top 100 needs a merge of partition leaders and exact rank needs counts of all entries that outrank the player across partitions. All partitions need the same comparator.

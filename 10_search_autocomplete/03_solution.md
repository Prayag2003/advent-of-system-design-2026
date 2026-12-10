# Day NN: Search Autocomplete: Worked Answers

[Design notes](01_README.md) · [Interview questions](02_INTERVIEW_QA.md)

Inputs used throughout: 600,000,000 searches/day, 8 letters per search, 1,900,000,000 trie nodes, top 5 per node, 8-byte pointers, about 60 bytes of other data per node, under 100 ms, weekly rebuild taking a few hours.

## Question 1: How do you store the top 5 for a prefix?

Someone types "pi". You need the 5 most popular searches starting with "pi" within a few milliseconds.

- **A. A trie where every node already stores the top 5 queries below it.** Correct.
- B. A table of queries and counts, searched with `LIKE 'pi%'` and sorted by count.
- C. A hash map from each full query to its count.
- D. A trie, walking every query below the "pi" node to find the top 5.

**Answer: A.**

- Walk 2 edges from the root to the "pi" node and read its cached list. Work is O(prefix length).
- The data changes only weekly, so the expensive part (computing top 5 per node) happens offline during the rebuild.

**Why the others fail**

- **B:** a short prefix matches millions of rows. Finding and sorting them on every keystroke at 4.8 billion requests/day (about 55K/s average) cannot meet 100 ms.
- **C:** a hash map has no notion of a prefix, so finding everything under "pi" means scanning every key.
- **D:** the trie finds the prefix node fast, but "p" or "pi" sits above a huge slice of all queries. Walking and ranking it per keystroke is B in memory, and short prefixes are the most common requests.

**Trade-off of A:** memory (5 entries per node over 1.9 billion nodes, see Question 6) and freshness (only as new as the last rebuild, see Question 5).

## Question 2: Requests per second, on average

If every letter sends a suggestion request:

```text
requests/day = 600,000,000 x 8        = 4,800,000,000
requests/s   = 4,800,000,000 / 86,400 = 55,555.56
```

**Answer: about 55,556 requests/s.** The given estimate of 55,555.555556 is correct.

- This is the average, so treat it as a floor. Assuming peak is 2-3x average, design for about 111K-167K requests/s.
- Clients can cut load with debouncing and caching, but size the server side for the full rate.

## Question 3: Match each technique to the requests it saves

| Technique | What it saves |
| --- | --- |
| Debouncing in the browser | Letters typed in a quick burst send one request, not one each. |
| Caching answers in the browser | Backspacing to "pi" shows its suggestions again without asking. |
| Caching at the edge | Popular prefixes are answered near the user and never reach your servers. |
| Cancelling requests the user has typed past | An old, slow answer can't replace a newer one on screen. |

All four given matches are correct.

- Cancelling is the odd one out. It mostly protects correctness (a slow answer for "p" must not overwrite "pizza"). It saves server work only if the abort arrives before the server finishes.
- Edge caching is especially strong here: suggestions are identical for everyone and change weekly, and a small set of short, popular prefixes carries a large share of traffic.

## Question 4: Order the steps of the weekly rebuild

1. Collect the last week of search logs.
2. A batch job counts how often each query was searched.
3. Build a new trie and store the top 5 at every node.
4. Save the trie as a snapshot file.
5. Servers load the snapshot and swap it in.

The given order is correct. Each step feeds the next:

- **1:** logs are the only place popularity data lives.
- **2:** turns billions of log lines into a (query, count) table.
- **3:** the expensive step. Top 5 per node can only be computed once all counts are known. Build bottom-up: each node merges its children's top-5 lists with its own query, if it is one, and keeps the best 5.
- **4:** durable storage decouples building from serving. The builder can fail and rerun without touching live traffic, and every server loads the same file.
- **5:** load beside the old trie and swap a pointer, so users never see a half-loaded trie. Rollback is pointing at the previous file.
- After the swap, expire or invalidate edge caches. If replicas swap at different moments, two people can briefly see different results, so stage the rollout or accept a short window.

## Question 5: A storm gets a name at noon

Millions start searching for it, and the weekly rebuild won't see it for days.

- A. Update the counts in the live trie on every search.
- **B. Count the last hour's searches separately and merge risers into the results.** Correct.
- C. Run the full rebuild from the week's logs every few minutes.
- D. Show each person their own recent searches above the popular suggestions.

**Answer: B.**

- A stream processor counts searches over a sliding window and flags queries far above their normal level. "Storm name" jumps from near zero to millions, so it surfaces immediately.
- The trending set is tiny (thousands of queries), so it can be indexed by prefix and replicated everywhere. At read time, take the trie's cached top 5, add matching trending queries, re-rank and return 5.

**Why the others fail**

- **A:** every search touches every node on its path and may re-rank each top 5. Thousands of searches/s become tens of thousands of writes contending with reads, and replicas drift so people see different suggestions.
- **C:** the rebuild takes hours because it processes a week of logs and a billion-node trie. Minutes-level rebuilds are not feasible, and almost none of the trie changes anyway.
- **D:** personalization, not freshness. It does nothing for the millions who haven't searched yet and makes results differ per person.

**Details to plan for:** short edge TTL on prefixes the overlay touches, abuse protection (minimum distinct users, unsafe-term filter), and expiry as the spike fades.

## Question 6: Memory for the trie

```text
1,900,000,000 x (5 x 8 + 60) / 10^9
= 1,900,000,000 x 100 / 10^9
= 190 GB
```

**Answer: about 190 GB** (about 177 GiB in binary units). The given formula and result are correct.

- Pointers are 40 of 100 bytes per node, so 40% of the total.
- Too large for a typical single server. Options: shard by prefix (8 shards is about 24 GB each, assuming an even split), replicate each shard for throughput and failures, and shrink the trie (skip top 5 on deep nodes with few queries, compress single-child chains).
- A swap holds old and new tries at once, so size for close to 2x (about 48 GB per shard in the 8-shard case) or swap shard by shard.

## Question 7: Splitting the tries across 40 languages

Suggestions now cover 40 languages and the tries no longer fit on one server.

- A. One shard per first letter, a to z, so routing is a single lookup.
- **B. Ranges of prefixes sized by traffic, with extra copies of the busiest.** Correct.
- C. Popular queries on one shard and the long tail spread across the rest.
- D. Don't split. Give every server a full copy and add servers as traffic grows.

**Answer: B.**

- Suggestions depend only on the prefix, so cut the key space into contiguous ranges and keep each range's trie slice on its own shard. A small routing table maps `(language, prefix)` to a shard, so every keystroke goes to exactly one machine.
- Draw boundaries by measured load, not alphabet. Hot ranges get narrower boundaries and more replicas. Re-measure at each weekly rebuild and move boundaries then.

**Why the others fail**

- **A:** letters are uneven ("s" and "c" far above "x" or "q"), and many scripts don't have 26 letters at all. Some have thousands of possible first characters.
- **C:** a request for "pi" must check the popular shard and then the tail shards and merge, so every keystroke becomes a multi-shard call and the popular shard becomes a hot spot.
- **D:** a full copy needs 190 GB or more per server (and more with 40 languages), and the swap needs close to double. More servers add throughput but never reduce per-server memory.

**Details to plan for**

- Route on `(language, prefix)`, or give each language its own shard set. Small languages can share a shard.
- One-character prefixes are the hottest keys. They are few and their answers rarely change, so they are the best edge-cache candidates.
- Ranges scale memory; replicas scale reads. They solve different problems.
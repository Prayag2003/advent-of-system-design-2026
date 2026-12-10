# Day NN: Search Autocomplete: Interview Questions

[Design notes](01_README.md) · [Worked answers](03_solution.md)

Scenario: 600,000,000 searches/day, 8 letters per search, a trie of 1,900,000,000 nodes, top 5 per prefix, answers in under 100 ms, popularity from last week's logs.

### 1. How do you store the data so a prefix lookup takes a few milliseconds?

A trie where every node already stores its top 5 suggestions.

- Lookup walks one edge per typed character and reads the cached list: O(prefix length), no scanning.
- The expensive work (ranking) moves to the weekly offline rebuild.
- Condition that changes it: if popularity had to update in real time, precomputed lists would go stale, so you would add a separate fresh layer rather than change the trie.

### 2. Why not a SQL table with `LIKE 'pi%'` sorted by count?

Short prefixes match millions of rows, and you would find and sort them on every keystroke.

- At about 55,556 requests/s average, no database keeps up in under 100 ms.
- Short prefixes are the most requested, so the worst case is the normal case.

### 3. Why not a hash map from query to count, or a trie that walks its subtree at query time?

- A hash map answers "how popular is this exact query?" and has no concept of prefixes. Finding everything under "pi" means scanning every key.
- A subtree walk finds the prefix node quickly, but a node like "p" covers a huge slice of all queries. Ranking it per keystroke is the SQL problem again, in memory.

### 4. How many requests per second does autocomplete generate?

600,000,000 x 8 = 4.8 billion requests/day. Divided by 86,400 seconds, that is **about 55,556 requests/s** on average.

- Treat it as a floor. Assuming peak is 2-3x average, design for roughly 111K-167K requests/s.
- Debouncing and caching cut what reaches the servers, but size the server side for the full rate.

### 5. Which client and edge techniques reduce load, and what does each save?

- **Debouncing:** a burst of letters sends one request, not one each.
- **Browser cache:** backspacing to "pi" shows its suggestions again without asking.
- **Edge cache:** popular prefixes are answered near the user and never reach your servers.
- **Cancelling stale requests:** an old, slow answer cannot replace a newer one. This mostly protects correctness, and saves server work only if the abort arrives before the server finishes.

### 6. Walk through the weekly rebuild.

1. Collect the last week of search logs.
2. A batch job counts how often each query was searched.
3. Build a new trie and store the top 5 at every node (bottom-up merge of children's lists).
4. Save the trie as a snapshot file.
5. Servers load the snapshot and swap it in.

- Loading beside the old trie and swapping a pointer avoids half-loaded states and makes rollback a pointer change.
- Expire or invalidate edge caches after the swap.

### 7. A storm gets a name at noon. The rebuild won't see it for days. What do you add?

A small fast layer that counts the last hour's searches separately and merges rising queries into the results.

- The big trie stays read-only. The overlay is tiny (thousands of queries), so it is cheap to index by prefix and replicate.
- Use a short edge TTL on prefixes the overlay touches.
- Guard against spam: minimum distinct users and an unsafe-term filter before promotion.
- Trending entries age out as the spike fades, and the next rebuild absorbs the ones that stay popular.

### 8. Why not update the live trie on every search?

- Each search touches every node on its path and may re-rank each top 5, so thousands of searches/s become tens of thousands of writes that contend with reads.
- Replicas drift, so two people typing the same letters can see different suggestions, which breaks "same for everyone".
- You lose the read-only simplicity that makes sharding, replication and caching easy.

### 9. How much memory does the trie need?

Per node: 5 x 8 + 60 = 100 bytes. Total: 1,900,000,000 x 100 = **190 GB** (about 177 GiB).

- Top-5 pointers are 40% of it.
- Shrink it by skipping top 5 on deep nodes with few queries below them, and by compressing single-child chains.
- During a swap, old and new tries coexist, so size for close to 2x or swap shard by shard.

### 10. Forty languages are added and the trie no longer fits on one server. How do you split it?

Ranges of prefixes sized by traffic, with extra copies of the busiest ranges.

- Route on `(language, prefix)` so one keystroke hits exactly one shard.
- One shard per first letter fails: letters are uneven, and many scripts have no 26-letter alphabet.
- Popular queries on one shard and the tail on others turns every keystroke into a multi-shard call and creates a hot spot.
- A full copy per server does not reduce per-server memory.
- Ranges scale memory; replicas scale reads. Re-measure and move boundaries at each weekly rebuild.

### 11. Trace one keystroke end to end.

Browser debounce fires for "pi", checks its local cache, then asks the edge. On a miss the router maps `(en, "pi")` to a shard, the shard walks 2 edges and reads the top 5, merges any matching trending queries, re-ranks and returns 5. The edge caches the answer with a TTL, and the browser caches it per prefix.

### 12. What happens if a new snapshot is bad?

- Validate checksum and sanity-check counts (node count, a sample of known prefixes) before the swap.
- The old trie is still in memory, so rollback is a pointer change.
- Stage the swap across replicas so a bad snapshot never hits every machine at once.

### 13. Should each user see their own recent searches first?

It is a good feature but a different one. It is personalization, not freshness: it does nothing for the millions who have not searched for the storm yet, and it breaks "same suggestions for everyone". If you add it, do it client-side or in a separate per-user layer, never in the shared trie or edge cache.

### 14. What would you monitor?

- p50/p99 latency per shard against the 100 ms budget, edge hit rate, and requests/s against capacity.
- Snapshot age and version per replica (to catch a stuck rollout).
- Overlay size, promotion rate and filter rejections (to catch abuse).
- Per-range load skew, to decide when to move boundaries.
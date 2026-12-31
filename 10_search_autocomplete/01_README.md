# Day 10: Search Autocomplete (Typeahead)

[Interview questions](02_INTERVIEW_QA.md) · [Worked answers](03_solution.md) · [Back to the series index](../README.md)

## Problem

A search box suggests queries as people type. Today the suggestions appear only after the person has finished typing, which makes them useless. Design autocomplete that keeps up with every keystroke.

For each prefix the user has typed so far, show the **5 most popular searches that start with that prefix**.

## Requirements

### Functional

- Given a prefix (and a language), return the 5 most popular matching searches, ranked by popularity.
- Suggestions are the same for everyone who types the same letters. No personalization in the core path.
- Popularity comes from the last week of search logs.
- Suggestions work across **40 languages**.
- A brand-new, suddenly popular query (for example, a storm that gets a name at noon) must show up within minutes, not days.

### Non-functional

| Requirement | Value | Source |
| --- | --- | --- |
| Latency | Suggestions in **under 100 ms**, while the person is still typing | Given |
| Searches per day | **600,000,000** | Given |
| Letters typed per search | **8** on average | Given |
| Trie size | **1,900,000,000** nodes | Given |
| Popularity window | Last week of searches | Given |
| Rebuild time | A few hours for a week of logs | Given |
| Peak load | **2-3x** the average | Assumption |
| Availability | Typing must never block on suggestions; fail soft to "no suggestions" | Assumption |

## Back of the envelope

**Given:**

- 600,000,000 searches/day
- 8 letters typed per search on average (one suggestion request per letter)
- 1,900,000,000 trie nodes
- 5 suggestions stored per node, each an 8-byte pointer
- About 60 bytes per node for its letter, children and counts
- 86,400 seconds/day

**Request rate**

- Requests/day = 600,000,000 x 8 = **4,800,000,000**
- Average requests/s = 4,800,000,000 / 86,400 = **about 55,556 requests/s**
- Peak (assumption, 2-3x average) = **about 111,000 to 167,000 requests/s**

**Trie memory**

- Bytes per node = 5 x 8 + 60 = **100 bytes**
- Total = 1,900,000,000 x 100 = 190,000,000,000 bytes = **190 GB** (about 177 GiB)
- The top-5 pointers are 40 of the 100 bytes, so **40%** of the memory.

**Sharding (assumption: 8 shards, even split)**

- 190 GB / 8 = **about 24 GB per shard**
- During a snapshot swap the old and new tries coexist, so budget **close to 2x**, about 48 GB per shard.
- With 40 languages the real total is larger, and shard boundaries come from measured traffic, not an even split.

These are floors, not targets: they ignore replication, peak load and the language multiplier.

## High-level design

Two paths share nothing but the snapshot file. The **read path** is a fast lookup against an in-memory trie. The **build path** runs offline and produces the next snapshot. A small **trending overlay** covers the gap between rebuilds.

```mermaid
flowchart LR
    U[Browser<br/>debounce, cache, cancel] --> E[Edge cache<br/>CDN]
    E -->|miss| R[Router<br/>language + prefix to shard]
    R --> S1[Shard A replicas<br/>trie snapshot]
    R --> S2[Shard B replicas<br/>trie snapshot]
    R --> S3[Shard N replicas<br/>trie snapshot]
    T[(Trending overlay<br/>small map by prefix)] --> S1
    T --> S2
    T --> S3

    L[(Search logs<br/>last 7 days)] --> B[Batch job<br/>count each query]
    B --> TB[Trie builder<br/>top 5 at every node]
    TB --> SN[(Snapshot store)]
    SN -->|load, then atomic swap| S1
    SN -->|load, then atomic swap| S2
    SN -->|load, then atomic swap| S3

    SP[Stream processor<br/>last-hour counts, risers] --> T
    U -. search events .-> L
    U -. search events .-> SP
```

### Components

- **Browser.** Debounces bursts of keystrokes into one request, caches answers per prefix so backspacing is free, and cancels in-flight requests the user has typed past so an old, slow answer never overwrites a newer one.
- **Edge cache.** Short and popular prefixes are answered near the user and never reach the servers. Suggestions are identical for everyone and change weekly, so hit rates are high.
- **Router.** Maps `(language, prefix)` to one shard using a small routing table of prefix ranges. One keystroke goes to exactly one shard.
- **Trie shards (read-only).** Each holds a slice of the trie in memory. Every node already stores its top 5, so a lookup walks one edge per typed character and reads the list. Cost is O(length of prefix), with no scanning.
- **Replicas.** Each range has as many identical copies as its traffic needs. Ranges scale memory; replicas scale reads.
- **Batch job and trie builder.** Count how often each query was searched in the last week, then build the trie bottom-up: each node merges its children's top-5 lists with its own query (if it is one) and keeps the best 5.
- **Snapshot store.** The builder writes a snapshot file; servers load it. Building and serving are decoupled, and rollback is pointing at the previous file.
- **Trending overlay.** A stream processor counts searches over a sliding window (for example, the last hour) and flags queries far above their normal level. The result is a small set indexed by prefix. At read time the shard merges matching trending queries with the trie's top 5 and re-ranks.

![The router can send a popular English prefix to either the shard or its replica.](assets/hot-prefix.jpg)

The router can choose either copy of the same prefix range. Both contain the same suggestions.

### API sketch

```http
GET /v1/suggest?q=pi&lang=en&limit=5
```

```json
{
  "prefix": "pi",
  "lang": "en",
  "snapshot": "2026-W49",
  "suggestions": ["pizza near me", "pinterest", "pixel 9", "picnic ideas", "pi day"]
}
```

- The response depends only on `(lang, prefix)`, so it is cacheable. Normal prefixes use a long TTL. Prefixes touched by the trending overlay use a short TTL.
- Normalize the prefix (case folding, Unicode normalization) before routing and before building the cache key, so the same typed letters always map to the same answer.

### Data model sketch

```text
TrieNode
  char       // letter (or code point) on the edge into this node
  children   // map or sorted array of child nodes
  count      // searches of the query ending here, 0 if not a query
  top5[5]    // 8-byte pointers to the 5 most popular queries below this node

Snapshot file
  header     // language, shard range, snapshot id, node count, checksum
  nodes      // serialized trie slice

TrendingOverlay: (lang, prefix) -> [(query, recent_count)]   // thousands of entries, not billions
```

## Request paths

**Typical keystroke (edge hit).** User types "pi" after a pause, so the debounce fires. The edge has `(en, "pi")` cached and answers. The trie servers never see it.

**Edge miss.** The edge forwards to the router. The router picks the shard that owns `(en, "pi")`. The shard walks 2 edges, reads the node's top 5, checks the overlay for trending queries starting with "pi", re-ranks, and returns 5. The edge stores the answer.

**Trending query.** A storm gets a name at noon. Within minutes the stream processor flags it, and the overlay propagates to every shard. Prefixes that match the storm's name now include it in their top 5, and the edge TTL for those prefixes is short, so the stale answer expires quickly.

**Weekly rebuild.** Logs, then counts, then a new trie with top 5 at every node, then a snapshot file, then servers load it next to the old trie and swap a pointer. The edge cache is expired or invalidated after the swap.

![Seven days of query logs feed a trie builder that writes a snapshot for serving.](assets/trie-snapshot.jpg)

## Failure cases and trade-offs

- **Updating the live trie on every search.** Thousands of searches/s become tens of thousands of writes that contend with reads, and replicas drift so two people see different answers. Keep the big trie read-only and put freshness in the overlay.
- **Rebuilding every few minutes.** The rebuild takes hours because it processes a week of logs and a billion-node trie. It is also wasteful, since almost none of the trie changes.
- **Memory.** 190 GB does not fit one server, and the swap needs close to double. Shard by prefix range, and swap shard by shard.
- **Shrinking the trie.** Deep nodes with only a few queries beneath them don't need a stored top 5, because a tiny subtree walk is cheap. Compressing chains of single-child nodes cuts the node count too.
- **Uneven prefixes.** "s" and "c" carry far more load than "x" or "q", and non-Latin scripts have different key spaces entirely. Set range boundaries from measured traffic, and give the hottest ranges extra replicas.
- **Inconsistent swap.** If replicas swap at different moments, two people can briefly see different results for the same prefix. Stage the rollout or accept a short window.
- **Bad snapshot.** Validate checksum and sanity-check counts before the swap. Rollback is a pointer change.
- **Abuse and unsafe terms.** The overlay is a target for bot-driven spikes. Require a minimum number of distinct users and filter unsafe terms before a query can be promoted.
- **Overlay down.** Degrade to the trie only. Suggestions get slightly stale but never fail.
- **Personalization is separate.** Showing a user their own recent searches is a useful feature, but it is not freshness, and it makes results differ per person, so keep it out of the shared path.

## Related

- [Interview questions](02_INTERVIEW_QA.md)
- [Worked answers](03_solution.md)

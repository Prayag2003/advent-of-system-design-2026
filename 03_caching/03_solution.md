# Day 3: Cache Design Notes

Use this as a compact concept reference alongside the [interactive lessons](interactive/index.html). The original shop scenario supplies examples; the durable ideas are cache placement, consistency, eviction, freshness, isolation, and load behavior.

## 1. Cache-aside: the read path

The app asks the cache for a key. A hit returns immediately. On a miss, the app reads the database, returns that value, and usually fills the cache. This is cache-aside (lazy population): simple and naturally focused on data that is actually read.

```mermaid
sequenceDiagram
  participant U as Shopper
  participant A as App
  participant C as Cache
  participant D as Database
  U->>A: Request product
  A->>C: GET product:42
  alt Hit
    C-->>A: Cached product
  else Miss
    C-->>A: Missing
    A->>D: Read product:42
    D-->>A: Durable product
    A->>C: SET product:42 (with expiry)
  end
  A-->>U: Product response
```

A miss is slower than a hit: `T_miss ≈ T_cache_lookup + T_database_read + fill_cost`. Under the example values, that is about 11 ms before network/queueing overhead. If 96% of requests hit, the expected read time is `0.96 × 1 + 0.04 × 11 = 1.4 ms`.

## 2. Write patterns: where does the latest value live?

The useful comparison is responsibility and failure behavior, not the names alone.

| Pattern | Write flow | Useful when | Main cost / risk |
| --- | --- | --- | --- |
| **Cache-aside** | App writes database, then invalidates cache; later read refills | General-purpose default; cache is optional | Invalidation can fail or race with a refill; TTL/versioning bounds stale data. |
| **Write-through** | Cache write is coupled to a database write before success | Reads soon after writes should already be warm | Adds write latency and cache dependency; ensure success really waits for durable DB commit. |
| **Write-around** | App writes database and skips cache | Many writes are never read again | First read is a miss; useful for avoiding pollution. |
| **Write-back** | Cache accepts write and database is updated later | Batching writes is valuable and cache durability is engineered | Acknowledged data can be lost if cache state dies before flush. Requires durable queue/logging, replay, and careful failure handling. |

For prices, a safe baseline is database commit followed by cache invalidation. If the product needs stronger freshness than best-effort invalidation, use a durable invalidation event, versioned keys, or a validation check. A TTL is a backstop, not proof of immediate consistency.

## 3. Eviction: which useful copy should leave?

Memory is finite, so eviction predicts future value:

- **LRU:** remove the least recently used key. Good when recent activity predicts the next request, such as a sale whose hot products change.
- **LFU:** remove the least frequently used key. Good when long-term frequency predicts future demand; slow to forget old popularity unless aging is included.
- **FIFO:** remove the key that entered the cache first, even if it is still popular. Simple, but insertion age is a weak predictor of future demand.
- **Random:** remove a randomly chosen key. Very cheap to implement; occasionally discards a hot key.

No policy can guarantee the next request. Measure hit rate by key class and watch churn. A cache also needs an admission policy: avoiding a one-time cold read can keep low-value entries from pushing out hot data.

## 4. Freshness and stampede control

These tools solve different problems:

| Tool | What it controls |
| --- | --- |
| **TTL** | Maximum time an entry stays without refresh; bounds staleness. |
| **Invalidation / delete-on-write** | Removes an old copy when the underlying record changes. |
| **Jitter** | Adds random variation to expiry so a batch loaded together does not expire together. |
| **Request coalescing / single-flight** | Makes concurrent misses for one key wait on a single rebuild. |
| **Stale-while-revalidate** | Serves a slightly old value while one request refreshes it, when the product allows that trade-off. |

An expiry spike can turn one hot key into thousands of simultaneous database reads. Jitter spreads the spike across time; coalescing reduces duplicate work per key. Neither replaces the other.

### Hot keys and the celebrity problem

A surge of reads for one product can exhaust a cache shard's network or CPU while the other shards are quiet. Hash partitioning places a given key on one shard, so adding shards alone usually moves the bottleneck. Check per-shard throughput and tail latency alongside sampled requests per key.

For read-heavy public data, route reads across replicas or use short-lived copies inside app servers. Define how each copy sees updates, especially for prices. If the item expires during the surge, coalesce the misses to protect the database too. [Watch the hot-key checkpoint in Cache Atlas](roadmap/index.html).

## 5. Cache only across the right sharing boundary

Product description and sale metadata are common across shoppers. A cart is not. Cache shared fragments and static versioned assets broadly; render cart/account fragments per user or use private, correctly scoped storage. Avoid putting a personalized full page in a shared cache key that omits identity.

## 6. Cache layers: nearest first

Each layer answers what it can and passes misses inward. The closer the layer is to the shopper, the wider the potential reach and the stricter the sharing rules need to be.

| Layer | Where it lives | Good fit |
| --- | --- | --- |
| **Browser cache** | Shopper's device | Versioned images, scripts, and other long-lived static files. |
| **CDN** | Edge servers near shoppers | Public content with the same value for many users. |
| **In-process cache** | Memory inside one app server | Tiny, extremely hot values such as local configuration. Each server has its own copy. |
| **Shared cache** | Network service used by app servers | Hot records every server needs, such as product data. |
| **Database** | Durable storage | Authoritative data and records that must survive cache loss. |

Choose the most outward layer that matches reuse and privacy. A product image can be shared broadly; a cart should remain user-scoped behind the app. Version static assets so long browser/CDN TTLs remain safe.

## 7. Read the numbers as load, not trivia

| Estimate | Calculation | Meaning |
| --- | --- | --- |
| Expected read latency | `h × 1 ms + (1-h) × 11 ms` | Includes the cache check on both hit and miss. |
| Raw hot-set payload | `10M ÷ 5 × 10 KB ≈ 20 GB` decimal | Excludes keys, metadata, allocator fragmentation, and replicas; about 18.6 GiB. |
| DB reads per 100 app reads at 95% hits | `100 × (1 - .95) = 5` | Miss rate is the database's read share if every miss falls through. |
| DB reads per 100 app reads at 90% hits | `100 × (1 - .90) = 10` | A five-point hit-rate loss doubles miss traffic. |
| Read latency at 80% hits | `.8 × 1 + .2 × 11 = 3 ms` | More misses increase both average time and database work. |
| Read latency at 95% hits | `.95 × 1 + .05 × 11 = 1.5 ms` | Illustrative expected value, before queueing/network overhead. |

Alert on database miss QPS, p95/p99 latency, evictions, memory pressure, hot keys, and cache errors. Hit rate by itself can hide a harmful shift in request volume.

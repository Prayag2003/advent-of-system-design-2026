# Day 3: Design a Product Cache for Sale Traffic

A shop's database slows down when a sale starts. Design a cache layer that serves popular product data quickly, keeps price updates durable, protects shoppers' private carts, and avoids sending a surge of cache misses to the database.

**Day 3 files:** [Cache Atlas video roadmap](roadmap/index.html) · [Interactive cache lessons](interactive/index.html) · [Design decisions and trade-offs](03_solution.md) · [Interview discussion](02_INTERVIEW_QA.md)

**Recording:** [Edited episode, covers, and post description](media/README.md#episode-exports). The [episode playbook](../docs/EPISODE_PLAYBOOK.md) captures the reusable workflow from Day 3.

**Local video:** [Checkpoint MP4s](media/README.md) cover each eviction policy, the hot-key problem, and the other stops in the [editable strategy project](video-projects/day-03-strategy-clips/README.md).

**OBS recording:** Use the [rounded-square camera mask](media/OBS-Rounded-Square-Mask.png) in **Image Mask/Blend** with **Alpha Mask (Alpha Channel)** selected and **Stretch Image** turned off.

## 1. Problem and given data

The request path is **Shoppers → App servers → Cache**, with the database behind the cache on a miss. The prompt specifies:

| Input | Value |
| --- | ---: |
| Products | 10,000,000 |
| Demand distribution | One fifth of products receive nearly all views |
| Cached product page | About 10 KB |
| Cache read | About 1 ms |
| Database read | About 10 ms |
| Cache hit rate | 96% |
| Product price changes | A few times per day; a change must not be lost |
| Shared assets | Product images and scripts are the same for everyone |
| Personalization | Product pages show each shopper's cart |

The prompt gives no total request rate, write volume, memory limit, freshness SLA, or database capacity target. Calculations below use the stated hit rate and assume the 10 KB is the **shareable product payload**. If it includes a shopper-specific cart, cache product and cart fragments separately; do not share-cache the rendered page as one value.

## 2. Requirements

### Functional

- Serve product details quickly, using the cache on the read path and the database on a miss.
- Persist price changes durably before acknowledging success, then invalidate or version out cached product data.
- Cache shared product content and static assets where reuse is high.
- Render each shopper's cart using user-scoped data; never return one shopper's cart to another.
- Expire or refresh cached values and remove entries under memory pressure.

### Non-functional

- **Latency:** target cache hits near the stated 1 ms cache lookup; quantify miss-path and expected latency.
- **Durability:** cache loss must not lose an acknowledged price change; the database is the source of truth.
- **Freshness:** bound stale product/price data, including when invalidation is delayed or lost. Exact freshness target is unspecified.
- **Scalability:** handle a highly skewed hot set and a sale-driven shift in popularity; avoid a miss stampede.
- **Isolation:** shared caches must not leak cart, account, or other personalized fields.
- **Availability:** a cache outage should degrade performance, not correctness; protect the database during fallback.

## 3. Workload and assumptions

1. **Cache-aside** is the default for product records: app reads cache, falls back to database on a miss, then populates the cache.
2. Price updates commit to the database before the app reports success. The app then invalidates the relevant cache key. For a strict freshness SLA, use durable invalidation or versioned keys as well as a TTL.
3. The 96% hit rate describes product reads. It does not imply that 96% of all app requests or cart operations hit cache.
4. The one-fifth hot set is modeled as 2 million products, each with a 10 KB shareable payload. Memory estimates are raw decimal bytes and exclude overhead.
5. The prompt's 1 ms and 10 ms are read latencies; miss latency includes both sequential lookups. Network, queueing, serialization, and cache fill are omitted.
6. No peak factor can be calculated without request volume. Sale traffic and a cache cold start still require load testing and database protection.

## 4. Back-of-the-envelope

| Estimate | Calculation | Result |
| --- | --- | ---: |
| Miss-path read time | `1 ms cache + 10 ms database` | `≈ 11 ms` |
| Expected read time at 96% hit rate | `.96 × 1 ms + .04 × 11 ms` | `≈ 1.4 ms` |
| Hot products | `10,000,000 ÷ 5` | `2,000,000` |
| Raw hot-set payload | `2,000,000 × 10 KB` | `20,000,000 KB = 20 GB` decimal (≈ 18.6 GiB) |
| Database reads at 96% hits | `1 - .96` | `4% of product reads`, if every miss falls through once |
| Database read change if hit rate falls 95% → 90% | `10% misses ÷ 5% misses` | `2×` database reads at the same app request rate |

The 20 GB figure is a lower bound for the described hot payload, not a node-size recommendation. Add cache keys, object/index metadata, allocator fragmentation, replication, non-hot entries, and headroom. The 1.4 ms value is an expected mean, not a p95/p99 guarantee.

## 5. API and data model sketch

These are proposed interfaces because the prompt does not specify an existing product API.

```http
GET /v1/products/{product_id}
```

Return shared product details and price. The app composes this with the authenticated shopper's cart response or cart fragment.

```http
PATCH /v1/products/{product_id}/price
Content-Type: application/json

{"price": 89.00, "currency": "USD"}
```

Commit the price update to the database before returning success. Then invalidate the product cache or publish a version change. Return an error if the durable write fails; do not claim the price was saved.

**Minimum data model:**

- `Product(product_id, title, description, price, currency, image_version, updated_at, version)` in the database.
- Cache key `product:{product_id}` → shared product fields, source version, and cache expiry metadata. Invalidation removes this key after a committed update; versioned keys are an option when the app can reliably identify the current version.
- `Cart(user_id, items, updated_at, version)` in durable storage; optional cache key `cart:{user_id}` with private access and explicit durability semantics.
- Static assets use content-versioned URLs so browser/CDN copies can have long TTLs without silently serving changed bytes.

## 6. High-level design

```mermaid
flowchart LR
  Shopper[Shopper browser] -->|Product page request| App[App servers]
  Shopper -->|Versioned image / script| CDN[Browser cache / CDN]
  App -->|Read product key| Cache[(Shared product cache)]
  Cache -->|Hit| App
  Cache -->|Miss| App
  App -->|Load on miss| DB[(Product database)]
  DB -->|Product + version| App
  App -->|Populate with TTL| Cache
  App -->|User-scoped cart read| Cart[(Cart store)]
  App -->|Shared product + private cart| Shopper
  Admin[Catalog admin] -->|PATCH price| App
  App -->|Commit new price + version| DB
  DB -->|Commit result| App
  App -->|Acknowledge after commit| Admin
  App -. invalidate / version event .-> Cache
```

### Component responsibilities

1. **Browser cache / CDN:** serve versioned public images and scripts close to shoppers. Use cache headers appropriate to asset versioning. Do not put personalized cart responses in a shared CDN cache.
2. **App servers:** compose product and cart data, own cache-aside behavior, apply authorization, and return responses. Keep user-specific fragments out of shared product cache values.
3. **Shared cache:** store hot product records used by all app instances. It is disposable acceleration, not the source of truth. Use TTL, an eviction policy, and request coalescing for hot misses.
4. **Product database:** durable owner of catalog and price values. A confirmed price update must commit here before success is returned.
5. **Cart store/cache:** hold data keyed and authorized by shopper identity. Cart persistence requirements are not given; if the cart must never lose updates, do not rely on an evictable cache as its only store.
6. **Invalidation/version event path:** remove or supersede product cache values after a committed price update. Durable delivery or versioned keys reduce the risk of a lost invalidation.

## 7. End-to-end request journeys

### Read a product page

1. Browser requests the product page. A versioned image or script may be served directly from browser cache/CDN.
2. The app requests `product:{id}:v{version}` from the shared cache.
3. **Hit:** app receives shared product fields and avoids a database read.
4. **Miss:** app reads the product database, returns the product, and fills the cache with an expiry. Concurrent misses for the same hot key share one rebuild.
5. The app reads the authenticated shopper's cart from a user-scoped store/cache and composes the personalized response.

### Change a product price

1. Catalog admin sends a price update.
2. App validates it and commits the new price/version to the database.
3. Only after commit succeeds does the app acknowledge the change.
4. App invalidates the old cache key or publishes a version change. If invalidation delivery is asynchronous, bounded TTL/version checks define the stale-data window.
5. Next product read repopulates the current version. If the database write fails, return an error and do not update the cache as if durable state changed.

### Cache miss during a sale

One request becomes the loader for a missing hot key; other requests wait briefly for that same result. Apply concurrency limits or admission control to cache fills. If the cache is unavailable, fall back to the database only while its capacity allows; otherwise shed or defer work instead of creating an uncontrolled overload.

## 8. Cache patterns and policy choices

### Write patterns

| Pattern | Flow | Fit and trade-off |
| --- | --- | --- |
| **Cache-aside** | App writes DB, invalidates cache; later read fills it | Good default for product data. Invalidation can lag or race; TTL/versioning is a backstop. |
| **Write-through** | Cache write path synchronously persists to DB before acknowledging | Keeps recently written data warm, at the cost of write latency and cache-path dependency. Success must mean durable DB commit. |
| **Write-around** | App writes DB and skips cache population | Avoids polluting cache with one-off writes; first subsequent read misses. Invalidate any pre-existing copy. |
| **Write-back** | Cache acknowledges first; DB persistence is deferred | Fast writes, but needs durable logging, replay, ordering, and recovery. A cache failure before flush can lose the latest write. |

For prices, use database-first cache-aside or a write-through path whose acknowledgment waits for durable database commit. Do not use volatile write-back as the only record of a confirmed price.

### Eviction

- **LRU:** removes the least recently used key; a practical fit when the hot set moves with the current sale.
- **LFU:** removes the least frequently used key; protects persistent favorites, but needs aging to forget yesterday's demand.
- **FIFO:** removes the oldest inserted key regardless of reads; simple but ignores popularity.
- **Random:** removes an arbitrary key; cheap but may discard a hot item.

Choose from observed access patterns. Monitor eviction rate and hit rate together; high churn may mean the cache is undersized or admission/TTL settings are poor.

## 9. Freshness, reliability, and operations

- **TTL:** bounds how long a cached value can remain without refresh. It cannot guarantee that a price changes everywhere immediately.
- **Invalidation:** delete the old key after a write; use a durable event, versioned key, or validation when a lost invalidation is unacceptable.
- **Jitter:** vary TTLs so keys loaded together do not all expire at once.
- **Request coalescing:** let one request rebuild a hot missing key while concurrent requests share its result.
- **Stale-while-revalidate:** serve a slightly old value while refreshing only if the product's price/display rules allow it.
- **Cache outage/cold start:** database remains correct but receives more traffic. Warm critical sale keys gradually and enforce database concurrency limits or load shedding.
- **Observe:** hit/miss QPS, database miss QPS, p50/p95/p99 latency, evictions/churn, memory/headroom, hot keys, invalidation lag/failures, stampede/coalescing counts, and cache errors.

## 10. Open questions and assumptions

- What freshness SLA applies to prices: immediate, bounded seconds, or eventual within a stated TTL?
- Can product descriptions and prices share a TTL, or do they need separate cache keys/policies?
- What is the total and peak read rate, and how much cache memory/replication is available?
- Is the 10 KB estimate for shared product content or a fully rendered page with the cart? This design assumes shared product content.
- Does the cart require durable writes and read-your-writes behavior? If so, what is its authoritative store?
- Are shoppers served from multiple regions, and how quickly must price invalidations propagate?
- Should a cache outage fall through to the database, or should the app shed requests at a defined overload threshold?

Continue with the [design trade-offs](03_solution.md), the [interview discussion](02_INTERVIEW_QA.md), or the [interactive cache lessons](interactive/index.html).

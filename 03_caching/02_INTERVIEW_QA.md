# Day 3: Cache Design Discussion

Use these prompts after the [interactive micro-lessons](interactive/index.html). They are practice for explaining trade-offs, not a copy of the scenario's quiz. Start with your own design, then compare with the [concept notes](03_solution.md).

## 1. What distinguishes cache-aside, write-through, write-around, and write-back?

Trace where each write goes and what survives a failure. Cache-aside writes the database then invalidates; write-through couples cache and durable write before acknowledgment; write-around writes the database but skips cache population; write-back acknowledges cache first and persists later, so it needs durability and replay to avoid losing acknowledged data.

## 2. An update commits, but some requests still see the previous value. Draw the race.

One possibility: app writes the database, another request misses and refills the old value before invalidation runs, then invalidation is delayed/lost. Discuss ordering, versioned keys or durable invalidation, and the product's tolerated stale window. TTL can cap the window but cannot guarantee immediate consistency.

## 3. Where should a product image, product record, hot configuration value, and shopper cart be cached?

Think from the shopper inward: browser for versioned static assets, CDN for public reusable content, app memory for tiny local hot data, shared cache for records all app servers need, database for durable truth. Keep the cart private or scope its key by authenticated user; don't put personal data in a shared page cache.

## 4. How would eviction behave when demand suddenly shifts?

LRU adapts to recent demand; LFU favors repeated demand but may need aging to forget an old spike. FIFO uses insertion age, and random eviction is cheap but can remove a hot key. Compare policies with measured hit rate, churn, and the shape of the hot set.

## 5. A popular key expires during peak traffic. What would you change first?

Coalesce identical concurrent misses so one rebuilds the key; spread expirations with jitter. If serving slightly stale data is acceptable, stale-while-revalidate can keep requests off the database during refresh. Consider rate-limited cache fills and database protection for cold starts.

## 6. How can a shared cache safely serve a page with both public and personal data?

Split the page into shared and user-specific fragments. Use broad cache keys only for public data; scope private keys by authenticated identity and enforce authorization. Set browser/CDN cache directives so private responses cannot be shared accidentally.

## 7. A dashboard says hit rate barely changed, but the database is overloaded. What else do you inspect?

Compare absolute miss QPS and total request volume, miss latency, hot-key concentration, database queueing, eviction/churn, cache-node errors, and fill concurrency. A stable percentage can hide a large increase in total requests.

# Day 1: URL Shortener: Interview Q&A

[← Back to the system design notes](01_README.md)

Answer each numbered question before reading the suggested answer. Adapt answers if the interviewer changes an assumption.

## 1. Which HTTP status should a short link return if every click must be counted?

**Use `302 Found` with a `Location` header.** It communicates a temporary redirect and is commonly used when the destination may change. A `301 Moved Permanently` may be cached by browsers or intermediaries, so later visits can bypass the shortener. A JavaScript redirect adds a page load and depends on script execution; `404` means no resource was found.

If every navigation must reach the service, control caching explicitly (for example, `Cache-Control: no-store`) and consider `302` caching behavior across clients and intermediaries. No design can count a click that never reaches the service. Clarify whether “click” means an attempted navigation, a request received, or a human visit; previews and bots also issue requests. For method-preserving redirects, discuss `307 Temporary Redirect` as appropriate.

## 2. How much storage do five years of links need?

**About 109.5 TB of raw link records**, using the prompt's 500 bytes per record and decimal units: `120M/day × 365 × 5 = 219B records`; `219B × 500 B = 109.5 TB`. Provision more for indexes, replication, backups, and headroom; estimate click-event storage separately.

## 3. What code-generation method guarantees uniqueness without checking the database first?

**Allocate a globally unique increasing ID, then encode it in Base62.** A central allocator can lease disjoint ID ranges (“blocks”) to app servers so each can issue IDs without a per-link coordination round trip. Persist allocator state and handle range exhaustion/restarts safely. Keep a database uniqueness constraint as a final guard.

Random short codes can collide (birthday paradox), so they need collision detection and retry. A timestamp in seconds collides for simultaneous creates. A truncated MD5 prefix can collide because truncation discards information. A full cryptographic hash still does not guarantee uniqueness.

Sequential IDs are guessable and reveal approximate volume. If enumeration or privacy is a concern, use a keyed permutation/obfuscation over IDs or a collision-managed random scheme; Base62 encoding is not encryption. A distributed ID generator is another option, with its own coordination, clock, and encoding considerations.

## 4. What is the shortest fixed Base62 code length for five years?

**7 characters.** Six characters represent about 56.8B values, below the 219B retained-link requirement; seven represent about 3.52T. This assumes IDs use the available space and no codes are reserved.

## 5. What does each component do?

| Component | Responsibility |
| --- | --- |
| Key/ID generator | Hands out unique IDs; Base62 turns each ID into a compact code |
| Database | Durable source of truth for code-to-destination mappings and expiry metadata |
| Cache | Serves frequently used mappings quickly; misses fall through to the database |
| Click queue | Buffers events for asynchronous counting and analytics |

The queue decouples redirect latency from analytics processing. Define durability and retry behavior: best-effort events can be lost, while durable queueing adds cost. Event IDs and idempotent processing prevent retries from double-counting. There is a trade-off between recording every received request and redirect availability/latency.

## 6. Order these reads from fastest to slowest.

**In-process memory → Redis over the network → local database SSD read → database read in another region.** Exact latency varies, but network distance and extra hops dominate. The process cache is fastest but limited and harder to invalidate; Redis is shared across service instances.

## 7. How do we handle millions of requests?

The stated average is roughly **42k redirects/sec**, before peaks. Scale stateless redirect servers horizontally behind load balancers; cache popular mappings; partition the mapping store by code; keep the redirect path to few hops; and use a durable queue plus asynchronous workers for click aggregation. Apply rate limits and monitor cache hit rate, tail latency, queue lag, database saturation, and errors. Plan for peaks and bursts, not just the daily average.

Caching hot links reduces database reads but creates invalidation and staleness questions. Set TTLs within the expiry policy; invalidate or version entries when links change or are revoked. A cache outage should degrade to the database with load shedding/rate limits to prevent a thundering herd.

## 8. How should expiration work?

Set `expires_at = created_at + 5 years` and check it on every resolution, including cache hits. TTL cleanup reclaims storage but is asynchronous in many databases, so it is not the correctness check. Expire or invalidate cache entries at the deadline. Decide whether expired links return `404` (absent) or `410 Gone` (known but expired), and whether tombstones remain to prevent code reuse. Do not recycle codes while stale caches, delayed events, or old links might refer to them.

## 9. What can go wrong with click counting?

Queues commonly provide at-least-once delivery, so consumers must deduplicate or use idempotent increments. Counts may be eventually consistent. Define whether bots, previews, retries, and repeated requests count; raw HTTP requests are not necessarily human clicks. Strict synchronous counting adds latency and can make analytics storage a redirect availability dependency.

## Follow-up questions

- Are destinations editable, and must changes take effect immediately?
- Is click counting approximate/eventually consistent or strictly exact?
- What peak read rate and geographic latency target should we design for?
- Are links public, private, authenticated, or campaign-scoped?
- How are malicious URLs detected and abuse reported?
- What does five-year retention mean for click events, backups, and deletion requests?
- Should clients use `302` or `307`, and what cache behavior is acceptable?

## 10. In the sale-email run, why are only 40% of clicks counted?

The service currently returns `301`, so browsers reuse the cached redirect for repeat visits. About 5.9k of 7.9k clicks/sec bypass the shortener; only 1.9k/sec reach app servers. Use `302` with an explicit cache policy so each navigation reaches the service and can be counted.

## 11. What changes meet the sale's click, latency, and capacity goals?

Use `302`, put a cache before the database, and scale app servers for the full 7.9k requests/sec. A 95% cache hit rate leaves about 395 database lookups/sec, within the 5k/sec database capacity. At 1.5k redirects/sec per app server, seven servers keep utilization under 80% (`7.9k / (7 × 1.5k) ≈ 75%`); the current three need four more. Measure the redirect latency at peak; the stated 8 ms is under 20 ms but must hold after the change. Ensure click-event acknowledgement reaches the 99% target.

The supplied prices imply roughly $1,031/month for seven app servers, the current database, and cache, assuming linear pricing. Since no budget ceiling is given, cost compliance is unresolved. If the budget is $492/month, the listed options cannot satisfy all targets together; increasing database capacity alone does not address the app-server bottleneck.

## 12. Match each component to its job.

| Component | Job |
| --- | --- |
| Cache | Serves hot links quickly |
| Key generator | Hands out unique short codes |
| Database | Durable home of every link |
| Click queue | Buffers click events to count later |

## 13. Order these reads from fastest to slowest.

**In-process memory → Redis over the network → database read from SSD → database read in another region.** Latency varies, but extra network distance and hops generally make each step slower.

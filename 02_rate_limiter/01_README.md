# Day 2: Designing a Rate Limiter

Design an API rate-limiting layer that contains scrapers without turning away paying customers, stays fast at high request rates, and remains safe when Redis fails.

**Day 2 files:** [Numbered interview Q&A](02_INTERVIEW_QA.md) · [Challenge solution](03_solution.md) · [Interactive rate limiting guide](interactive/index.html)

The interactive guide uses a smaller sizing example: 10 million requests/day ÷ 86,400 seconds/day ≈ 116 requests/s. At 10× average, plan for 1,200 requests/s, or 600 per gateway with two gateways and even routing. Size each gateway for the full peak so one can take over. A Redis check on every request would add about 1,200 operations/s. The sections below cover the original challenge workload.

## 1. Requirements

**Functional:** enforce limits by API key and optional account/route/IP/risk dimensions; allow controlled bursts; return `429` with retry guidance; detect bots; preserve customer fairness; keep enforcement alive through Redis failure; expose operational metrics.

**Non-functional:** at most 600 admitted requests per key in any rolling 60 seconds; at least 99.9% of valid paying requests admitted immediately; limiter decision at most 2 ms; high availability; horizontal scalability; safe state recovery; within budget. The scenario gives instance prices but no hard budget ceiling, so exact budget fit must be called out as unknown.

Rejected requests do not consume the legitimate customer's allowance. “Allowed” means forwarded to the origin; no queued wait of one second or more.

## 2. Workload and assumptions

| Input | Value |
| --- | ---: |
| Per-key limit | 600 requests / rolling 60 seconds |
| Paying app | 30 together every 4 seconds = 7.5/s = 450/min |
| Scraper | 500/s for 6 seconds every 2 minutes; begins 3 seconds before minute boundary |
| Gateways | 8; each key evenly distributed across them |
| Aggregate load | 140k requests/s, rising to 180k by 12:06 |
| Redis node | 100k commands/s, $115/month; 0.5 ms idle, >2 ms beyond 75% busy |
| Commands per decision | 1 for fixed/token/sliding-counter; 3 for sliding log |
| Failure | Redis unavailable 12:04:30–12:05:30, then returns empty |

Interpret “600 a minute” as a strict rolling 60-second limit. The challenge states gateways lose Redis at 12:04:30; the safe design must already maintain local guard state then. If “local state starts empty” means a cold start precisely at outage time, enforcing prior usage is impossible without another durable state source; see assumptions and Q&A.

## 3. Back-of-the-envelope

| Estimate | Calculation | Result |
| --- | --- | ---: |
| Per-gateway load at 12:04 | `140k / 8` | `17.5k req/s` |
| Per-gateway load at 12:06 | `180k / 8` | `22.5k req/s` |
| One-command Redis checks at peak | `180k × 1` | `180k commands/s` |
| Nodes at nominal capacity | `ceil(180k / 100k)` | 2 (90% busy; beyond stated latency knee) |
| Nodes at ≤75% busy | `ceil(180k / 75k)` | 3, about `$345/month` |
| Sliding-log commands | `180k × 3` | `540k commands/s` |
| Sliding-log nodes at ≤75% | `ceil(540k / 75k)` | 8, about `$920/month` |

Three token-bucket Redis nodes run around 60k commands/s each (60%); add capacity for skew and failover. Sliding log's theoretical 8-node design has almost no headroom. Two nodes meet raw throughput but miss the latency target under the stated load curve.

### State storage

Let `K` be active API keys. A sliding log stores up to 600 timestamps/key/window: at 8 bytes/timestamp, raw state is `4.8 KB × K`, before sorted-set/object overhead (4.8 GB raw for 1M keys). A token bucket stores a balance and last-refill time; at an illustrative 64 bytes/key, Redis is `64 × K` bytes raw (64 MB for 1M keys), before implementation overhead/replicas. With one local bucket/key on each of 8 gateways: `8 × 64 × K` = 512 MB raw at 1M keys. Measure real in-memory map overhead. The number of active keys and gateway memory budget are unspecified.

## 4. API, status, and state

Return `429 Too Many Requests` for a client quota, with `Retry-After` and remaining/limit/reset headers where appropriate. Use `503 Service Unavailable` for a service-wide inability to serve, not for an individual key's quota. SDKs should honor retry guidance and use exponential backoff with jitter.

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 2
RateLimit-Limit: 600
RateLimit-Remaining: 0
Content-Type: application/problem+json

{"type":"rate_limit_exceeded","message":"Request limit reached. Retry shortly."}
```

State: `BucketState(subject_id, policy_id, tokens, last_refill_at, policy_version, expires_at)`. Use authenticated identity (tenant/key/route); never put raw secrets in keys or logs. Refill from monotonic elapsed time and make shared bucket updates atomic.

## 5. High-level design

```mermaid
flowchart LR
  C[Client / scraper] --> E[WAF, DDoS and bot signals]
  E --> LB[Load balancer: even spread]
  LB --> G[8 stateless API gateways]
  G --> A[Authenticate key, select policy]
  A --> L[Local per-key token buckets\npartitioned hard guard]
  L -->|allow immediately| API[Origin API]
  L -->|deny| R[429 + Retry-After]
  G -. config and optional shadow checks .-> Redis[(Redis cluster\nnot sole safety gate)]
  G --> T[Async batched metrics]
  T --> Q[(Telemetry stream)] --> D[Bot analytics / dashboards]
```

1. **WAF / edge:** absorb volumetric attacks; inspect reputation, signatures, and behavior before requests reach application gateways.
2. **Load balancer:** the given even distribution enables partitioned per-gateway quotas. Uneven routing remains safe but may reject early and waste another gateway's spare allowance.
3. **Gateway:** authenticate, choose policy, run the constant-time local check, forward allowed requests, and rapidly reject excess.
4. **Local limiter:** always-on safety gate; hold compact per-key bucket state. Redis loss or empty recovery cannot reset it. Keep idle state only as long as policy requires; do not evict active state casually.
5. **Redis:** distribute policy/config and optional shadow metrics or shared state. A Redis-authoritative per-request check is an alternative, but its nodes, command rate, latency knee, and cold recovery matter.
6. **Telemetry:** aggregate asynchronously; analytics is not on the allow path.
7. **Origin:** add concurrency/load shedding as defense in depth.

## 6. Algorithms

| Algorithm | Mechanism | Strength | Weakness / fit |
| --- | --- | --- | --- |
| **Fixed window** | Atomic counter reset on interval boundary. | Tiny state, one command, simple. | Up to 1,200 in a few seconds across a minute boundary for a 600/min cap. Not suitable for strict rolling limits; fine for coarse quotas. |
| **Sliding-window log** | Store timestamps; remove older than 60s; count remaining. | Exact rolling window. | O(requests) state (up to 600 timestamps/key), cleanup and multiple operations; prompt says 3 commands/check. Accurate but costly here. |
| **Sliding-window counter** | `current + previous × (1 - elapsed/window)` estimate. | Smooths fixed-window edges with compact state and usually one atomic op. | Approximation; request distribution inside prior bucket is unknown. Useful for abuse control where small error is acceptable, not a hard proof. |
| **Token bucket** | Refill at rate `r` to burst capacity `B`; consume one per allowed request. | O(1), controlled burst, low storage/latency. | Distributed updates need atomicity or safe quota partitioning. Must tune `B + 60r ≤ 600` for a strict 60s ceiling; `B=600, r=10/s` can allow 1,200 in a 60s span. |
| **Leaky bucket** | Queue and drain at fixed rate, or use a virtual queue and reject excess. | Smooths load to a steady downstream rate. | Waiting can harm latency; queue must be tiny/bounded and may violate the no-1s-wait condition. A virtual queue rejects instead of buffering. |

### Chosen local token-bucket budget

Across the eight gateways, give each key a local bucket **per gateway** with capacity `B=4` and refill `r=71/60 ≈ 1.1833 tokens/s`. For any 60-second interval, one gateway admits no more than `4 + 60 × 71/60 = 75`; the sum over eight is `8 × 75 = 600`. Even if all buckets start full, the rolling limit holds.

The paid burst is 30 requests evenly spread: each gateway sees 3 or 4. Its bucket holds 4, and receives about 4.73 tokens every 4 seconds (capped at 4), so the specified burst passes immediately. Paid rate is 450/min, below the hard ceiling. If a gateway gets more than 4 of a burst, it may reject early; the stated even-spread assumption avoids that. Never change partition count by minting fresh local quotas mid-window.

![A full four-token bucket admits four rapid requests and returns HTTP 429 on the fifth.](assets/token-bucket.png)

Each green dot is a token left **after** the request. A fifth request to this gateway gets a `429` if it arrives before the next whole token is available.

## 7. End-to-end request / response journey

1. Client sends an authenticated request; edge applies broad DDoS and bot signals.
2. Gateway verifies the key and resolves tenant tier, route class, and policy version.
3. It selects the local `(key, policy)` bucket and refills from monotonic time.
4. In one in-process atomic operation, consume a token if available. Forward immediately; emit async/batched telemetry.
5. If empty, respond `429` immediately with retry guidance. Do not make the customer wait for a distant limiter or telemetry store.
6. Redis healthy: refresh config and optionally compare shadow counts. If Redis is chosen as the decision authority in another design, use one atomic Lua/transactional script per check; GET then SET races under concurrency.
7. Redis fails: the already-running local hard guard continues. Do not switch from Redis-only state to empty fallback buckets.
8. Redis returns empty: do not interpret missing state as permission to reset the quota. Keep local enforcement authoritative while Redis warms.
9. Monitor decisions, p95/p99 decision latency, local key cardinality/evictions, Redis health, per-gateway skew, and paid false-positive rate.

```mermaid
sequenceDiagram
  participant C as Client
  participant W as Edge WAF
  participant G as Gateway
  participant L as Local token bucket
  participant R as Redis (config/shadow)
  participant O as Origin
  C->>W: HTTPS request + API key
  W->>G: Forward with risk signals
  G->>G: Authenticate and select policy
  G->>L: Atomic refill/check/decrement
  alt Token available
    L-->>G: Allow
    G->>O: Forward immediately
    O-->>G: Response
    G-->>C: API response + rate headers
    G-->>R: Optional batched telemetry/config sync
  else No token
    L-->>G: Deny
    G-->>C: 429 + Retry-After
  end
  Note over L,R: Redis failure or empty recovery does not erase local hard limits
```

## 8. Bot/spam protection without harming payers

- Use multiple dimensions: account/key and route for fairness; IP/network, device/session, reputation, and behavior for abuse. IP alone is weak (NAT and IPv6 matter).
- Keep a hard per-key cap and isolate suspicious sources with their own sub-limits; reserve predictable burst budget for verified app traffic. Rejected bot requests do not consume the legitimate client's tokens.
- Combine rate limits with WAF/DDoS controls, bot signatures, velocity and request-pattern detection, risk-based challenges, and progressive throttling/blocking.
- Watch paid false positives and provide support/temporary override paths. Do not add long waits: return a fast `429`.
- If scraper and legitimate app use the same key and are otherwise indistinguishable, no system can both tell them apart and honor one shared 600 cap. Add a reliable identity signal or separate credentials/quota.

## 9. Redis failure: fail open or closed?

**Fail open** admits when the limiter cannot decide: better request availability, riskier for the origin and abuse. **Fail closed** rejects: safer for capacity, can make Redis incidents customer outages. For this workload, neither Redis-only policy meets all goals. Keep local bounded buckets active continuously; Redis is configuration/telemetry or a non-authoritative assist. On Redis outage, keep local state. When Redis returns empty, do not grant a fresh minute's quota.

| Failure | Response |
| --- | --- |
| Redis unreachable | Continue the local per-key hard guard; flag degraded mode. |
| Redis empty on recovery | Warm it from safe state/config; never add allowance from missing data. |
| Gateway restart | Restore local state or use a conservative restart policy; a cold gateway that forgets past admissions cannot guarantee an exact rolling cap. |
| Local memory pressure | Evict only safely idle keys; active-state loss must fail conservatively or use durable state. |
| Clock jump | Use monotonic time; clamp refill deltas. |
| Traffic skew/routing change | Preserve conservative cap; coordinate policy epoch changes without duplicating tokens. |
| Origin overload | Shed load / return service-level `503`; keep `429` for client quota. |

The challenge's explicit Redis outage is safe if the gateways remain running and the local guard has been active. If “local counters start empty” means they are created only after Redis fails, it is impossible to know requests from the previous 60 seconds; strict guarantee needs continuously maintained or durable state. State this limitation in an interview.

## 10. Open questions

- Is the limit rolling 60 seconds, fixed calendar minute, or a rate-plus-burst contract? We use rolling.
- Does the scraper share a paid customer's key? What distinguishes its requests?
- Does 2 ms cover only limiter computation or include gateway/network latency?
- How many active keys and how much memory per gateway?
- Can gateways restart during Redis outage? Is local disk/journal allowed?
- What is the actual monthly budget ceiling? No ceiling is supplied.
- Is 99.9% measured against ground-truth paying requests or all requests?

## 11. Further reading

- [Stripe: Scaling your API with rate limiters](https://stripe.com/blog/rate-limiters)
- [Cloudflare: Counting things, a lot of different things](https://blog.cloudflare.com/counting-things-a-lot-of-different-things/)
- [Interactive rate limiting guide](interactive/index.html)

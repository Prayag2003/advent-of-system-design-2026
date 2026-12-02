# Day 2: Designing a Rate Limiter: Interview Q&A

[← Back to the design notes](01_README.md) · [→ Direct solution](03_solution.md)

Try each question before expanding its answer. Keep the invariant, assumptions, and trade-off visible.

## 1. What are the functional and non-functional requirements?

**Functional:** identify a caller, apply its quota, allow or reject requests, communicate retry timing, detect abuse, and expose metrics. **Non-functional:** low latency, high availability, no more than the agreed quota, scale, fair treatment of paying customers, safe failover, and affordable state. Clarify rolling versus fixed window and what counts as a request.

## 2. Why return HTTP 429?

Use **`429 Too Many Requests`** when this caller exceeded a quota. Include `Retry-After` and remaining/reset information when safe. Use `503` for service-wide capacity/availability problems. Clients should use jittered backoff.

## 3. How do you size the request path?

At peak, 180k requests/sec across eight gateways is **22.5k/sec per gateway**. A single Redis command per check needs 180k commands/sec; two 100k nodes are 90% utilized and cross the stated >2 ms knee. Three nodes provide about 60k commands/sec each (60% utilization) and cost $345/month. Sliding log's three commands/check is 540k commands/sec; eight nodes at 75% cost $920/month. Add failover headroom.

## 4. How much state is required?

For `K` active keys, a token bucket at an assumed 64 bytes/key costs about `64K` raw bytes in shared state, or `8 × 64K` across eight local gateways. At 1M keys that's 64 MB shared or 512 MB local before map/object overhead. A 600-timestamp sliding log at 8 bytes/timestamp uses 4.8 KB/key raw (4.8 GB per million keys) before sorted-set overhead. Measure real memory; active key count is unspecified.

## 5. Explain the fixed-window counter.

Increment one counter per key per fixed interval and reset/expire it at the boundary. It's cheap and easy to implement atomically, but permits nearly twice the quota across adjacent windows. Not appropriate for a strict rolling 60-second cap.

## 6. Explain the sliding-window log.

Keep each request timestamp, discard entries older than 60 seconds, and admit only when fewer than 600 remain. It is exact for a rolling window but memory and update work grow with request volume; this prompt assigns three commands per check.

## 7. Explain the sliding-window counter.

Store current and previous bucket counts and estimate `current + previous × (1 − elapsed/window)`. It smooths fixed-window edges using compact state, often one atomic operation. It is an estimate because it does not know when requests inside the previous bucket occurred; don't claim a strict exact bound from it.

## 8. Explain token bucket.

Refill tokens at rate `r` up to capacity `B`; an accepted request consumes one token. It is O(1), compact, and supports bursts. The maximum admitted in a window of duration `T` is bounded by `B + rT`; therefore require `B + 60r ≤ 600` for this challenge. State shared across processes needs atomic updates or a safe partition.

## 9. Explain leaky bucket.

A queue drains at a steady rate, smoothing bursts. A virtual queue instead tracks backlog and rejects when it exceeds a threshold. Real waiting can violate the no-one-second-wait condition and hurts paid traffic; use a small bounded queue only if semantics allow, and prioritize fairly.

## 10. In-process gateway counter or Redis counter?

**In-process:** fastest and survives a Redis outage while the process stays up; but each gateway sees partial traffic, state is lost on restart, and skew can underuse or over-admit unless quotas are partitioned safely. **Redis:** shared, consistent atomic decision across gateways; adds network latency, a dependency, cost, and a hot path that must handle 180k commands/sec. A hybrid can keep an always-on local safety budget and use Redis for policy/config or non-authoritative aggregation.

## 11. What happens when Redis fails and returns empty?

Do not blindly fail open or close. Keep a continuously active local hard guard and reject only traffic that exhausts its small partitioned budget. Redis recovery with empty keys must not mint a new 600-request allowance; warm state behind the local guard. If local state is also freshly empty at the outage moment, the system cannot know what passed in the preceding minute. Strict enforcement needs continuously maintained or durable state. This scenario assumes gateways stay running and have already tracked local usage.

## 12. Does the proposed token bucket pass the 600/60 cap?

With eight evenly used gateways, give each key a bucket on each gateway with `B=4`, `r=71/60`. Each local bucket allows at most `4+71=75` in 60s; the total is at most `8×75=600`, even if all start full. A normal 600-capacity, 10/sec-refill bucket does not pass: its envelope permits up to 1,200 in 60s.

## 13. Will the paying customer's bursts pass?

30 requests arrive together every 4 seconds, or 450/minute. Evenly distributed means 3–4 reach each gateway. Capacity 4 accepts the burst, and 4 seconds replenishes about 4.73 tokens (capped at four). It passes without queueing under the stated routing. Verify with actual routing and jitter; uneven bursts can cause local false rejection even while another gateway has spare quota.

## 14. How do you stop scraper traffic without penalizing paying customers?

Use layered identity and risk signals: API key/account, route, IP/network, device/session, reputation, and behavior. Give trusted app traffic its own reservation/sub-limit while retaining the hard per-key cap; give suspicious sources a stricter budget and fast `429`. Rejected bot attempts should not consume the customer's reserved bucket. If scraper and payer are indistinguishable under the same key, no limiter can separate them; provision another identity signal or credential.

## 15. What should an API gateway do end to end?

Authenticate; resolve tier/policy; select local/shared bucket; refill and atomically consume; forward immediately if permitted; otherwise return 429 and retry guidance; emit telemetry asynchronously. Monitor decision tail latency, rejection and false-positive rates, key cardinality, gateway skew, Redis health, and origin load.

## 16. Why not simply keep a queue?

A queue can smooth short bursts but adds waiting and can turn overload into unbounded latency/memory use. The challenge says a request delayed one second or more does not count as a successful pass; reject excess quickly, or use a tightly bounded queue only if the product explicitly accepts that delay.

## 17. Can you prove the design is within budget?

Not from the given data: no monthly ceiling is stated and gateway costs are absent. We can say three Redis nodes are about $345/month for one-command checks at the stated utilization target; eight for sliding-log checks are about $920/month. Ask for the cap, or state the design's conditional price.

## 18. How do you test the minute-boundary scraper?

Replay requests beginning at `:57` for six seconds, spanning the boundary; inspect every rolling 60-second interval rather than calendar counters. Test token exhaustion/recovery, all gateways evenly and skewed, Redis loss/recovery-empty, paid bursts, retries, and gateway restart separately. The boundary test exposes fixed-window double allowance.

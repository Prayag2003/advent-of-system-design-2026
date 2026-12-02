# Day 2: Rate Limiter: Solution

[← Design notes](01_README.md) · [← Numbered interview Q&A](02_INTERVIEW_QA.md)

## 1. Design choice

Use **always-on per-gateway in-memory token buckets** as the hard admission guard, partitioned conservatively across the 8 evenly receiving gateways. Use Redis for policy distribution and optional shadow/aggregated metrics, not as the only source of enforcement state. This removes Redis from the latency-critical decision and prevents its empty recovery from resetting the hard cap.

For each API key on each gateway: burst capacity `B=4`, refill `r=71/60 ≈ 1.1833 tokens/sec`. One gateway can admit at most `4 + 71 = 75` requests in any 60 seconds. Across eight gateways, `8 × 75 = 600`. Buckets may start full and still satisfy the invariant.

A 30-request paying burst evenly distributed gives 3–4 requests per gateway. Each bucket holds 4, and refills about 4.73 tokens every 4 seconds; the stated 450 requests/minute therefore passes immediately, while scraper excess is rejected without queueing. If bot and payer share the same key, add trusted source identity and sub-budgets; if indistinguishable, the goals conflict.

## 2. Capacity and monthly Redis cost

At peak 180,000 requests/sec, one Redis command/check is 180k commands/sec. Three nodes at 100k commands/sec each cost **$345/month** and average about 60% utilization, below the stated 75% latency knee. Two nodes cost $230 but run at 90%, where checks exceed 2 ms. Sliding log at 3 commands/check needs `540k commands/sec`, or 8 nodes at ≤75% utilization, costing about **$920/month** before failover headroom. Local checks avoid this Redis hot-path cost; gateway memory/compute cost is not provided.

If a local bucket consumes an illustrative 64 bytes, eight gateways need `8 × 64 × K` bytes for `K` active keys (512 MB raw at 1M keys, plus runtime map overhead). A 600-event sliding log uses about `4.8 KB × K` raw at 8 bytes per timestamp, plus much more index/object overhead. Active-key count is missing, so state capacity needs a measured key cardinality.

**Budget note:** the prompt supplies $115 per Redis node but no maximum monthly spend. We can price the Redis options; we cannot honestly claim any one is “within budget” without the ceiling.

## 3. Why not use a fixed window or ordinary 600-token bucket?

A fixed minute counter may allow 600 requests just before a minute boundary and another 600 just after it. A standard token bucket with burst 600 and refill 10/s can likewise allow up to 1,200 in some 60-second span. Strict rolling 600 requires a sliding log, conservative partition, or token-bucket parameters satisfying `B + 60r ≤ 600`.

## 4. Redis outage and recovery

Local buckets remain active through Redis's one-minute outage. Do not fail open with no cap, fail closed on every paid request, or initialize empty local counters only after failure. Redis coming back empty does not reset the local gate. Repopulate it asynchronously without minting allowance. If gateways also restart and lose state, exact rolling enforcement requires a durable journal or another surviving state source; otherwise only a conservative degraded policy is possible.

## 5. HTTP result

Allowed requests proceed immediately. Over-limit API-key requests receive `429 Too Many Requests`, `Retry-After`, and remaining/reset headers. Use `503` for service-wide overload or an inability to serve, not a client's exhausted quota.

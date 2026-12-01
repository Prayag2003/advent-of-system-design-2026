# Day 1: URL Shortener: Solution

[← README: design notes](01_README.md) · [← Numbered interview Q&A](02_INTERVIEW_QA.md)

This file answers the core questions from the original Day 1 prompt as one concise solution. See the README for the detailed HLD and end-to-end journeys; use the Q&A file for interview practice.

## 1. Back-of-the-envelope capacity

Given 120 million new links/day, a 30:1 read/write ratio, five-year retention, and approximately 500 bytes per stored link:

| Measure | Calculation | Estimate |
| --- | --- | ---: |
| Average create rate | `120M / 86,400` | `≈ 1,389 writes/sec` |
| Reads/day | `120M × 30` | `3.6B` |
| Average redirect rate | `3.6B / 86,400` | `≈ 41,667 reads/sec` |
| Links retained | `120M × 365 × 5` | `219B links` |
| Raw mapping storage | `219B × 500 B` | `109.5 TB` decimal (`≈ 99.6 TiB`) |

Storage excludes indexes, replication, backups, database overhead, and click events. These are average rates; capacity needs an agreed peak factor and allowance for campaign bursts.

## 2. Functional and non-functional requirements

**Functional:** create a short link from a long URL; resolve the code and redirect; count clicks; retain links for five years and expire them.

**Non-functional:** unique codes; durable mappings and click records; low-latency, highly available redirects; scale beyond the estimated average load; protect users and the service from malicious destinations and creation abuse.

Clarify whether a “click” means every HTTP request or a human visit, and whether counts must be exact or can be eventually consistent. Crawlers and link previews also make requests.

## 3. Redirect status and click counting

Return **`302 Found` with a `Location` header** for a temporary redirect. A `301 Moved Permanently` can be cached, causing later visits to bypass the shortener. A JavaScript redirect requires an extra page load and script execution. `404 Not Found` is for an unknown code, not a valid redirect.

Set an explicit cache policy such as `Cache-Control: no-store` when each navigation must reach the service. Queue a click event on the redirect path and aggregate asynchronously. A strict guarantee that every received request is counted may require durable queue acknowledgement before responding, which adds latency and can reduce redirect availability.

## 4. Short-code generation and length

Use a **globally unique numeric ID allocator** that leases disjoint blocks to application servers, then Base62-encode each ID. The block approach avoids a database lookup or central coordination call for every generated code; retain a unique database constraint as a final guard.

Random codes and truncated hashes can collide and require collision detection/retry. Timestamp seconds collide when multiple links are created in the same second. Base62 encoding is not encryption, so obfuscate sequential IDs if enumeration is a concern.

For 219B retained links, fixed-length Base62 needs **7 characters**: `62^6 ≈ 56.8B` (too small), while `62^7 ≈ 3.52T` (enough).

## 5. Serving millions of redirect requests

The estimated average is about **42k redirects/sec**. Scale stateless redirect servers horizontally behind load balancers; cache hot code-to-URL mappings; partition the durable mapping store by code; and use a durable click queue with asynchronous, idempotent consumers. Track tail latency, cache hit rate, database saturation, queue lag, and error rates. Plan for peak traffic, hot links, cache failure, and bursts; use load shedding/rate limits to protect the database during degradation.

## 6. Expiration

Store `expires_at = created_at + 5 years` and enforce it on every lookup, including cache hits. Database TTL cleanup can reclaim space later, but asynchronous cleanup must not decide whether a link is valid. Expire/invalidate cache entries consistently. Choose `410 Gone` for a known expired link or `404` if expired links are treated as absent. Keep tombstones or avoid code reuse long enough to prevent stale caches and old links from resolving to a different destination.

## 7. Sale-email scenario: 99% counted, under 20 ms

The run shows **7.9k clicks/sec**, of which **5.9k/sec** are repeat visits currently served from browser cache after a `301`; about **1.9k/sec** reach the app. That leaves only **40% counted** (2.1M of 5.3M), so the current setup misses roughly 60%.

1. Change the short-link response to **`302 Found`** and set an explicit non-cacheable redirect policy for this measurement requirement. This makes repeat navigations reach the service, instead of being satisfied by the browser's cached permanent redirect.
2. Add the **cache in front of the database**. At 95% cache hits, 7.9k requests/sec produce about **395 database lookups/sec**, well below the stated 5k/sec capacity. Cache lookups still reach the app, so they can be counted and redirected.
3. Scale app capacity for the full incoming rate. At 1.5k redirects/sec per app server, 7.9k/sec requires `ceil(7,900 / 1,500) = 6` servers just to stay below nominal capacity. To keep utilization below 80%, provision `ceil(7,900 / (1,500 × 0.8)) = 7` servers. The current three-server tier therefore needs **four additional servers** for the stated target, absent another throughput improvement.
4. Keep click event publication fast and durable; async workers can aggregate later. Verify at least 99% of requests produce an acknowledged event and redirect p95/p99 remain under 20 ms in the sale peak. The provided 8 ms redirect time is within target, but must be re-measured at 7.9k/sec after changing redirect behavior and load.

**Budget caveat:** the figures show a $492/month current setup, +$115/month for cache, and $106/month per added app server. Seven servers plus cache would be approximately `$492 + $115 + (4 × $106) = $1,031/month`, assuming listed prices add linearly and current $492 includes three app servers and the database. The scenario does not state a maximum budget, so this configuration cannot be claimed to be “within budget” without that limit. If $492 is the hard cap, the stated capacity and 99% target cannot both be met with these listed options; negotiate budget or a more cost-effective app-server design. A larger database is unnecessary for this scenario and costs more while leaving the app-server bottleneck unresolved.

## 8. Component matching and read latency

| Component | Job |
| --- | --- |
| Cache | Serves hot link mappings quickly |
| Key generator | Hands out unique short codes |
| Database | Durable home of link mappings |
| Click queue | Buffers click events for later counting |

Typical read order, fastest to slowest: **in-process memory → Redis over the network → local database SSD read → database read in another region**. Exact latency depends on implementation and network placement.

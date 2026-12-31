# Day 14 · Web Crawler

[Interview questions](02_INTERVIEW_QA.md) · [Core answers](03_solution.md) · [Slide deck](dist/web-crawler/index.html) · [Animated diagrams](media/README.md)

## Problem

A search startup starts from seed URLs and wants to refresh a public-web corpus every 30 days. A small site can tolerate roughly one request per second, while the crawler needs thousands of pages per second across all sites. A calendar can generate links indefinitely, and one article can appear under many URLs. The design must decide what to crawl, when to fetch it, and what to keep.

## Requirements

### Functional

- Enqueue seed URLs, fetch allowed public pages, extract discovered links, and enqueue eligible URLs.
- Check and cache robots.txt before fetching pages on an origin. Respect crawl pacing and backoff.
- Normalize URLs conservatively, avoid redundant work, and bound crawler traps.
- Store unique page bodies with URL and fetch metadata. Schedule revisits for freshness.

### Non-functional

- Target nine billion kept pages in 30 days. Budget additional fetch capacity for redirects, retries, probes, and duplicate bodies.
- Allow roughly one request per second per small site under the example policy. Keep site pacing coordinated across fetchers.
- Recover queued work after worker or scheduler failures. Keep the page store and URL state consistent through retries.

## Back of the envelope

**Given:**

- 9 billion kept pages in 30 days
- 200 KB per kept page
- 15 billion distinct discovered URLs
- Roughly 10 bits per URL for a Bloom filter near a 1% false-positive target

| Find | Calculation | Result |
| --- | --- | --- |
| Sustained kept-page rate | 9 billion ÷ 2,592,000 seconds | ≈ 3,472 pages/s |
| Monthly page payload | 9 billion × 200 KB | 1,800 TB, or 1.8 PB |
| Bloom filter | 15 billion × 10 bits ÷ 8 | 18.75 GB |
| Raw URL strings for comparison | 15 billion × 80 bytes | 1,200 GB |

Use decimal units. Storage excludes replication, metadata, and any compression savings beyond those already in the stated average. At one request/s per site, about 3,473 eligible sites at full pace are needed even in the ideal one-request-per-kept-page case. That estimates available site diversity. Concurrent requests depend on actual request latency.

## High-level design

```mermaid
flowchart LR
    Seeds --> Intake[Normalize and deduplicate]
    Intake --> F[(Durable frontier)]
    F -->|Lease one URL from a due site| W[Fetchers]
    W -->|Check rules before page GET| R[(Robots cache)]
    W -->|Allowed response| P[Process body and links]
    P -->|Unique body and URL metadata| S[(Page store)]
    P -->|Discovered links| Intake
    S -->|Revisit schedule| F
```

- **Frontier** stores URL priority, retry and revisit eligibility, and per-site pacing. Partition by a stable pacing key so one scheduler makes the dispatch decision for that site.
- **Fetchers** reuse a shared worker pool across sites. They check the robots policy, perform permitted fetches, and report results and backoff signals.
- **Processor** hashes bodies, stores new payloads, and resolves and normalizes outbound links. The object store keeps compressed bodies and a separate metadata index remembers URL, crawl time, and content digest.

## API and data model

```text
SiteState {pacing_key, next_allowed_at, lease_id, lease_deadline}
RobotsPolicy {origin, fetched_at, expires_at, rule_set}
URLState {normalized_url, status, next_fetch_at, attempts, content_digest}
FetchResult {url, lease_id, status, fetched_at, digest, object_key}
```

The robots cache uses the origin. The scheduler can group related origins under a shared pacing key where needed. A durable URL record supports retries and revisits. Keep link admission separate from the lifecycle of a scheduled URL.

## Request paths and trade-offs

### Schedule politely

Keep one logical queue per site and track which nonempty queues are due. Claim a site and advance its eligibility atomically before dispatch. Under the conservative policy, allow one request in flight and at least one second between starts. A worker sleep limits only that worker. Shared scheduling prevents two workers from hitting the same site at once. On restart, recover leases and respect the last reserved eligibility time. Use backoff for overload, and honor a longer server-requested wait. [Devmaxx on the URL frontier](https://www.devmaxx.dev/articles/web-crawlers)

![Separate site queues let two workers fetch different sites while each site keeps its own next start time.](assets/site-queues.jpg)

### Check robots.txt

On a cache miss, schedule the robots.txt request under the same site pacing policy. Apply the matching crawler group and most specific rule before requesting pages. RFC 9309 distinguishes an unavailable file from an unreachable origin. For example, an absent file can allow crawling under the protocol, whereas a server error or network failure requires assuming disallow. Treat overload signals conservatively and defer crawling. Normally refresh the cached rules within 24 hours. [RFC 9309](https://www.rfc-editor.org/info/rfc9309/)

### Separate URL and content deduplication

Normalize safe equivalences such as fragments and known tracking parameters. Preserve parameters and ordering when a site’s semantics may depend on them. Use the normalized URL for admission, then hash the response body after fetching to catch exact duplicates across different URLs. Store one payload and keep per-URL metadata. If URL-relative links can resolve differently, extract or resolve those links in the current URL’s context even when the body matches.

A Bloom filter can say **definitely absent** or **possibly present** for the set inserted into it. The slide’s toy filter uses three hash functions mapped into ten slots with `hash(url) % 10`. Inserting `/a` sets bits 1, 4, and 7. Checking `/b` finds bit 8 clear, so the crawler can skip a preliminary exact read and try a uniqueness-checked insert. Checking `/c` hits the same bits as `/a`, so it needs an exact lookup before being discarded. For broad coverage, confirm possible hits in an exact store before discarding a link. For a memory-first design that accepts reduced discovery, a possible hit can be dropped. Neither approach makes fetches exactly once across worker retries. Rotate discovery filters by crawl epoch or let durable URL state drive revisits. [Devmaxx on deduplication and traps](https://www.devmaxx.dev/articles/web-crawlers)

### Bound traps and plan for freshness

Cap depth and admitted pages per site or path family. Track repeated patterns such as forward-only calendars. Prioritize known useful pages and schedule revisits by observed change rate. Handle timeouts with bounded retries and idempotent writes. Track kept pages/s, queue age, crawl freshness, duplicate rate, and overload responses.

Crawling discovers and fetches documents. Indexing and serving search results are downstream stages. Common Crawl is a public corpus to consult when evaluating crawl formats and coverage. [Google Search Central on how Search works](https://developers.google.com/search/docs/fundamentals/how-search-works) · [Common Crawl](https://commoncrawl.org/)

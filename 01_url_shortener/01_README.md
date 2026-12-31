# Day 1: URL Shortener

Design a service that creates short links for marketing campaigns, redirects visitors, and counts clicks.

**Day 1 files:** [System design notes](01_README.md) · [Numbered interview Q&A](02_INTERVIEW_QA.md)

## Problem inputs

| Given by prompt | Value |
| --- | ---: |
| New links | 120 million/day |
| Reads per write | 30:1 |
| Retention | 5 years |
| Stored link record | About 500 bytes |
| Click tracking | Count every click |

The prompt does not specify peak-to-average traffic, whether 500 bytes includes indexes/replicas, click-count precision, or manual deletion. Estimates below use 365 days/year and decimal storage units.

## Requirements

**Functional:** 
- Create a short code and return its URL 
- Resolve a code and redirect
- Count clicks
- Retain links for five years and expire them.

**Non-functional:** 
- High availability and low redirect latency 
- Unique codes and durable mappings/events
- Scale to the stated volume
- Prevent abuse and protect users from malicious destinations.

## Back-of-the-envelope

| Estimate | Calculation | Result |
| --- | --- | ---: |
| Average writes/sec | `120M / 86,400` | `≈ 1,389` |
| Reads/day | `120M × 30` | `3.6B` |
| Average reads/sec | `3.6B / 86,400` | `≈ 41,667` |
| Five-year retained links | `120M × 365 × 5` | `219B` |
| Raw mapping storage | `219B × 500 B` | `109.5 TB` (about `99.6 TiB`) |

Storage excludes indexes, replication, backups, database overhead, and click events. Traffic numbers are averages; agree on a peak factor (e.g. 5× implies about 208k reads/sec) and plan for campaign bursts.

Base62 uses 62 symbols (`0–9`, `a–z`, `A–Z`). `62^6 ≈ 56.8B`, too few codes for 219B retained links; `62^7 ≈ 3.52T`, so **7 characters** is the shortest fixed length at this capacity.

## API sketch

```http
POST /v1/links
Content-Type: application/json

{"url":"https://example.com/campaign"}
```

Return `201 Created` with short URL and expiry. Authenticate, validate URL scheme/length, and rate-limit creation.

```http
GET /{code}
```

Resolve an active mapping, emit a click event, and return a redirect with `Location`. Unknown codes return `404`; known expired codes may return `410 Gone`.

## High-level design

![URL shortener architecture diagram](architecture.png)

```mermaid
flowchart LR
    Creator[Campaign client] -->|Create link| API[Load balancer and API servers]
    API --> IDs[Block-based ID allocator]
    IDs -->|Unique ID| API
    API -->|Write mapping| DB[(Link database)]
    Browser[Browser or crawler] -->|GET code| API
    API --> Cache[Cache: code to URL]
    Cache -->|Miss| DB
    DB --> Cache
    Cache -->|Destination| API
    API -->|302 + Location| Browser
    API -->|Click event| Queue[Durable click queue]
    Queue --> Worker[Analytics workers]
    Worker --> Counts[(Click aggregates)]
```

### Component responsibilities

1. **Load balancer / API servers:** terminate HTTPS, route traffic, validate input, enforce rate limits, and remain stateless for horizontal scaling.
2. **ID allocator and Base62 encoder:** lease disjoint numeric ID blocks to servers, avoiding coordination on every link. Persist allocator state and handle block exhaustion/restarts safely.
3. **Link database:** durable source of truth for code-to-URL mappings and metadata. Look up by code primary key; partition/shard by code as volume grows and replicate for availability.
4. **Cache:** store hot `code → destination + expiry` entries to reduce latency and database load. Check expiry on cache hits; invalidate or version entries when links change or are revoked.
5. **Click queue and workers:** buffer events and aggregate asynchronously. Use event IDs/idempotency to handle redelivery; monitor queue lag and failures. Decide whether queue failure blocks redirect or risks an uncounted request.
6. **Click aggregates:** store counts and reporting data separately from the link mapping. Aggregates are derived and can be rebuilt if the event log is retained durably.

### End-to-end request/response journey

#### Create a link

1. Campaign client sends `POST /v1/links` with destination and campaign identity.
2. API authenticates, validates URL and policy, and rate-limits the caller.
3. Server consumes an ID from its leased block, encodes it as Base62, and forms the short URL.
4. Server durably writes the mapping and `expires_at` before reporting success.
5. Server returns `201 Created` with code, short URL, and expiry. On write failure, it returns an error and does not claim the link exists.

#### Resolve and count a click

1. Browser/crawler sends `GET /{code}` through DNS, HTTPS, and the load balancer.
2. Redirect server checks cache; on a miss, it reads the link database and may populate the cache.
3. It verifies that the link exists, is active, and has not expired. Unknown/expired links return the selected error response.
4. For a valid link, it emits a click event (event ID, code, timestamp, optional request metadata) to the durable queue. Decide whether queue failure blocks redirect or permits an uncounted request.
5. Server responds `302 Found` with `Location` and explicit cache policy. Browser follows with a request to the destination site.
6. Worker consumes and deduplicates the event, then updates the aggregate. Reporting may be eventually consistent.

```mermaid
sequenceDiagram
    participant C as Campaign client
    participant A as API server
    participant I as ID allocator
    participant D as Link database
    participant B as Browser
    participant K as Cache
    participant Q as Click queue
    participant W as Analytics worker
    C->>A: POST link
    A->>A: Authenticate, validate, rate-limit
    A->>I: Consume leased ID
    I-->>A: Unique numeric ID
    A->>D: Store code, URL, expiry
    D-->>A: Write acknowledged
    A-->>C: 201 + short URL
    B->>A: GET /{code}
    A->>K: Lookup code
    K-->>A: Hit or miss
    opt Cache miss
        A->>D: Lookup mapping
        D-->>A: URL + expiry
        A->>K: Populate cache
    end
    A->>A: Check active and unexpired
    A->>Q: Publish click event
    A-->>B: 302 + Location
    B->>B: Follow redirect to destination
    Q-->>W: Deliver event (may retry)
    W->>W: Deduplicate and aggregate
```

![The browser requests a short code, receives a 302 redirect and follows the destination URL while a worker counts the click.](assets/redirect.png)

**Data model sketch:** `Link(code PRIMARY KEY, destination_url, created_at, expires_at, owner/campaign_id, status)`. Click events can use event ID and code, then be aggregated asynchronously. Keep a unique constraint on `code` as a final guard.

## Interview preparation

Practice with the separate [Day 1 Interview Q&A](INTERVIEW_QA.md). The main page is the design reference: requirements, estimates, HLD, and request journeys. The Q&A page contains numbered practice questions, suggested answers, and follow-up prompts.

## Key trade-offs to discuss

- Is click counting eventually consistent, or must every received request be recorded before redirect?
- Are destinations editable, and how quickly must changes propagate through caches?
- What peak read rate and geographic latency target should we design for?
- Are links public or campaign-scoped? How are abuse and malicious URLs handled?
- Does five-year retention apply to click events, backups, and deletion requests too?
- Should clients use `302` or method-preserving `307`, and what caching behavior is acceptable?

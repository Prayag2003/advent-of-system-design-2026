# Day 4 · Design a paste-sharing service

A developer pastes a build log into a team chat. Someone adds the link to a public issue, and thousands of readers suddenly want the same ten kilobytes. Design the service that creates that link, serves the text, and stops serving it when it expires or the author deletes it.

## 1. Requirements

| Type | Requirements |
| --- | --- |
| Functional | Accept up to **1 MB** of UTF-8 text and return a shareable link. Anyone with the link can read without signing in. Bodies are immutable and expire after **365 days**. |
| Early deletion | Let the author revoke a paste. Issue anonymous authors a separate high-entropy deletion token and store only its hash. |
| Non-functional | Store acknowledged writes durably. Serve low-latency reads globally and absorb bursts on individual links. Control storage and delivery costs. Enforce expiry even if background cleanup is late. |
| Out of scope | Editing, private sharing, full-text search, and file attachments. |

## 2. Back-of-the-envelope

The prompt gives 9 million writes per day, a mean paste size of 10 KB, and ten reads per write (**1:10 writes to reads**). Use decimal units, 365 days, a steady write rate, and a representative 10 KB read body.

| Measure | Calculation | Result |
| --- | --- | ---: |
| Mean creates | 9,000,000 / 86,400 | ~104/s |
| Mean reads | 90,000,000 / 86,400 | ~1,042/s |
| New payload each day | 9,000,000 × 10 KB | 90 GB/day |
| Live pastes | 9,000,000 × 365 | 3.285 billion |
| Live payload | 90 GB × 365 | **32.85 TB** |
| Metadata estimate | 3.285 billion × 200 bytes per row, assumed | ~657 GB raw |
| Delivery volume | 90,000,000 × 10 KB | ~900 GB/day |
| Origin reads with an assumed 95% hit rate | 1,042 × 0.05 | ~52/s |

These are steady-state averages before replicas, indexes, compression, cleanup lag, and backups. Hot-link peaks and cold-edge misses need separate load tests. Compare storage byte costs, object request charges, and egress and CDN costs.

| Body storage option | Fit |
| --- | --- |
| App-local disk | Ties durable content and routing to one app instance. |
| Cache alone | Eviction can remove the only copy. |
| Database body column | Gives a single transaction and works at smaller scale. At this size, tens of TB of opaque bodies also flow through database replication and backups. |
| **Private object storage** | Fits immutable bytes fetched by key. The database holds lookup and lifecycle state. Budget for object operations and orphan cleanup. |

## 3. API and data

| Endpoint | Behavior |
| --- | --- |
| `POST /pastes` | Validate byte size, store the body, return `201` with URL, expiry, and creator token. Accept an idempotency key. Return `413` above 1 MB. |
| `GET /{id}` | Return raw text. Use `404` for unknown IDs and `410` for known expired or deleted IDs while tombstones are retained. |
| `DELETE /{id}` | Authorize the creator, revoke origin reads, and schedule purge and cleanup. Return `202` if global purge is pending. |

Serve raw text as `text/plain; charset=utf-8` with `X-Content-Type-Options: nosniff`. Keep the bucket private and exclude paste bodies and creator tokens from logs. Use a separate route for any HTML viewer.

A metadata row keyed by `paste_id` stores `object_key`, size, creation and expiry timestamps, state, and owner ID or delete-token hash. Partition lookups by ID and scan expiry through a time-bucketed index or scheduled queue. Use a non-recycling ID allocator so an old link cannot later resolve to different content. The six-character link illustrates the interface. Allow more space for production IDs.

## 4. System design

```mermaid
flowchart LR
    B[Browser] -->|Public GET| E[CDN edge]
    B -->|Create or authorized delete| A[Paste API]
    E -->|Miss or revalidation| S[Optional origin shield]
    S --> A
    A -->|Lookup and lifecycle state| M[(Metadata database)]
    A -->|Read or write bytes| O[(Private object storage)]
    M -->|Purge outbox and expiry index| W[Lifecycle worker]
    W -->|Purge URL or paste tag| E
    W -->|Delete bytes asynchronously| O
```

1. **Create.** First record a pending attempt with the paste ID and object key. A retry with the same idempotency key can then find that attempt and reuse the upload. After the body is durable, conditionally activate the row and return the link. Reads only serve active rows. The pending record helps a worker find abandoned attempts. An object-first implementation is also possible with idempotent writes and a way to clean up uploads that never get an active row.
2. **Read.** A fresh edge hit serves the response directly. A miss reaches the API, which checks active state and expiry before fetching bytes. Normalize the cache key across supported URL variants. Request collapsing and an origin shield reduce duplicate fills. Treat storage failure as a transient error and keep it out of the cache.
3. **Expire.** Bound edge freshness by remaining lifetime. The API checks expiry at read time. A worker reclaims bytes and retires metadata independently. Bucket lifecycle rules can backstop physical cleanup. [S3 lifecycle example](https://docs.aws.amazon.com/AmazonS3/latest/userguide/troubleshoot-lifecycle.html)
4. **Delete early.** Authenticate the author, commit a tombstone and durable purge task together, and deny subsequent origin reads. Purge every CDN variant or the paste's cache tag. Retry failures and probe across regions. Fence obsolete in-flight fills with an edge revocation check before serving or admitting the response, or use an equivalent cache generation mechanism with a defined propagation bound. Delete bytes asynchronously.

### What if creation is interrupted?

| Failure point | What happens |
| --- | --- |
| Before the body is saved | The row is pending and the API has issued no share link. A retry with the same idempotency key resends the body and finds the reserved object key. |
| After object storage confirms the write | The bytes are durable. A retry can verify the object and finish activation. A worker can reclaim uploads whose attempts are abandoned. |
| After activation, before the client gets the response | A retry can return the already-created link. |

The pending row tracks the attempt. The object store holds the text. A successful response comes after both the durable upload and activation.

![A pending paste becomes shareable only after the body is stored and the row is activated.](assets/paste-activation.png)

## 5. Cache headers and revocation

The quiz's `public, max-age=31536000, immutable` fits content that can remain fresh in browser and shared caches for a full year from response generation or validation. An immutable body still has a lifetime. A response served on its final day would outlive the paste if it received a fixed year-long TTL.

A policy for deletable pastes is:

```http
Cache-Control: public, max-age=0, s-maxage=300, must-revalidate
```

- **public** allows shared caches to store the same paste for multiple readers.
- **max-age=0** gives the browser zero fresh time. Each normal reuse needs validation, which can go through the CDN. The browser can still keep a copy.
- **s-maxage=300** gives the CDN a separate freshness window of up to five minutes from generation or validation. At an age of 30 seconds it can answer from its fresh copy. Cap the value at the whole seconds left until paste expiry and preserve response age across cache tiers.
- **must-revalidate** requires a cache to validate a stale copy before reusing it. The CDN can still serve fresh hits. If the origin is unreachable after it goes stale, the cache must fail that request or obtain a valid replacement. Check lifecycle state and expiry before returning `304`, and verify CDN settings honor the policy.
- **Limits.** Return terminal responses with `no-store`. A purge controls participating CDN caches. It cannot recall downloaded bytes or still-fresh copies already in unmanaged caches. Measure revocation across the caches you control. A strict cutoff requires a fail-closed revocation check with the consistency needed for the target.

| Other directive | Effect |
| --- | --- |
| `no-cache` | A stored response needs validation before reuse. |
| `no-store` | Caches must avoid storing the response. |
| `private` | Private caches may store it. Shared caches cannot. |

[MDN Cache-Control](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cache-Control) · [HTTP Caching RFC](https://www.rfc-editor.org/rfc/rfc9111.html) · [Immutable Responses RFC](https://www.rfc-editor.org/rfc/rfc8246.html) · [CDN invalidation example](https://developers.cloudflare.com/cache/guides/invalidate-cache/)

Monitor edge hit rate, origin QPS and p99, traffic by key, purge propagation time, and cleanup lag. Set explicit availability and revocation targets and agree on abuse controls before production.

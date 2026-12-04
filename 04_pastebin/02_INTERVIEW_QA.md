# Day 4 · Paste service interview Q&A

[Design notes](01_README.md) · [Design decisions](03_solution.md) · [Animated slides](slides/index.html)

1. **Where do text and metadata live?** Store the ID, object key, expiry, creator authorization, and lifecycle state in a database. Keep the text in private object storage. A database body column can be viable at smaller scale and simplifies atomic writes.
2. **What is one year of storage?** 9 million × 10 KB × 365 = **32.85 TB** of raw text in decimal units, for 3.285 billion pastes before overhead.
3. **What happens when a paste goes viral?** Fresh edge hits bypass the API. Collapse duplicate cold misses by key, and consider a shield to share fills across locations.
4. **Does immutable mean you can cache for a year?** Supporting caches can skip validation while the response is fresh. Calculate freshness from remaining lifetime. Keep browser freshness short when the author can delete early.
5. **Why might a deleted paste still open?** An edge or browser can hold a fresh copy. Mark the origin deleted, purge every managed cache variant, and guard against a racing refill. Previously delivered bytes cannot be recalled.
6. **Does the worker enforce expiry?** The edge TTL ends by expiry and the API checks the timestamp. The worker reclaims storage behind that contract.
7. **What if an upload succeeds and the process dies?** The pending row keeps the paste invisible. An idempotent retry can finish activation and a reconciler can clean up an abandoned attempt.
8. **Can a holder of the read link delete the paste?** Deletion requires separate creator authorization. The link grants read access.

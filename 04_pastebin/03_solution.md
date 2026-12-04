# Day 4 · Pastebin design decisions

[Design notes](01_README.md) · [Interview Q&A](02_INTERVIEW_QA.md) · [Animated slides](slides/index.html)

| Decision | Rationale |
| --- | --- |
| Store bodies in object storage and lifecycle state in the database | Read paste bodies by key and query metadata for expiry and authorization. |
| Plan for 32.85 TB of live text | 9,000,000 × 10,000 bytes × 365 = 32,850,000,000,000 bytes before overhead. |
| Serve public GET through a CDN | Warm hits serve identical bytes close to readers and protect the origin during spikes. |
| Separate immutability from availability | Use year-long immutable caching only where the full freshness window is safe. For deletable pastes, cap the shared TTL by time remaining and require browser revalidation. |
| Tombstone before purging | Revoke origin reads, purge managed variants, prevent stale fills, and delete the bytes asynchronously. |

The CDN serves reads near the viewer, object storage keeps durable text, the database owns lookup and lifecycle state, and the worker removes expired data. [Request journeys and header example](01_README.md)

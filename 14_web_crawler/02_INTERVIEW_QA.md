# Day 14 · Web Crawler interview questions

[Design notes](01_README.md) · [Core answers](03_solution.md)

1. **Why use per-site queues?** The scheduler advances each site’s next eligible time across all workers. Unrelated sites remain parallel.
2. **What does 3,472 pages/s mean?** It is the sustained rate of kept pages. Retries, robots checks, and duplicate fetches raise the request budget.
3. **What happens if robots.txt returns a server error?** Defer page requests and retry conservatively. Distinguish unreachable origins from an absent file under RFC 9309.
4. **What can a Bloom hit prove?** The URL may have been inserted. Confirm in an exact store when missing a new URL is unacceptable.
5. **Can you delete a URL from a plain Bloom filter?** Its bits can be shared. Rebuild or rotate the filter, or use a structure designed for deletion.
6. **Why use a body hash after URL dedup?** Different URLs can serve identical bytes. A normalized URL key catches URL variants earlier, while the digest deduplicates stored bodies.
7. **What if a duplicate body contains relative links?** Preserve the new URL’s metadata and resolve links in its own context when skipping parsing would miss candidates.
8. **How do you stop calendar traps?** Limit depth, pages per site, and repeated path patterns. Use crawl budgets to preserve coverage elsewhere.
9. **How can a page be revisited after discovery?** Track its next fetch time in durable URL state and enqueue it as a revisit. A discovery filter does not decide freshness.
10. **What if a fetcher dies after storing a page?** Use a lease and idempotent metadata and body writes. A retry may fetch again, but it should not create another stored copy.

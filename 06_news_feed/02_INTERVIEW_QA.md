# Day 6: Home Feed Design Discussion

Use these prompts after the [interactive lessons](slides/index.html). Try your own design before reading the answers. See the [design notes](01_README.md) and [concept reference](03_solution.md).

## 1. Why push ordinary posts?

Reads dominate. Moving work to publication lets repeated feed opens read a compact, sorted list of IDs. Fan-out on read merges many author histories per open. Hourly batches miss the freshness goal. A global timeline scan wastes work on unrelated posts.

## 2. Where does the write load go?

Full fan-out averages about 208K inserts/s if posts average 300 recipients. Batch jobs, shard by viewer, and measure queue lag. Idempotent upserts keep retried jobs from duplicating entries.

## 3. What changes when a singer with 40M followers publishes?

Store the post durably and merge the singer's recent posts at read time. More workers or slower scheduling still leave 40M insertions. Making all authors pull would add read work for ordinary follows too.

## 4. Why use 100M users in the estimate?

The prompt caches 500 entries for each monthly active user. At 16 bytes per entry the raw payload is 800 GB. Keep full post bodies in the posts store, and rebuild stale or cold feeds as needed.

## 5. How do you prevent duplicates between pages?

Sort newest first by `(created_at, post_id)`, put the last returned tuple in the cursor, and apply the same strict bound to both streams. Bigger pages delay the bug, client-side offset adjustment needs a moving count, and copying a per-session feed adds state.

## 6. What if a worker is behind or a cache is lost?

A durable outbox and retryable jobs let workers catch up. On a cold miss, coalesce and bound the rebuild from recent author posts. Watch the end-to-end visibility delay, and limit rebuild concurrency so cache loss does not overload the store.

## 7. What if someone unfollows, deletes a post, or changes visibility?

Evaluate current rules and filter stale entries at read time. Clean the cached IDs asynchronously and backfill when a new follow starts. Keep fetching candidates as needed to fill the page.


# Day 6: Design a Home Feed

Someone follows another hundred accounts and their home feed takes seconds to open. Build a chronological feed that opens quickly and stays fresh when an account with 40 million followers posts.

**Day 6 files** · [Daily Feed Design](roadmap/index.html) · [Interactive lessons](slides/index.html) · [Design decisions and trade-offs](03_solution.md) · [Interview discussion](02_INTERVIEW_QA.md)

## 1. Problem and given data

Readers open the app many times a day. Most authors have a few hundred followers, while a few celebrities have tens of millions.

| Input | Value |
| --- | ---: |
| New posts per day | 60,000,000 |
| Average followers per account | 300 |
| Registered users | 800,000,000 |
| Active users in the last 30 days | 100,000,000 |
| Example celebrity followers | 40,000,000 |
| Feed cache | 500 entries per active viewer |
| Raw entry | 8-byte post ID and 8-byte author ID |
| Response page size | 20 posts |

## 2. Requirements

### Functional

- Publish posts and show recent posts from accounts the viewer follows, newest first.
- Return 20 posts per page and an opaque continuation cursor.
- Enforce current follow and visibility rules on reads, including deletion and unfollows.

### Non-functional

- **Latency:** keep feed opens fast as people follow more accounts.
- **Freshness:** surface new posts to followers within a few seconds.
- **Durability:** preserve acknowledged posts and retry fan-out work after failure.
- **Scalability:** keep celebrity writes from delaying ordinary posts and protect the posts store during cache loss.

Ranking, recommendations, and media delivery are outside the prompt.

## 3. Workload and assumptions

Feed reads dominate publishes. Use 300 recipients per post for the full-push estimate. Monthly actives size the cache. Feed reads per second require a daily-active population and opens per viewer.

## 4. Back-of-the-envelope

| Measure | Calculation | Result |
| --- | --- | ---: |
| Mean posts | 60M ÷ 86,400 seconds | ≈ 694/s |
| Full write fan-out | 60M × 300 ÷ 86,400 | ≈ 208,333 inserts/s |
| Active cache entries | 100M × 500 | 50B entries |
| Raw active cache | 50B × (8-byte post ID + 8-byte author ID) | 800 GB or 0.8 TB |
| One celebrity post with push | 1 × 40M followers | 40M inserts |

The write-fan-out estimate assumes the average post reaches 300 followers. The average per account can differ from the post-weighted average. This is a baseline before hybrid routing, active-user filtering, retries, or peaks. The memory estimate excludes ordering metadata, cache overhead, shard headroom, and replicas. Monthly actives give the sizing population. They do not give feed reads per second without daily actives and opens per user.

## 5. API and data model sketch

| API | Contract |
| --- | --- |
| `POST /posts` | Commit the post and outbox event, then return the post ID. Accept an idempotency key for retries. |
| `GET /feed?limit=20&cursor=…` | Return eligible posts sorted by `(created_at, post_id)` descending and an opaque next cursor when more results exist. |

Posts are keyed by post ID and indexed by author and chronology. The follow graph supports both follower and followee lookups. The feed cache is partitioned by viewer ID and stores a bounded ordered list of post and author IDs.

## 6. High-level design

```mermaid
flowchart LR
  U[Users] --> A[App servers]
  A --> F[Feed cache · recent post IDs]
  A --> P[Posts · durable store and author index]
  A --> G[Follow graph]
  P -->|Committed post event| Q[Outbox relay and queue]
  Q --> W[Fan-out workers]
  W --> G
  W -->|Upsert recent IDs| F
```

### Component responsibilities

| Data | Access path |
| --- | --- |
| Posts | Fetch bodies by post ID. Index each author's posts in descending `(created_at, post_id)` order. |
| Follow graph | Look up followers for fan-out and followees for feed reads. |
| Feed cache | Per viewer, keep up to 500 recent post/author IDs in order. Partition by viewer ID. |
| Post outbox | Store committed post events for reliable delivery to workers. |

## 7. End-to-end request journeys

1. **Publish.** `POST /posts` commits the post and outbox event together, then returns the new ID. Use an idempotency key for client retries.
2. **Push ordinary posts.** Workers read the author's followers in batches and upsert each post ID into active followers' caches. Deduplicate by viewer and post ID, preserve the sort order, and trim old entries. Treat an uninitialized cache as a miss until it is rebuilt.
3. **Pull celebrity posts.** Skip the follower writes for selected high-fan-out authors. Keep their recent posts available through the author index and a shared recent-post cache. Choose routing from observed follower counts, publication rate, and fan-out backlog.
4. **Open the feed.** `GET /feed?limit=20&cursor=…` reads the viewer's cached IDs and fetches recent posts from the high-fan-out accounts they follow. Merge sorted streams, deduplicate, batch-fetch post bodies, apply visibility rules, and continue scanning to fill the page where possible.
5. **Rebuild a miss.** Coalesce rebuilds per viewer and fetch a bounded recent slice from followed authors. Use the author index for deeper pages beyond the cached tail when the product supports more history. Backfill on follow or rebuild and filter unfollowed, deleted, or inaccessible posts on reads.

![A worker copies one committed post ID into three followers’ feeds.](assets/fan-out-on-write.jpg)

**On write**, one new post updates several feeds.

![The app reads three authors’ posts and merges them for one viewer.](assets/fan-out-on-read.jpg)

**On read**, the app gathers posts from several authors. The hybrid design uses this path for high-fan-out accounts.

## 8. Feed assembly and pagination

Push ordinary posts to active followers. Pull recent posts by celebrity accounts when a viewer requests the feed. Merge both sorted streams before applying the page limit.

Return an opaque cursor for the last returned `(created_at, post_id)` tuple. Apply a strict older-than comparison to both the precomputed and celebrity streams. The tuple remains usable if the anchor post is deleted, and post ID breaks timestamp ties. With page 1 showing **P100–P81**, three newer arrivals make `offset=20` start at **P83**, repeating P83–P81. The cursor after **P81** starts at **P80**. A live cursor does not freeze a snapshot, so late arrivals above the anchor appear on refresh. [Slack Engineering on pagination](https://slack.engineering/evolving-api-pagination-at-slack/)

## 9. Freshness, reliability, and operations

Measure post-to-feed visibility and queue lag separately from API p95 latency. Batch and partition fan-out jobs. Rate-limit and coalesce cache rebuilds to protect the post store. Share recent celebrity posts across viewers and bound parallel reads for viewers with many celebrity follows. Keep a durable outbox and make fan-out inserts retry-safe by viewer and post ID.

## 10. Open questions and assumptions

- What are the daily actives, opens per viewer, and traffic peaks?
- Which authors cross the write fan-out budget? Use observed follower counts, publication rate, and backlog to choose the cutoff.
- How much feed history should the API expose beyond the cached 500 entries?

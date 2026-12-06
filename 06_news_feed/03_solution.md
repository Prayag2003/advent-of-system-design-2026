# Day 6: Home Feed Design Notes

Use this concept reference with the [Daily Feed Design](roadmap/index.html) and [interactive lessons](slides/index.html). The [design write-up](01_README.md) covers the API, storage, and failure paths.

## Fan-out on read

When a viewer opens the feed, fetch recent posts from followed authors' timelines and merge the results newest first. Publishing needs no per-follower feed writes, but a read-heavy app repeats this work each time a viewer opens their feed.

## 1. Fan-out on write

Publish the post to durable storage and let workers add its ID to active followers' prepared feeds. The app reuses that work across many feed opens. A global timeline scan would inspect unrelated posts, and an hourly rebuild would miss the freshness goal. **Challenge answer 1 · C.**

## 2. Size the write path

60M posts × 300 recipients = 18B potential inserts/day. Divide by 86,400 seconds for **≈ 208,333 inserts/s** using full write fan-out and 300 recipients per post. Peak capacity depends on the distribution of authors and arrival times. **Challenge answer 2 · ≈ 208K inserts/s.**

## 3. Give celebrity posts a read path

Pushing one post by a singer with 40M followers costs 40M inserts. Store the post and serve it through the author's recent-post index. On feed open, merge it with the viewer's prepared feed. Pulling for the highest fan-out authors saves writes for followers who never open the app, while pushing ordinary posts preserves a cheap read path. **Challenge answer 3 · D.**

```mermaid
flowchart LR
    F[Viewer's cached feed IDs] --> M[Merge and deduplicate]
    C[Followed celebrities' recent post IDs] --> M
    M --> V[Load bodies and apply visibility rules]
    V --> R[Return newest 20 and cursor]
```

## 4. Cache IDs for active viewers

100M active viewers × 500 entries × (8-byte post ID + 8-byte author ID) = **800 GB raw** or about 745 GiB. Size the actual cluster for ordering metadata, internal cache overhead, shard headroom, and replication. **Challenge answer 4 · 800 GB.**

## 5. Anchor the next page

| Request | Page 2 after three new posts arrive |
| --- | --- |
| `offset=20` | Starts at P83, repeating P83–P81 from page 1 |
| Cursor after P81 | Starts at P80 |

Apply a strict older-than filter on the last returned timestamp and post ID in both streams. The cursor carries the ordering tuple, so pagination can continue if the anchor itself is deleted. Newer entries appear on refresh. **Challenge answer 5 · B.** [Slack Engineering on cursor pagination](https://slack.engineering/evolving-api-pagination-at-slack/)

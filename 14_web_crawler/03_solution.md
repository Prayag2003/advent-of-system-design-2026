# Day 14 · Web Crawler core answers

[Design notes](01_README.md) · [Interview questions](02_INTERVIEW_QA.md)

## Q1. Pace requests per site

**D. Use per-site queues and a shared not-before time.** Claim a due site atomically before dispatch. Sleeping per worker, shuffling, and a global cap either leave site bursts possible or waste parallelism.

## Q2. Pages per second

**About 3,472 pages/s.** Thirty days contain 2,592,000 seconds. Nine billion divided by that duration is about 3,472.2 kept pages/s. Allow extra requests for fetches that produce no kept page.

## Q3. Monthly payload

**1,800 TB.** Multiply 9 billion by 200,000 bytes per page. The result is 1.8 × 10¹⁵ bytes, or 1.8 PB in decimal units.

## Q4. Interpret a Bloom filter hit

**A. It was possibly seen.** Unrelated URLs may set the same bits. A correctly maintained plain Bloom filter has no false negatives for inserted items. A hit is a membership hint and does not prove a page was fetched.

## Q5. Size the Bloom filter

**18.75 GB.** Fifteen billion URLs at 10 bits per URL take 150 billion bits, or 18.75 billion bytes. Storing raw URLs at an illustrative 80 bytes each takes 1,200 GB.

## Q6. Match the defenses

| Problem | Defense |
| --- | --- |
| Site disallows `/search` | Check cached robots.txt rules before fetching. |
| Calendar generates endless links | Limit depth and pages per site. |
| Tracking tags create URL variants | Normalize known equivalent URLs before deduplication. |
| Another site copies the same body | Hash the content and store one copy. |

## Q7. Crawl one URL in order

1. Claim one URL from a due site.
2. Check that origin’s robots.txt policy.
3. Fetch the permitted page.
4. Hash the body and store it only if new.
5. Resolve and normalize links and enqueue eligible unseen URLs.

The exercise skips parsing duplicates. A production crawler may still resolve relative links against a duplicate page’s URL if that context changes discovery.

# Day 13 · Ride Sharing core answers

[Design notes](01_README.md) · [Interview questions](02_INTERVIEW_QA.md)

## Q1. Find the nearest drivers near a cell edge

**C. Search the rider’s cell and its eight neighbors, then sort by distance.** A driver may be 50 m away in another cell. A shorter geohash still has edges and its parent spans 32 child cells. A longer geohash makes smaller buckets and still needs neighbor lookups. Use the nine cells as the initial neighborhood. For a specific radius that extends beyond them, add the intersecting cells and filter by coordinates.

## Q2. Estimate peak location updates

**About 83,333 updates/s.** Divide 250,000 online drivers by one ping interval of three seconds. This is the average rate during the supplied peak load. The service also needs headroom for bursts.

## Q3. Store the current position

**C. Keep the current position in memory, indexed by cell and with a TTL.** An append-only log works for history. Nearby queries need fast access to each driver’s current position. Fresh pings can rebuild the live view after a restart. Trip and offer state have their own durable store.

## Q4. Match each technique to its job

| Technique | Job |
| --- | --- |
| Geohash | Turns latitude and longitude into a cell key with a hierarchical prefix. Nearby points can still cross a prefix boundary. |
| Quadtree | Splits crowded regions into smaller cells. |
| Position expiry | Drops stale driver positions after pings stop. |
| Atomic offer reservation | Prevents two concurrent requests from offering the same driver a trip. |

## Q5. Order the matching flow

1. Find the pickup’s cell and eight neighbors.
2. Read fresh, available candidates in those cells.
3. Rank the shortlist by pickup driving time.
4. Atomically reserve the best eligible driver as offered.
5. Send the offer with a 15-second acceptance deadline.

If another matcher wins the reservation, try another eligible driver. If this offer is declined or times out, release it by offer ID and continue.

# Day 13 · Ride Sharing interview questions

[Design notes](01_README.md) · [Core answers](03_solution.md)

1. **How does a geohash encode coordinates?** Alternate longitude and latitude bisections and encode every five bits as a base-32 character. Cutting the suffix gives the containing parent cell.
2. **Why read adjacent cells?** The closest driver can sit across an edge. Search neighboring cells, then use coordinates and ETA to rank candidates.
3. **Do nine cells cover a 2 km radius?** The cell height is only about 0.6 km. Enumerate all cells intersecting the requested radius and filter the returned positions by distance.
4. **What is the peak location write rate?** 250,000 ÷ 3 ≈ 83,333 pings/s. Index maintenance and replication can add writes.
5. **Where do you keep current location?** Use an expiring live view keyed by driver and indexed by cell. Use historical storage separately if needed.
6. **What changes when the driver moves to a new cell?** Replace the current position and index membership with version checks. Deduplicate candidates and verify the current row when the index lags.
7. **How do you handle a late GPS ping?** Compare the session epoch and sequence against the latest accepted update. An old ping should neither move the dot backward nor prolong availability.
8. **How does H3 differ from a quadtree?** H3 has global fixed resolutions and mostly hexagonal cells. A quadtree can split a crowded local leaf into four to balance candidate volume.
9. **Why rank by driving ETA?** Roads and bridges change pickup time. Prefilter with straight-line distance to keep routing requests bounded.
10. **What happens when two riders choose the same driver?** Only one conditional reservation can succeed. The loser tries another candidate. The same transaction interlocks the ride request to prevent parallel offers from retries.
11. **How do you handle a late acceptance?** Verify the active offer ID and deadline in the same transaction that creates the trip. Expiry and decline also check the ID so an old event cannot clear a new offer.
12. **What survives a live-store restart?** Drivers refill their locations with fresh pings. Durable offers and trips survive independently.

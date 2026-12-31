# Day 13 · Ride Sharing

[Interview questions](02_INTERVIEW_QA.md) · [Core answers](03_solution.md) · [Slide deck](slides/index.html) · [Animated diagrams](media/README.md)

## Problem

A rider opens the app near a city station. A driver just across a map-cell boundary is 50 m away. Another looks closer on the map but would have to cross a river to reach the pickup. The app needs to show fresh nearby cars within a second, find a driver by pickup ETA, and hand out at most one active offer per driver even when several riders tap Request together.

## Requirements

### Functional

- Accept a location ping from each online driver every few seconds and refresh the driver’s coordinates and spatial cell.
- Show fresh cars within roughly a couple of kilometers. On request, find and rank available drivers by driving time to the pickup.
- Give a driver one active trip offer with 15 seconds to accept. On decline or expiry, try the next candidate.
- Remove drivers from discovery when they go offline or stop sending pings.

### Non-functional

- Show nearby cars within a second of opening the app. Measure end-to-end latency and track the age of the displayed locations separately.
- Sustain about 83,333 location pings/s at peak. Provision for bursts, reconnects, and traffic concentrated around busy pickups.
- Keep assignments consistent through concurrent requests, retries, delayed replies, and worker crashes. A position with a short lifetime can be rebuilt from new pings.
- Limit location visibility to the rider experience and authorized operational systems. Apply separate retention to any location history.

## Back of the envelope

**Given:**

- 250,000 online drivers at peak
- One location ping per driver every 3 seconds
- Six-character geohash cells approximately 1.2 km wide and 0.6 km tall at the equator
- 15 seconds to accept an offer

| Quantity | Estimate |
| --- | --- |
| Average ingest during peak | 250,000 ÷ 3 ≈ **83,333 updates/s** |
| Updates in one peak minute | 250,000 × 20 = **5 million** |
| Raw live records at the given peak | 250,000 × 100 bytes ≈ **25 MB** |
| Raw live records with 500,000 drivers | 500,000 × 100 bytes ≈ **50 MB** |

The 100 bytes per driver is illustrative and excludes indexes, allocator overhead, replicas, and transport. The update rate counts phone pings. A cross-cell movement may write a position, add a membership, and remove the previous membership. Rider read QPS depends on app opens, refreshes, and requests. The prompt supplies no read-volume figures.

## High-level design

```mermaid
flowchart LR
  D[Online driver] -->|Location ping| I[Location ingest]
  I -->|Versioned latest ping| L[(Live locations and cell index)]
  R[Rider] -->|Nearby cars| N[Nearby service]
  R -->|Trip request| M[Matcher]
  N -->|Cells and fresh coordinates| L
  M -->|Search candidate cells| L
  M -->|Pickup ETA for shortlist| E[Routing service]
  M -->|Atomic reservation| O[(Offer and trip state)]
  O -->|Committed offer event| P[Dispatch]
  P -->|Offer ID and deadline| D
  D -->|Accept or decline| M
```

- **Location ingest** authenticates the driver session, rejects out-of-order pings, and updates the latest position and cell membership.
- **Live location store** holds expiring coordinates and supports cell lookups. It provides candidates for discovery and dispatch.
- **Matcher** fetches candidates, filters stale positions and ineligible drivers, and estimates driving time for a small shortlist.
- **Offer and trip store** owns availability for reservations and assignments. Commit the reservation before dispatching the notification.

## API and data model

```text
PUT  /drivers/me/location           {session_id, seq, lat, lon, sampled_at}
GET  /nearby?lat=...&lon=...&radius_m=2000
POST /ride-requests                 {request_id, pickup, destination}
POST /offers/{offer_id}/accept
POST /offers/{offer_id}/decline

DriverLocation {driver_id, session_epoch, seq, lat, lon, cell_id, expires_at}
CellMembership {cell_id, driver_id, location_version}
DriverDispatch {driver_id, phase, offer_id, request_id, expires_at}
RideRequest {request_id, rider_id, phase, active_offer_id, trip_id}
```

Location freshness and dispatch eligibility are separate. A new ping updates the dot and its TTL. It leaves an existing offer or trip intact. Check freshness on reads even if physical deletion runs later. Validate coordinates and sample freshness so replaying old pings cannot keep a disconnected car on the map.

## Request paths and trade-offs

### Turn a point into a geohash

Start with the longitude and latitude ranges for Earth. Repeatedly bisect longitude, then latitude, and record which half contains the point. Encode each five bits as one base-32 character. A shorter prefix identifies a larger rectangle. Appending one character chooses one of its 32 subcells in angular coordinates. Six characters yield 15 bits per axis and cells roughly 1.2 km east–west by 0.6 km north–south at the equator. East–west distances shrink at higher latitudes. [CTA geohash specification](https://cdn.cta.tech/cta/media/media/resources/standards/cta-5009-a-final.pdf#page=16)

Approximate geohash cell sizes at the equator:

| Characters | Width × height |
| --- | --- |
| 3 | 156 × 156 km |
| 4 | 39.1 × 19.5 km |
| 5 | 4.89 × 4.89 km |
| 6 | 1.22 × 0.61 km |
| 7 | 153 × 153 m |

For example, central San Francisco at approximately 37.7749° N, 122.4194° W maps to `9q8yyk` at six characters. Its five-character parent is `9q8yy`. Two nearby points can have very different strings if they sit on opposite sides of a boundary.

### Find a driver near a boundary

1. Compute the pickup’s cell and its eight immediate neighbors. A driver 50 m away can be in the next cell.
2. For a hard radius, enumerate every cell that intersects the query circle, for example by expanding from the initial neighborhood. One ring is a good starting point. With 0.6 km cell height it can miss drivers within a 2 km radius.
3. Read candidate memberships, deduplicate by driver ID, verify each current position and its expiry, and filter by straight-line distance. Run routing for a shortlist to rank by driving ETA. A bridge, one-way street, or blocked turn can reorder the shortlist.

### Compare geohash, H3, and quadtrees

| Index | Useful property | Search implication |
| --- | --- | --- |
| Geohash | Rectangular cells with string prefixes | Enumerate neighbors or radius coverage explicitly. |
| H3 | Hierarchical cells that are mostly hexagons | A typical cell has six adjacent cells. Expand in grid steps and filter by distance. |
| Quadtree | A busy rectangle subdivides into four smaller ones | A radius search walks intersecting leaves, which can have different sizes. |

Uber’s H3 article describes a hierarchical global grid for organizing marketplace data. A typical hex neighborhood goes from one cell to seven in one grid step, then to 19 in two steps on a regular hex patch. H3 also contains pentagons, so use library traversal. Grid distance counts cell steps. Pickup distance and ETA still come from coordinates and routing. A resolution change alters spatial granularity and is separate from searching another ring at the same resolution. [Uber Engineering on H3](https://www.uber.com/us/en/blog/h3/) · [H3 grid traversal](https://h3geo.org/docs/api/traversal/) · [H3 cell geometry](https://h3geo.org/docs/core-library/overview/)

**Why hexagons?** In a regular planar hex grid, the six edge neighbors sit at equal center-to-center distances. A square grid has a shorter distance to edge neighbors and a longer one to diagonal neighbors. That regular hex neighborhood makes ring expansion a useful first approximation for a pickup radius. Apply actual distance and routing afterward. [Uber Engineering’s comparison of triangles, squares, and hexagons](https://www.uber.com/us/en/blog/h3/)

**Why mention a quadtree?** It is an alternative spatial index covered by Q4. Choose it when local density should determine cell size. An H3-based design instead indexes locations at a chosen resolution and expands through H3 cells. It needs no quadtree for that lookup.

### Reference images from Uber Engineering

**Square and hexagonal neighbors.** A rectangular grid has four edge neighbors and four diagonal neighbors. An ordinary hex cell has six edge neighbors. The comparison is adapted from Figure 6. [Uber Engineering’s H3 article](https://www.uber.com/us/en/blog/h3/)

![Square grid showing a center cell and eight adjacent cells](assets/square-neighbors.png)

![Hexagonal grid showing a center cell and six adjacent cells](assets/hex-neighbors.png)

**Search rings at one resolution.** Figure 10 expands the search from the center cell to distances one and two on a San Francisco map. [Uber Engineering’s H3 article](https://www.uber.com/us/en/blog/h3/)

![Three maps of San Francisco showing the origin cell, its first ring, and its second ring](assets/h3-search-rings.png)

**Coarse to fine resolution.** Figure 8 shows the same map area with progressively smaller cells. [Uber Engineering’s H3 article](https://www.uber.com/us/en/blog/h3/)

![Three street maps showing progressively finer hexagonal grids](assets/h3-resolutions.png)

### Keep the live index fresh

- **Within a cell**, overwrite the latest coordinates if the session epoch and sequence are newer. Refresh the position TTL on a new valid ping.
- **Across a cell boundary**, add the new membership and retire the old one with version checks. Where the two memberships live on different shards, an asynchronous index can briefly miss or duplicate a driver. Verify candidates against the latest position, monitor indexing lag, and repair incomplete moves.
- **After a signal loss**, an illustrative 12-second TTL gives four nominal ping intervals. A query ignores expired positions and stale memberships. After a restart, healthy online drivers refill the live view as they ping. Offline drivers remain absent and a full fleet refill can take longer than a single interval.
- **For a hotspot**, partition by operating region and optionally fan a busy cell across buckets by driver ID. Measure fan-out, write skew, and candidate counts before changing precision. Keep optional trip history off the live lookup path.

### Reserve and offer in order

![The matcher reserves the driver with the shorter ETA and then sends a 15-second offer.](assets/driver-offer.jpg)

1. Read nearby, fresh candidates and rank a shortlist by driving ETA.
2. Atomically reserve the best eligible driver and the rider request. In one conditional transaction, attach a unique offer ID and server deadline to both. If another matcher wins or the request already has an active offer, re-read and continue safely.
3. Send the offer after the commit. An outbox written in the same transaction supports retries. Deliver the same offer ID on retries so the device can deduplicate.
4. Accept only if the offer ID is still active and the server deadline has not passed. In the same transaction, create or recover the trip and transition both records. Cancel, decline, and expiry clear only the matching offer ID, so an old timer cannot release a newer offer. A late response cannot revive an expired offer.

A routing timeout can fall back to a provisional distance ranking or produce a retryable response, depending on product policy. Keep durable offer and trip state through a location-store restart. Measure nearby lookup latency, position age, index lag, time to match, and rejected reservations.

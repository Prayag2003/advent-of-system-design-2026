# Day 16 · Metrics Pipeline

[Interview questions](02_INTERVIEW_QA.md) · [Worked answers](03_solution.md)

## Problem

Every ten seconds, an agent on each host sends CPU, latency, error counts, and other measurements. Dashboards need the last day at raw resolution and a year of hourly history. A missing point creates a visible gap, so follow each batch from the agent through durable storage and replay.

A series is a metric name and its complete label set. For example, `cpu_usage{host="web-7", region="west"}` identifies one series. Each observation also has a timestamp and value.

## Requirements

### Functional

- Receive a point every 10 seconds for each active host series.
- Persist accepted points and let dashboards query raw samples for the last day and hourly rollups for the last year.
- Recover and retry batches after failures, and make repeated writes safe.
- Support filters and aggregation by metric and bounded labels.

### Non-functional

- Sustain an average 540,000 points/s and approximately 54 MB/s of incoming payload under the given assumptions. Provision separately for synchronized bursts, retries, and growth.
- Avoid missing acknowledged data through durable replication, replay, and recovery. Monitor gaps and backlog.
- Keep dashboard queries responsive through time partitioning, bounded label indexes, and hourly rollups. The prompt gives no latency target.
- Retain at least one day of raw points and one year of rollups. Actual retention and recovery budgets need explicit agreement.

## Back of the envelope

**Given:**

- 6,000 hosts, 900 series per host, one point per series per 10 seconds.
- 100 bytes per point on the wire. Use decimal MB and GB.
- 80 endpoints, 5 status values, 4 regions, and 450,000 active users in the separate cardinality example.
- 3 KB of index memory per series, assuming every label combination appears.

| Find | Calculation | Result |
| --- | --- | --- |
| Host series | 6,000 × 900 | 5.4 million |
| Average ingestion | 5.4 million ÷ 10 | 540,000 points/s |
| Wire payload | 540,000 × 100 bytes | 54 MB/s |
| One day of wire payload | 54 MB/s × 86,400 s | 4.6656 TB/day |
| Base HTTP latency series | 80 × 5 × 4 | 1,600 |
| With user ID | 1,600 × 450,000 | 720 million series |
| Series index | 720 million × 3 KB | 2,160 GB ≈ 2.16 TB |

Wire payload is neither disk footprint nor peak network capacity. Compression, batching, indexes, replication, retention, and uneven arrivals alter those figures. The HTTP cardinality example is a separate worst-case scenario, not an additional measured host-series count.

For one continuously reporting series, a day has 8,640 raw samples and a 365-day year has 8,760 hourly buckets. The latter assumes a full year of data.

## High-level design

```mermaid
flowchart LR
    A[Host agents and durable buffers] -->|Batch and retry| I[Ingest service]
    I -->|Replicated append| L[(Partitioned durable log)]
    L -->|Partition ownership| W[Writer group]
    W -->|Idempotent point writes| D[(Time-series database)]
    W -->|Commit offset after durable write| L
    D --> R[Rollup jobs]
    R -->|Hourly aggregates| D
    Q[Dashboards] -->|Raw day or hourly year| D
```

- **Agents** timestamp, batch, and locally buffer observations until ingest acknowledges durable acceptance. Size buffer capacity for a stated outage.
- **Ingest** authenticates, validates, and appends batches to a replicated log. Acknowledge only after the configured durability condition is satisfied. Return retryable failures when it cannot accept data.
- **Log** retains records for replay. Partition consistently by series identity where per-series ordering matters. Partition order is local to each partition.
- **Writers** in one consumer group own disjoint partitions. Write all points durably, then commit the contiguous processed offset. Consumer rebalances can replay in-flight batches.
- **Time-series database** owns raw points and aggregates. Partition by time and series, and index bounded labels. The database must support the chosen idempotent write semantics.
- **Rollup jobs** maintain hourly summaries. **Dashboards** select resolution based on time range.

## API and data model

```text
POST /v1/metrics/batches
{agent_id, batch_id, points: [{metric, labels, timestamp, value}]}
202 Accepted  -> batch durably appended
GET /v1/query?metric=cpu_usage&from=...&to=...&step=...

SeriesKey = tenant + metric + canonical sorted labels
Point     = (SeriesKey, timestamp, value)
Rollup    = (SeriesKey, hour, sum, count, min, max, histogram?)
```

The API is illustrative. Authentication defines tenant identity, and timestamps have a documented precision and clock policy. A stable batch ID allows safe producer retries if an acknowledgment is lost. A repeated identical point must have the same logical key and value. Define conflict handling for two different values at the same key and timestamp, and ensure the sink's upsert semantics match that policy. If legitimate observations can share a timestamp, introduce a stable observation ID or finer timestamp precision.

## Request paths and trade-offs

### Ingest, retry, and recovery

1. An agent persists a batch locally and sends it to ingest.
2. Ingest validates it, appends it to the replicated log, and acknowledges after durable acceptance.
3. A writer reads its partition and durably upserts the points.
4. The writer commits the offset only after the whole batch succeeds. A crash after step 3 causes replay, which leaves identical point values unchanged.

A lost agent acknowledgment causes a retry. A log producer's retry and writer replay can both create duplicates, so stable identities and idempotence matter end to end. A partition reassignment must fence stale writers or otherwise preserve safe ordering and prevent a stale attempt from overwriting newer values. A partial write or failed offset commit must remain safe to replay.

No finite buffer can guarantee zero loss through an arbitrarily long outage, local disk failure, or host destruction. Set and monitor agent spool capacity, log retention, replicated-log health, maximum consumer lag, and recovery throughput. Alert before retention or storage limits are reached. Invalid data needs a durable quarantine and alert, not a silently committed offset. [Event streams and Kafka](https://www.devmaxx.dev/articles/event-streams-and-kafka)

### Cardinality and query path

Each unique metric and label combination creates a series. A user ID multiplies the series count and index memory, so retain endpoint, status, and region only where justified and put user-level details in logs or traces. Guard against unbounded labels at ingestion with admission limits, visibility, and an explicit rejection or quarantine policy.

For a last-day chart, query raw points with a time and series filter. For a year, read the hourly table and return roughly 8,760 buckets per continuously reporting series. Bound query fan-out and response size. Keep raw data long enough to compute and repair rollups.

### Rollups and late data

A latency rollup stores the sum, observation count, minimum, and maximum. Combine sums and counts, take the min and max, and compute average as total sum divided by total count. Request-weighted latency requires per-request sums and counts, not merely a sample of each minute's average.

![The combined latency is 15,000 milliseconds across 1,010 requests, giving a 14.85 millisecond mean.](assets/latency-rollup.jpg)

The 1,000 fast requests carry more weight than the 10 slow requests. Divide the combined latency by the combined count.

Compatible histogram bucket counts can be combined across intervals to estimate percentiles. Bucket granularity limits percentile precision, and p99 values cannot be averaged to produce an exact global p99. Counters require reset-aware rate or increase calculations, while gauges require an explicitly chosen aggregation. For late or corrected samples, recompute or update affected buckets idempotently, with a defined lateness window and repair process. [Prometheus histograms](https://prometheus.io/docs/practices/histograms/)

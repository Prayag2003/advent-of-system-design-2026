# Day 16 · Interview Questions

[Design notes](01_README.md) · [Worked answers](03_solution.md)

## 1. How much traffic reaches ingest?

6,000 × 900 ÷ 10 gives 540,000 points/s. At 100 bytes each that is 54 MB/s on average, before protocol overhead and retry traffic. Simultaneous agent flushes can create a higher peak.

## 2. What must happen before an agent discards a batch?

Ingest must acknowledge a durable append under the chosen replication policy. Until then the agent retains and retries the batch with the same identity. Its local spool needs a monitored capacity and an outage budget.

## 3. What happens if a writer crashes after the database write?

The committed offset still points before that batch. A replacement writer replays it, and identical writes to a stable point key have the same effect. Commit only after all writes in the batch are durable.

## 4. Does a log alone guarantee no gaps?

No. Agent crashes before durable buffering, exhausted spool space, log retention expiring before recovery, and permanent invalid records can still lose data. State the failure assumptions, alert on capacity and lag, and provide a repair path.

## 5. How do partitions and consumer groups scale?

Each partition is an ordered stream assigned to one active consumer in a group. More partitions permit more parallel writers, while a second group can independently read the same records. Key by series where per-series order is needed and plan partition changes carefully.

## 6. Why can user ID overwhelm the index?

Each distinct combination of labels forms a new series. The example grows from 1,600 to 720 million series, requiring roughly 2,160 GB at 3 KB each. This is an upper bound assuming every combination actually occurs.

## 7. How do you combine latency averages correctly?

Keep each interval's sum and request count. Add sums and counts, then divide. Averaging minute averages gives equal weight to quiet and busy minutes and can be badly wrong.

## 8. Can you compute the year's p99 from hourly p99 values?

Not generally. Merge compatible histograms or suitable mergeable sketches, then estimate the percentile with the representation's precision. Keep exact sum and count alongside distribution data when exact averages are needed.

## 9. How do late samples affect rollups?

A late sample can change its earlier hour. Use a lateness policy and idempotent recomputation or updates, retain enough raw data for repairs, and expose freshness and failed rollups.

## 10. What if the same series and timestamp has conflicting values?

Identical retries can be upserted safely. Distinct values require an explicit conflict policy, deterministic versioning, or a separate observation identifier. A blind overwrite can hide a legitimate point or replace a newer correction.

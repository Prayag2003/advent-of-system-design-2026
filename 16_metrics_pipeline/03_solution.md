# Day 16 · Worked Answers

[Design notes](01_README.md) · [Interview questions](02_INTERVIEW_QA.md)

The supplied prompt contains four questions. The missing first question is not supplied.

## 1. Ingest traffic

6,000 hosts × 900 series = **5,400,000 series**.

5,400,000 ÷ 10 seconds = **540,000 points/s**.

540,000 × 100 bytes = **54,000,000 bytes/s = 54 MB/s** on average. Wire protocol overhead, retries, and bursts are additional.

## 2. Order the batch lifecycle

1. Agent sends a batch.
2. Log durably appends the batch to a partition.
3. The writer that owns the partition reads it.
4. Writer durably saves the points to the database.
5. Writer commits the offset.

A crash after step 4 and before step 5 replays the batch. Stable point identities and idempotent sink writes make that replay safe. An agent needs durable buffering and retries until the log append is acknowledged. Log retention and buffering must cover the recovery period. [Kafka and metrics pipeline](https://www.devmaxx.dev/articles/event-streams-and-kafka)

## 3. Cardinality and index memory

80 endpoints × 5 status values × 4 regions = **1,600 series**.

1,600 × 450,000 users = **720,000,000 series**, if every combination occurs.

720,000,000 × 3 KB = **2,160,000,000 KB = 2,160 GB**, using decimal units. Actual observed combinations can be fewer. Keep user-level details in logs or traces instead of an unbounded metric label.

## 4. Hourly latency rollup

**A. Store sum, count, min, and max.** Add the sums and counts, take the minimum and maximum, then divide the total sum by total count.

For 1,000 requests at 10 ms and 10 requests at 500 ms, the correct mean is:

```text
(1,000 × 10 + 10 × 500) ÷ (1,000 + 10)
= 15,000 ÷ 1,010
≈ 14.85 ms
```

A simple average of 10 ms and 500 ms is 255 ms and weights both minutes equally. The last point misses spikes. Minute p99 values cannot be combined into the hour's p99. Compatible histograms can be merged to estimate it, with precision determined by bucket resolution. [Prometheus histograms](https://prometheus.io/docs/practices/histograms/)

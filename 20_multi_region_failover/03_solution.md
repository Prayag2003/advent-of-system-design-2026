# Multi-region failover · Worked answers

[Design notes](01_README.md) · [Interview questions](02_INTERVIEW_QA.md)

## Q1 · Match the recovery terms

| Term | Match |
| --- | --- |
| P1 · RPO | How much recent data you can afford to lose, measured as time. |
| P2 · RTO | How long recovery may take. |
| P3 · Replication lag | How far the other region’s copy is currently behind. |
| P4 · DNS TTL | How long a resolver can cache an answer before refreshing it. |

## Q2 · 310 seconds

The outage occurs just after a check. Three misses take **3 × 10 s = 30 s**. Promotion takes **40 s**, so the new answer is published at **70 s**. A resolver that cached the old answer immediately before publication has nearly **240 s** of TTL left. **30 + 40 + 240 = 310 s**, or **5 min 10 s**, under the exercise’s assumptions about cache and reconnect behavior.

## Q3 · C · Read from the primary for the user’s next few reads

Return the new name from the primary until `eu-west` catches up. A commit token gives a safer stopping condition than a fixed timer. A sticky session does not fix a stale database read. A 5-minute cache could extend the stale view, and synchronous remote acknowledgments would impose WAN latency on every write.

## Q4 · A · Assign one home writer per account

The writer approves the first **$80** withdrawal and leaves **$20**. The second request fails its atomic balance check. During the partition, an isolated non-owner cannot accept withdrawals. Timestamp-based reconciliation or last-writer-wins cannot undo a payout already made. Applying both withdrawals leaves **−$60**.

## Q5 · A · Active-passive warm standby with asynchronous replication

Warm capacity and the modeled **310 s** failover fit a **1-hour** RTO. Typical **1–2 s** lag is compatible with a recovery objective of a few seconds when measured and kept within budget. One writer avoids concurrent changes to orders and balances. Nightly backups have a much larger data-loss window, while synchronous writes would wait for an **80 ms** round trip under the given policy. [AWS disaster recovery options](https://docs.aws.amazon.com/whitepapers/latest/disaster-recovery-workloads-on-aws/disaster-recovery-options-in-the-cloud.html).

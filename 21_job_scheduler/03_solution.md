# Day 21 · Worked answers

[Design notes](01_README.md) · [Interview questions](02_INTERVIEW_QA.md)

## Q1 · Detect a crashed worker

**A — Renew a short lease and let it lapse when heartbeats stop.** The job row stays durable through the attempt. A healthy worker pushes its lease deadline out. When it stops renewing, expiry makes the job recoverable. **B** loses the row if the worker dies before restoring it. **C** relies on cleanup code getting a chance to execute. **D** delays recovery for short jobs and reassigns healthy work that exceeds the fixed timeout. [Amazon SQS visibility timeout](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/sqs-visibility-timeout.html)

## Q2 · Worst-case time until the job is free

**75 seconds.** A successful last renewal at `t = 0` sets expiry at `t = 60 s`. If a 15 s sweep runs just before expiry, the next pass can take almost another 15 s. Thus the bound is **60 s + 15 s = 75 s** with on-time sweeps and prompt processing. The 20 s heartbeat interval does not add to that bound. Worker polling and capacity determine when a new attempt actually starts. [Lease article supplied with the prompt](https://www.devmaxx.dev/articles/job-scheduling-and-leases)

## Q3 · Apply the December credit once

**C — Commit the job ID and the credit in one transaction.** A 40 s pause outlasts the 30 s lease, so the second worker can acquire the job while the first still has code to run. A unique `credit_920` record and the **+100** balance update commit together. Any competing attempt skips the update if its insert did not win. **A** races once the old worker is inside the handler. **B** increases recovery time and still has a finite expiry. **D** leaves the crash window between applying an effect and acknowledging it. Fencing is complementary when the destination can reject an old generation.

## Q4 · Schedule one nightly report with three scheduler nodes

**D — Elect a leader using an etcd lease.** When the leader stops renewing, another node can take over and materialize due occurrences from the durable cursor. Enforce a unique key on `(nightly-report, scheduled_for)` and advance the cursor in the same transaction. Worker retries still need stable report output and delivery identities. **A** leaves a check-then-act race. **B** cannot undo emails. **C** restores the single point of failure. [etcd leader election](https://etcd.io/docs/v3.7/tasks/operator/how-to-conduct-elections/)

## Q5 · Find due reminders

**B — Index by run time and poll the earliest due rows.** Use a ready index and a bounded `run_at <= db_now` query. In a short claim transaction, `FOR UPDATE SKIP LOCKED` lets concurrent workers skip rows already locked by another claimant. **A** loses timers on process restart. **C** reads unrelated rows every poll. **D** cannot delay a message for a year with a 15-minute cap. [PostgreSQL SELECT](https://www.postgresql.org/docs/current/sql-select.html) · [Amazon SQS delay queues](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/sqs-delay-queues.html)

## Q6 · Match the parts

| Part | Responsibility |
| --- | --- |
| **P1 · Lease** | Specifies the current owner and the ownership deadline. |
| **P2 · Heartbeat** | Signals that the worker is alive and extends its lease. |
| **P3 · Backoff with jitter** | Spaces retries progressively farther apart and randomizes their timing. |
| **P4 · Dead-letter queue** | Holds exhausted or terminal jobs and failure details for inspection. |

## Q7 · Busiest-hour worker count

Little’s Law relates how many jobs are running to the job start rate and the mean run time. At a steady rate, a fleet that starts 3,472 jobs every second and spends 8 seconds on each has work from about eight seconds’ worth of arrivals in flight.

1. **Average** = 100,000,000 jobs ÷ 86,400 s ≈ **1,157.41 jobs/s**.
2. **Peak** = 1,157.41 jobs/s × 3 ≈ **3,472.22 jobs/s**.
3. **Concurrency** = 3,472.22 jobs/s × 8 s/job ≈ **27,777.78 jobs**.
4. **Workers** = ceil(27,777.78 ÷ 20) = **1,389 workers**.

This is the theoretical floor. Production sizing adds headroom for retries, worker loss, burstiness, and uneven utilization. [Slack’s job queue scaling case study](https://slack.engineering/scaling-slacks-job-queue/)

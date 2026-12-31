# Day 21 · Job scheduler

[Interactive slides](dist/job-scheduler/index.html) · [Interview questions](02_INTERVIEW_QA.md) · [Worked answers](03_solution.md) · [Editable slide and animation project](video-projects/scheduler/README.md)

## 1. Why a single cron server misses work

Cron is a timer that starts commands at scheduled times. Our app uses it to send reminder emails, build nightly reports, and retry webhooks. If the server is down at midnight, it can miss the report. If it stops halfway through a webhook, a replacement may have no record of what happened.

Save each job in a database. A **job** is a record of work to do and when to start it. A **worker** is a process that picks up a job and does the work. Follow job `wh_4821`, which sends event `evt_731` to another app at `2026-12-21T00:00:00Z`.

## 2. High-level design

```mermaid
flowchart LR
  App[App / job API] -->|save job and run time| Jobs[(Jobs table in Amazon RDS)]
  App -->|register recurring rule| Rules[(Schedules and cursors)]
  Etcd[etcd election] -->|leader lease| S[Recurring scheduler]
  S -->|read rule and advance cursor| Rules
  S -->|insert unique occurrence| Jobs
  W[Workers on Amazon EC2] -->|claim and record the result| Jobs
  Sweep[Sweeper] -->|requeue expired leases or dead-letter| Jobs
  W -->|send webhook with delivery ID| Effects[Webhook receiver]
  Ops[Operations] -->|inspect dead jobs and replay| Jobs
```

| Component | Responsibility |
| --- | --- |
| App and job API | Validate payload and due time, persist a stable job ID, then acknowledge creation. |
| Jobs table | Authoritative job, due time, lease, attempt count, and outcome. Keep an indexed ready set and a separate expiry index. |
| Worker fleet | Poll with available slots, atomically claim small batches, run outside the claim transaction, and update the outcome using the lease generation. |
| Recurring scheduler | Take an etcd leadership lease, materialize due occurrences and persist the cursor. |
| Sweeper | Find expired leases by index. Requeue immediately while attempts remain or move to dead state. |
| Effect destination | Apply a business mutation and its dedupe record atomically, or honor a stable delivery key. |

The basic design runs PostgreSQL on Amazon RDS and worker processes on Amazon EC2. Workers ask the database for due jobs. A database index is a sorted guide to the rows, so a worker can find the earliest ready jobs without reading every reminder. The table can hold jobs up to a year ahead. [PostgreSQL row locking](https://www.postgresql.org/docs/current/sql-select.html)

## 3. API and data model

| Interface | Example |
| --- | --- |
| `POST /jobs` | `{id: "wh_4821", kind: "webhook", scheduled_for: "2026-12-21T00:00:00Z", payload_ref: "evt_731"}` |
| `POST /schedules` | `{id: "nightly-report", cron: "0 0 * * *", timezone: "UTC"}` |
| `GET /jobs/{id}` | `{state: "running", attempt: 2, lease_until: "2026-12-21T00:02:15Z"}` |

Deduplicate API retries with a tenant-scoped creation key and return the original job for an identical request. Preserve `scheduled_for` across attempts and change `run_at` for retry eligibility.

```text
jobs(id, tenant_id, kind, payload_ref, schedule_id, scheduled_for, run_at,
     state, attempt, max_attempts, lease_owner, lease_until, generation, last_error)
schedules(id, cron, timezone, next_scheduled_for)
credit_entries(job_id UNIQUE, account_id, month, amount)
```

- Unique occurrence key `(schedule_id, scheduled_for)` for recurring jobs. A retry reuses its existing row and job ID.
- Ready index `(run_at, id) WHERE state = 'ready'`. Expiry index `(lease_until, id) WHERE state = 'running'`.
- State transitions are `ready → running → done`, `running → ready` for retry or reclaim, and `running → dead` for terminal failures. The dead state is the logical dead-letter queue in this design.

## 4. Follow a job

### Claim and run a due job

1. The app commits `wh_4821` with `run_at = 00:00:00 UTC`. The ready index keeps future reminders sorted with due rows at the front.
2. At the due time, worker A selects a small batch with `WHERE state = 'ready' AND run_at <= statement_timestamp() ORDER BY run_at, id LIMIT :free_slots FOR UPDATE SKIP LOCKED`. In that transaction it sets the selected rows to running, increments `attempt` and `generation`, and sets the owner and expiry using the database clock. It commits before calling the handler. Competing workers skip rows locked during the claim.
3. Renew, complete, or record failure using an atomic update that checks the row is running, the owner and generation match, and the lease is still valid against database time. A zero-row update means ownership is gone. On ambiguous claim commit outcomes, recover by reading the owned row or let its lease expire.

### Recover a crashed worker

1. Worker A holds generation `1` and loses contact after its last renewal. Heartbeats would extend its lease by **60 s** from each successful renewal. At +**60 s**, ownership expires.
2. At or before +**75 s** in the ideal sweep model, the sweeper conditionally requeues the still-expired running row if attempts remain. The database serializes this against renewal and completion. Worker B claims it as generation `2`. Use the expiry index and bounded batches to keep recovery lag predictable.
3. Worker A may still resume. A stale generation cannot renew or finish the job row. If an external call was already in flight, the destination still needs deduplication. A fencing token protects a resource only when that resource validates it and rejects stale writes. [Amazon SQS visibility timeout](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/sqs-visibility-timeout.html)

![Worker A stops renewing. The lease expires after 60 seconds and the next sweep is due by 75 seconds.](assets/lease-expiry.jpg)

### Apply the effect once

For job `credit_920`, insert a unique record for account `acct_51`, month `2026-12`, and amount `+100`. In the **same transaction**, update the balance only if that insert succeeded. A concurrent insert waits for the first transaction and then either sees the committed key or proceeds if the first attempt rolled back. Starting at **500 credits**, duplicate attempts leave the balance at **600**.

For `wh_4821`, send the same delivery ID on every attempt and have the receiver persist it with the effect. An email provider can support a comparable idempotency key. An outbox can make the intent durable, but after a provider timeout the result can remain ambiguous if the provider offers neither deduplication nor a status lookup. Store report output under a stable key and give each recipient a separate delivery job with a stable ID.

### Add queue notifications with a transactional outbox

The database can run the scheduler on its own. If a fleet of idle workers is polling too often, add **Amazon SQS** to tell them when a job is due. A wake-up message carries a job ID. The worker still checks PostgreSQL for the due time and ownership before acting. A long-range reminder stays in PostgreSQL because SQS message delays top out at 15 minutes. [Amazon SQS delay queues](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/sqs-delay-queues.html)

If the dispatcher records that it notified workers and then crashes before sending to SQS, the database update survives and the notification is lost. A **transactional outbox** adds a second table for pending messages. Save the dispatch decision and the message in one database transaction, so both records commit together.

![One transaction records the notification version for job wh_4821 and the pending wake-up message.](assets/job-outbox.jpg)

```mermaid
flowchart LR
  D[Due dispatcher] -->|one transaction| R
  subgraph R[Amazon RDS]
    J[(Jobs row with notification marker)]
    O[(Outbox row wake_4821_1)]
  end
  O -->|read pending message| L[Outbox relay]
  L -->|send wake-up| Q[Amazon SQS]
  Q -->|deliver job ID| W[EC2 worker]
  W -->|claim if ready and due| J
```

1. The dispatcher finds due, ready rows whose current ready version lacks a notification. In one transaction it marks that version and adds an outbox row keyed by `(job_id, ready_version)`, such as `wake_4821_1`. A retry or reclaim creates a new ready version. A unique outbox key and a conditional row update keep concurrent dispatchers from creating two intents for one version.
2. The relay reads committed pending rows and publishes them. It marks a row sent after SQS acknowledges it. A failure before publication leaves work for the next relay pass.
3. The relay can crash after SQS accepts the message and before the sent marker commits. It may publish the same message again. Each notification prompts a claim against the same row. Completed, running, or future jobs fail the claim condition.
4. Workers acknowledge wake-ups after resolving the claim. A crash after a successful claim recovers through the database lease. Keep a periodic indexed scan for due jobs as a fallback if signals stop reaching workers. Monitor the oldest unpublished outbox row. [AWS transactional outbox pattern](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html)

### Materialize midnight once

All three schedulers campaign through etcd. The leader reads the durable next-run cursor, inserts a job keyed by `(nightly-report, 2026-12-21T00:00:00Z)`, and advances the cursor in one DB transaction. Lock the schedule row and recompute from its current cursor before advancing. After failover, the next leader can catch up due occurrences from that cursor. A paused former leader may resume, so the unique occurrence key still arbitrates inserts. Decide how far to catch up and how to handle overlapping runs or daylight-saving changes for local-time rules. [etcd leader election](https://etcd.io/docs/v3.7/tasks/operator/how-to-conduct-elections/)

### Retry, inspect, and replay

On a temporary error such as HTTP 503, make the job ready at a later `run_at`. **Backoff** increases the wait between attempts up to a cap. **Jitter** adds a random amount so many jobs avoid retrying at exactly the same time. Preserve `wh_4821` across attempts so the receiver can recognize the delivery.

```mermaid
flowchart LR
  R[Running] -->|success| D[Done]
  R -->|temporary failure with budget| A[Ready at later run_at]
  R -->|permanent failure or exhausted budget| Q[Dead jobs / DLQ]
  A -->|due and claimed| R
  Q -->|operator fixes cause and replays| A
```

For example, an operator inspecting the **dead-letter queue (DLQ)** can see `wh_4821`, `attempt = 3/3`, and `last_error = HTTP 503`. After the endpoint comes back, the operator can requeue it with a fresh attempt budget and the same delivery ID. Preserve the original history. In this design the Jobs table’s `dead` state is the job DLQ. If SQS wake-ups also have their own DLQ, it tracks failed message receives independently of the job’s attempt count. [Amazon SQS dead-letter queues](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/sqs-dead-letter-queues.html)

### Operating at the prompt’s scale

Watch the delay from scheduled time to first start, the oldest due job, expired leases, and dead-job count. Shard the ready and expiry scans when one database cannot handle their measured load. Isolate slow report work from short reminder jobs if they compete for slots. Archive completed rows in bounded batches and keep dedupe records through the replay window. The [worked answers](03_solution.md#q7--busiest-hour-worker-count) contain the fleet sizing calculation.

### Production AWS deployment

The [production architecture slide](dist/job-scheduler/index.html#slide-12) puts the queue-assisted design together. Run the API and EC2 workers across Availability Zones. Configure RDS PostgreSQL Multi-AZ with a standby so the database can fail over to a different zone. Applications connect through the writer endpoint and retry transient connection failures. [Amazon RDS Multi-AZ failover](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/Concepts.MultiAZ.Failover.html)

```mermaid
flowchart LR
  API[Load-balanced job API] -->|save job| DB[(RDS PostgreSQL writer)]
  DB -->|synchronous copy| Standby[(RDS standby in another AZ)]
  Scheduler[Due poller, recurring scheduler, sweeper] -->|update jobs and outbox| DB
  DB -->|pending outbox rows| Relay[Outbox relay]
  Relay -->|publish wake-up| Queue[Amazon SQS]
  Queue -->|deliver job ID| Fleet[EC2 workers across AZs]
  Fleet -->|claim, renew, finish| DB
  Fleet -->|send stable delivery ID| Receiver[Webhook receiver]
  Fleet -.->|job metrics| Watch[Amazon CloudWatch]
  Scheduler -.->|due and recovery lag| Watch
  Ops[Operator] -->|inspect and replay dead jobs| DB
```

The worker fleet can scale independently of the API. Keep the database as the source of truth for total due backlog, because SQS wake-ups can be duplicated or delayed. Use ready backlog per active worker and due lag to guide scaling, and retain the periodic due-row scan so workers can recover when wake-ups stop. Alarm on rising start lag, expired leases waiting for a sweep, and dead jobs. At the prompt’s scale, benchmark claim throughput per database shard and assign job ownership to bounded shards if a single writer cannot sustain the measured load. [AWS guidance on scaling EC2 from queue backlog](https://docs.aws.amazon.com/autoscaling/ec2/userguide/as-using-sqs-queue.html)

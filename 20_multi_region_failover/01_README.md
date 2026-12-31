# Day 20 · Multi-region failover

[Animated slides](video-projects/failover/index.html) · [Interview questions](02_INTERVIEW_QA.md) · [Worked prompt answers](03_solution.md) · [Slide project](video-projects/failover/README.md)

An outage in the only region took the app down for **4 hours**. Add a warm standby in `eu-west` while the primary in `us-east` continues accepting writes. If the primary fails, promote the standby and redirect clients. Regional names here are shorthand from the exercise.

## Index

1. [Functional and non-functional requirements](#1-requirements)
2. [Back-of-the-envelope estimates](#2-back-of-the-envelope)
3. [High-level design](#3-high-level-design)
4. [API and data model](#4-api-and-data-model)
5. [Failover and failback](#5-failover-and-failback)
6. [Read your own write](#6-read-your-own-write)
7. [Keep financial writes safe](#7-keep-financial-writes-safe)
8. [Recovery strategy and testing](#8-recovery-strategy-and-testing)

## 1. Requirements

### Functional requirements

- Run application and data services in `us-east` and keep a scaled-down, running copy in `eu-west`.
- Accept writes in one primary region. Replicate changes to the other region in the background.
- Detect a primary outage, establish a safe new writer, and redirect clients once the new region is ready.
- Let a user see their own confirmed profile change immediately. Keep other eligible reads local.
- Keep orders and balances consistent during outages, retries, and recovery.

### Non-functional requirements

| Goal | Measure |
| --- | --- |
| Recover in time | **RTO** is the maximum acceptable recovery time. The exercise allows **1 hour**. |
| Bound data loss | **RPO** is the maximum acceptable amount of lost data, expressed as time. The exercise allows **a few seconds**. |
| Keep writes fast | Acknowledge typical writes after the primary commits locally. The **80 ms** cross-region RTT stays off that request's critical path. |
| Preserve invariants | Only one authoritative writer for a critical record. Apply the balance check and withdrawal in one transaction. |

Replication lag is an observation. RPO is a target. Lag at failure helps estimate loss, with actual loss depending on which commits reached durable storage and what can still be replayed. Alert when recovery-point health falls outside the target.

## 2. Back of the envelope

**Given:**

| Input | Value |
| --- | ---: |
| Health check interval | 10 s |
| Consecutive failures required | 3 |
| Replica promotion | 40 s |
| DNS TTL | 240 s |
| Inter-region round trip | 80 ms |
| Typical asynchronous lag | 1–2 s |

- **Detection** takes up to **3 × 10 s = 30 s** when the region fails just after a check.
- **Promotion** finishes at **30 + 40 = 70 s** under the exercise assumptions.
- **DNS cache expiry** can take another **240 s** for a resolver that cached the old address just before the record changed.
- **Modeled worst case** is **30 + 40 + 240 = 310 s**, or **5 min 10 s**. A fresh resolver can reach `eu-west` at about **70 s**. The exercise assumes fencing, readiness, and record publication fit the given stages or add no separate delay. Actual reconnects, propagation, resolver behavior, and capacity changes can add time. [Route 53 TTL guidance](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/resource-record-sets-values-basic.html).
- **Replication exposure** is about **1–2 s** under typical lag. At an illustrative **200 acknowledged writes/s**, up to roughly **200–400** recent writes could be exposed if those commits never reached durable storage in the standby and cannot be recovered. This is an estimate from steady traffic, not a loss guarantee.
- **Synchronous WAN acknowledgment** puts approximately one **80 ms** RTT on the write's critical path when the remote durability acknowledgment is required. The exact overhead depends on the protocol and remote commit latency.

## 3. High-level design

```mermaid
flowchart LR
    U[Users] -->|Resolve app hostname| R[Recursive resolver and cache]
    R -->|On cache miss| DNS[Authoritative DNS]
    U -->|Normal app traffic| A[us-east app]
    U -.->|After failover and DNS refresh| B[eu-west warm app]
    A --> P[(Primary DB)]
    B --> Q[(Standby DB)]
    P -->|Async commit log| Q
    H[Out-of-region health and failover control] --> A
    H --> B
    H -->|Publish after promotion and readiness| DNS
```

DNS returns the selected endpoint. Application traffic travels directly to that endpoint. The failover controller checks health from outside the affected region, coordinates writer ownership, and publishes a ready destination. A warm standby includes app capacity, certificates, keys, secrets, quotas, dependencies, queues, and a running replica. Keep independent point-in-time backups as protection against replicated corruption. [AWS disaster recovery options](https://docs.aws.amazon.com/whitepapers/latest/disaster-recovery-workloads-on-aws/disaster-recovery-options-in-the-cloud.html).

### Optional CDC for downstream services

Change data capture (CDC) sends committed row changes to other services. In the checkout example, Debezium reads the PostgreSQL write-ahead log, publishes the insert for order 105 to Kafka, and fulfillment upserts that order. After promotion, verify replication slot continuity and connector offsets before resuming. Native database replication maintains the standby used for recovery. [Debezium PostgreSQL connector](https://debezium.io/documentation/reference/stable/connectors/postgresql.html).

![Debezium reads a PostgreSQL change and publishes it to Kafka for fulfillment. A separate replication path feeds the standby.](assets/change-data-capture.jpg)

## 4. API and data model

| Interface or record | Example and purpose |
| --- | --- |
| Profile write | `PATCH /profiles/u42` with `{"name":"Avery"}`. A successful primary commit returns an opaque token representing `epoch=7, position=105`. |
| Profile read | `GET /profiles/u42` carries the session's minimum write token. The app selects a replica that has applied that position, or sends the read to the current primary. |
| Order or withdrawal | A stable idempotency key identifies a logical operation across reconnects. Store the outcome alongside the business write and reconcile ambiguous results after failover. |
| Writer authority | `{region: eu-west, epoch: 8}` identifies the current writable region. The write path must reject stale authority. |
| Replica progress | Track the latest received, durable, and applied log positions separately. Applied progress controls read freshness. Durable recoverable progress controls recovery exposure. |

The epoch prevents treating positions from diverging histories as interchangeable. If a token's write is absent after promotion, surface its status or reconcile the operation. Retrying against a different region alone cannot restore a lost write.

## 5. Failover and failback

```mermaid
sequenceDiagram
    participant H as Out-of-region controller
    participant E as us-east writer
    participant W as eu-west standby
    participant D as Authoritative DNS
    participant R as Recursive resolver
    Note over E,H: t = 0 failures begin
    H->>E: Probes fail at 10 s, 20 s, 30 s
    H->>H: End old writer authority safely
    H->>W: Promote and check write readiness
    Note over W,D: t = 70 s in the exercise
    H->>D: Publish eu-west
    Note over R: Cached us-east may remain until t = 310 s
    R->>D: Resolve after old answer expires
    D-->>R: eu-west
```

1. **Detect and confirm.** Use external health and corroborating signals. A broken inter-region link alone may leave both regions serving locally.
2. **Fence the old writer.** Use a strongly consistent lease/quorum in independent failure domains with enforced fencing, or a promotion runbook that proves the old writer cannot commit. If safe ownership cannot be established, suspend critical writes. DNS cannot stop a cached client from reaching an old endpoint.
3. **Promote and prove readiness.** Apply recoverable logs, verify the new writer and app dependencies, and ensure the standby can absorb traffic. Measure these steps separately in a real drill.
4. **Publish and observe.** Update authoritative routing. Clients with stale DNS or live connections may still need to retry and reconnect. Track successful end-to-end requests by region.
5. **Rebuild before failback.** Keep `eu-west` authoritative when `us-east` returns. Reconcile uncertain operations, rebuild `us-east` from the new primary, and use a controlled switchover after replication catches up. If the standby alone fails, the active region continues serving while redundancy is rebuilt.

## 6. Read your own write

A user changes their name from **Alex** to **Avery**. The primary commits position **105**, but the EU replica has only applied **104**.

```mermaid
sequenceDiagram
    participant U as User session
    participant W as eu-west app and replica
    participant E as us-east primary
    U->>E: Set name to Avery
    E-->>U: Saved, minimum position 105
    U->>W: Read profile, require position 105
    Note over W: Replica at 104
    W->>E: Read profile from writer
    E-->>W: Avery
    W-->>U: Avery
    E-->>W: Replicate position 105
    U->>W: Read profile again
    W-->>U: Avery, served locally
```

Use a short primary-read window as a simple approximation. A version-aware gate returns to local reads as soon as the relevant replica catches up and remains correct if lag exceeds the window. Cached responses must honor the same freshness requirement.

## 7. Keep financial writes safe

An account has **$100**. During a partition, two isolated regions could each see the same balance and pay **$80**, giving out **$160** in total. Replaying both leaves **−$60**. Choosing one event after the payout cannot undo cash already dispensed.

Assign a single home writer per account. In one transaction, check and debit the available balance, persist the ledger entry, and record the request's idempotency key. After the first **$80** withdrawal, only **$20** remains, so the second request is rejected. A region unable to contact the account's authoritative writer must refuse or defer writes until safe ownership is established.

## 8. Recovery strategy and testing

| Strategy | How it fits |
| --- | --- |
| Nightly backups | Can lose up to about a day of updates between backups. Restore time depends on the workload. |
| Pilot light | Maintains core data infrastructure and requires more services to be started or deployed during recovery. |
| Async warm standby | Keeps an already running secondary with one write authority, fast local commits, and measured lag. Best fit for the exercise. |
| Sync cross-region replication | Under a strict remote-durability policy, acknowledged commits are durable remotely. Adds WAN latency and can block writes during a link or remote-region outage. |
| Multi-site active/active | Can serve both regions, but shared writes need ownership, coordination, or an appropriate merge policy. |

Drill a primary-region loss, standby-region loss, network partition, high lag, and failback. Measure the last recoverable write and first successful user request after failover, check external dependencies, and confirm the old writer remains fenced. [AWS disaster recovery strategies and testing](https://docs.aws.amazon.com/whitepapers/latest/disaster-recovery-workloads-on-aws/disaster-recovery-options-in-the-cloud.html).

Prompt companion reading: [Multi-region failover](https://www.devmaxx.dev/articles/multi-region-failover).

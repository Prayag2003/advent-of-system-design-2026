# Day 24 · Parcel Tracking

[Interview questions](02_INTERVIEW_QA.md) · [Worked answers](03_solution.md) · [Video and covers](media/README.md) · [Editable reel](video-projects/parcel-reel/README.md)

## 1. Problem

Parcel `P-2048` is scanned **Out for delivery** at **09:00**. A tunnel interrupts the scanner's connection. The server receives a different scanner's **Delivered** event at **12:00**, then the morning scan at **12:05**. The customer should see both scans in their history and still see **Delivered** as the current status.

A scan has two times. **Scan time** is what the scanner recorded when the action happened. **Arrival time** is when the server received it. Devices can be offline and their clocks can drift. Use validated scan time to place an entry in history and allowed business transitions to decide the current status. [Google Cloud on delayed and out-of-order streaming records](https://docs.cloud.google.com/dataflow/docs/concepts/streaming-pipelines)

## 2. Requirements

### Functional

- Accept a scan, acknowledge it after durable storage, and let scanners retry with the same scan ID.
- Show the parcel's current status and scan timeline. Keep a late scan visible in history.
- Accept an authorized correction as a new event. Record the affected scan, actor, and reason.
- Notify opted-in customers about eligible live status transitions. Keep a send record for each subscription and transition.
- Rebuild a tracking view from the saved event history while the old view serves reads.

### Non-functional

- Preserve accepted scans across worker restarts. Make concurrent and repeated submissions of the same scan ID safe.
- Plan for the estimated peak and measure additional retry bursts, consumer lag, and queue age. The tracking screen can briefly trail the saved log.
- Keep event history, status changes, and notification decisions traceable. Protect tracking details and subscription data with appropriate access controls.

## 3. Back of the envelope

**Given.** **22 million parcels per day**, **8 scans per parcel**, and an assumed **10-hour** active window for the scan volume. Use **2–3×** the window average as a planning estimate for peak.

| Quantity | Calculation | Result |
| --- | --- | --- |
| Scans per day | 22,000,000 × 8 | **176,000,000 scans** |
| Active window | 10 × 3,600 s | **36,000 s** |
| Window-average rate | 176,000,000 ÷ 36,000 s | **4,889 scans/s** |
| Estimated peak before extra retry traffic | 4,888.9 × 2–3 | **9,778–14,667 scans/s** |

The **10-hour window** and **2–3× factor** are assumptions. Retry spikes after an outage add request load. Size for measured traffic, sustained write throughput, per-shard skew, and the lag the product can tolerate.

## 4. High-level design

```mermaid
flowchart LR
    Device[Scanner and local queue] -->|Parcel ID, scan ID, scan time| API[Scan API]
    API -->|Atomic append by parcel ID| Log[(Sharded scan log)]
    API -->|Saved after commit| Device
    Log -->|Publish committed events| Feed[Kafka scan topic]
    Feed --> Worker[Status worker]
    Worker -->|Update view and save eligible send intent| View[(Tracking view and outbox)]
    Sub[(Subscriptions)] --> Worker
    View --> Read[Tracking API]
    Read --> Phone[Tracking screen]
    View -->|Relay outbox rows| Q[Text queue]
    Q --> SMS[Text sender]
    SMS --> Provider[Text provider]
    Log -->|Replay with sends disabled| New[(Replacement view)]
```

The **scan log** is the source record. Every distinct accepted scan is appended. A correction adds a new event rather than editing the original. The **tracking view** is the small read model built from the log. Its timeline and current status serve different questions. The **outbox** stores notification intents in the same transaction as the corresponding live view update. A relay publishes them to the text queue. [Martin Fowler on Event Sourcing](https://martinfowler.com/eaaDev/EventSourcing.html) · [AWS on the transactional outbox](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html)

In this design the database keeps the authoritative scan history. A change-data capture relay publishes committed events to Kafka, where workers can read at their own pace. Key the topic by `parcel_id` so the same parcel goes into one partition, and other parcels can move in parallel. In the video's example, offset **41** contains the **12:00** delivery and offset **42** contains the late **09:00** scan. Kafka delivers them in that write order. The tracking worker sorts the customer timeline by scan time and applies status transitions separately. [Apache Kafka introduction](https://kafka.apache.org/40/getting-started/introduction/)

![The log appends the noon delivery first and the 9 AM out-for-delivery scan second.](assets/event-log.jpg)

## 5. API and data model

`POST /scans` accepts a captured record. The device keeps the same ID and payload for retries.

```json
{"parcel_id":"P-2048","scan_id":"S-091","kind":"OUT_FOR_DELIVERY","scanned_at":"2026-12-24T09:00:00Z","scanner_id":"SC-17"}
```

The API assigns `received_at=2026-12-24T12:05:00Z` and commits the event under a unique `(parcel_id, scan_id)` constraint on the owning shard. A conflicting insert with an identical payload gets the existing acknowledgment. A changed payload under the same key is flagged for investigation. The log record itself serves as the deduplication key, so the check and append are one database operation. [PostgreSQL INSERT and ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html)

`GET /parcels/P-2048` reads the current status and a paginated timeline. Projection examples are below.

| Record | Example |
| --- | --- |
| Saved log event | `parcel_id=P-2048`, `scan_id=S-091`, `scan_time=09:00`, `arrival_time=12:05`, `type=OUT_FOR_DELIVERY` |
| Status view | `status=DELIVERED`, `effective_at=12:00`, `source_scan=S-092`, last applied stream position |
| Correction | `event_id=C-031`, `target_scan=S-092`, `reason=WRONG_PARCEL`, verified actor |
| Notification intent | Unique `(subscription_id, transition_id, channel)`, stable provider request ID and send status |

Use normalized timestamps, a deterministic tie-breaker, and flag implausible clocks. Device sequence numbers can help order scans from the same source. A server receipt time is a diagnostic timestamp when the source clock is suspect. The status rule rejects a routine regression from **Delivered** to **Out for delivery**. A trusted correction references the erroneous event and recomputes the affected result. A real return or exception follows its own business transition.

![A late routine scan leaves the Delivered status in place.](assets/delivered-status.jpg)

A routine scan can add history without changing the status. A trusted correction can reverse a mistaken delivery.

## 6. Request paths and recovery

1. **Offline and out of order.** A scanner queues its scan locally. The delivered event reaches the log first. The late event appends second, appears earlier in the timeline and leaves the delivered status alone. A historical insertion with no notification-eligible transition produces no delivery text.
2. **Lost acknowledgment.** The database commits before the API replies. If the acknowledgment is lost, the scanner resends the same scan ID. It gets a successful acknowledgment for the existing event. Concurrent retries go through the same uniqueness check.
3. **Duplicate consumer or sender work.** Reapplying a stream event has the same effect. Save the status and notification intent atomically. Check subscription eligibility and carry one stable send ID through retries. If the provider accepts a send but its reply is lost, use its idempotency or lookup facilities. If neither is available, reconcile or surface the attempt as uncertain. A local send table alone cannot establish the provider's outcome.
4. **Rebuild.** Replay retained events into a versioned replacement view with external sends disabled for replay. Keep the current view serving live traffic, track replay offsets, catch up, compare results, then switch the read pointer. Keep notification intent identity across the switch to prevent historical sends. [Martin Fowler on Event Sourcing and external updates](https://martinfowler.com/eaaDev/EventSourcing.html#ExternalUpdates)

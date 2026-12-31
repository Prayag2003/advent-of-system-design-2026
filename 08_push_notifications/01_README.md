# Day 8: Notifications

[Interactive roadmap](roadmap/index.html) · [Design Doc illustration](media/Day08-design-doc.png) · [Interview practice](02_INTERVIEW_QA.md) · [Worked answers](03_solution.md) · [Checkpoint media](media/README.md)

## 1. Problem

Maya likes Ravi’s photo. The API calls Apple’s push service before it replies, and the slow service makes Maya wait three seconds to see her like confirmed. The design saves the like and its notification event together, then confirms the like. A worker sends Ravi’s push in the background.

The same pipeline also serves follows, messages, password resets, and campaigns. A worker retry can produce a duplicate. A large campaign can delay a reset or wake someone during local quiet hours.

Design a pipeline that accepts push events quickly, sends them asynchronously, retries transient failures, suppresses duplicates as far as the provider interface allows, and respects user preferences at send time.

## 2. Requirements

### Functional requirements

- Accept push events from app services for likes, follows, messages, password resets, and campaigns.
- Route work by urgency; urgent transactional pushes must not wait behind campaigns.
- Check device tokens, opt-outs, quiet hours, rate limits, and category settings before sending.
- Use the recipient’s push service to send to iPhones and Android phones.
- Retry temporary provider or network failures with exponential backoff and jitter; stop on permanent token or payload errors.
- Deduplicate retries using a stable notification ID and retain enough state to recognize delayed redelivery.
- Support campaigns with large audiences and report accepted, attempted, and provider-accepted counts.

### Non-functional requirements

- **Fast API response:** accept the event durably and return without waiting for a mobile provider.
- **Timeliness:** target a provider handoff within seconds for urgent jobs and within 10 minutes for eligible campaign jobs under the stated capacity assumptions.
- **Reliability:** accepted events survive worker restarts and transient provider errors.
- **User control:** enforce opt-outs, quiet hours, per-user limits, and device validity.
- **Scalability:** expand queue and worker capacity independently of application APIs.
- **Delivery semantics:** queues can redeliver, and the phone’s push service attempts device delivery. The system suppresses duplicates when it knows the result of the previous attempt.

## 3. Back-of-the-envelope sizing

**Given:**

- Campaign audience: **35,000,000 phones**
- Campaign delivery window: **10 minutes**
- Throughput: **1,000 pushes/second/worker**

**Assumption:** the 1,000/s rate is sustained useful throughput for one worker across the campaign, with no provider throttling, retries, or headroom included.

| What to size | Calculation | Result |
| --- | --- | ---: |
| Campaign send rate | 35,000,000 pushes ÷ 600 seconds | **≈ 58,333.33 pushes/s** |
| Minimum workers | 58,333.33 pushes/s ÷ 1,000 pushes/s/worker | **58.33 → 59 workers** |
| Capacity at 59 workers | 59 × 1,000 × 600 seconds | **35,400,000 pushes** |

Fifty-nine is a mathematical floor with only 1.1% spare capacity. Deploy more to cover worker loss, uneven token/provider mix, retries, rate limits, and load spikes. If measured throughput falls by half during throttling, the fleet must double to preserve the same completion time. Provider quotas and responses, not just worker CPU, may set the real rate.

**Separate reading example.** At 30 million phones, the same 600-second window requires 50,000 pushes/s. At 1,000 pushes/s per worker, that is **50 bulk workers** before headroom. Scale the bulk fleet around a campaign while keeping urgent capacity reserved.

This is the campaign’s average rate across ten minutes. Measure how many jobs the push services accept within the window and track device receipt separately.

### APNs and FCM

**APNs** is Apple Push Notification service. It delivers pushes to iPhones. **FCM** is Firebase Cloud Messaging. This design uses it for Android.

When Ravi’s app registers for pushes, it gets a **device token** and sends it to our server. Think of the token as the push address for this app installation. Our server hands the token and message to the matching service over HTTPS. A successful response means the service accepted the request. It will then attempt to reach the phone. [APNs requests](https://developer.apple.com/documentation/usernotifications/sending-notification-requests-to-apns?changes=_3_4) · [FCM HTTP v1 requests](https://firebase.google.com/docs/cloud-messaging/send/v1-api)

## 4. High-level design

```mermaid
flowchart LR
  E[App services / campaign planner] --> O[(Event store + transactional outbox)]
  O --> R[Notifier and policy scheduler]
  R -->|muted| X[Suppress]
  R -->|quiet hours| D[(Delayed work store)]
  R -->|over like limit| S[(Digest buffer)]
  D -->|at eligible time| R
  R --> UQ[Urgent queue]
  R --> NQ[Normal queue]
  R --> BQ[Bulk campaign queue]
  UQ --> UW[Urgent workers]
  NQ --> NW[Normal workers]
  BQ --> BW[Bulk workers]
  UW --> P[Preference, token, and dedupe state]
  NW --> P
  BW --> P
  P -->|eligible| G[Provider adapter]
  G --> AP[APNs]
  G --> FC[FCM]
  G -->|temporary failure| Retry[(Retry schedule / DLQ)]
  AP --> Phone[Apple phone]
  FC --> Phone2[Android phone]
  AP -. invalid token .-> P
  FC -. invalid token .-> P
```

### Component responsibilities

| Component | Responsibility |
| --- | --- |
| Event API and outbox | Validate the event, assign a stable ID, persist it with the originating business update when possible, then acknowledge quickly. An outbox relay prevents a committed event from being lost between the database and queue. |
| Campaign planner | Expand an audience into per-device jobs in bounded batches; record campaign progress and apply opt-outs before or during fan-out. |
| Notifier and policy scheduler | Check opt-in, quiet hours, and user limits before publishing a delivery job. Assign eligible deliveries a stable ID and route them by priority. Hold deferrals and accumulate digest events separately. |
| Priority queues | Keep urgent reset/message events separate from normal social pushes and bulk campaigns. Apply backpressure and per-provider rate limits. |
| Workers | Lease jobs, load current policy and token state, deduplicate, send through the provider adapter, and record the outcome. |
| Dedupe/outcome store | Track notification ID and per-device state (`pending`, `sending`, `provider_accepted`, `suppressed`, `permanent_failure`). Use atomic claims and bounded retention. |
| Provider adapter | Use server credentials for APNs and FCM, manage connections, and handle provider responses and throttles. |
| Delayed queue and DLQ | Schedule retries and quiet-hour releases; quarantine exhausted or malformed jobs for inspection and controlled replay. |
| Metrics and audit | Track queue age, send latency, retries, suppressions, invalid tokens, provider acceptance, and campaign progress without logging sensitive payloads. |

### Observer pattern at the service boundary

The like service is the publisher. The notifier and analytics are observers. In the distributed implementation, both subscribe to the `PhotoLiked` event type through their own broker subscriptions. This lets them react independently and keeps their work out of the like request.

```text
Like API       commits the like and a PhotoLiked outbox record
Outbox relay   publishes PhotoLiked(event_id, photo_id, actor_id, owner_id)
Notifier       checks policy and queues an eligible delivery
Analytics      records the like through its own subscription
```

The event topic distributes copies to subscribers. The delivery queue gives the notifier’s job to a send worker. If the topic redelivers an event, the notifier uses the same delivery ID so it can avoid creating a second logical delivery.

## 5. API and data model sketch

The interfaces below are design suggestions; exact app APIs are unspecified.

```http
POST /v1/push-events
Idempotency-Key: evt_7f2...
Content-Type: application/json

{
  "event_id": "evt_7f2...",
  "user_id": "u_123",
  "kind": "new_follower",
  "priority": "normal",
  "created_at": "2026-12-08T10:00:00Z",
  "payload_ref": "follow:actor_9",
  "expires_at": "2026-12-09T10:00:00Z"
}
```

Return `202 Accepted` after durable acceptance, not after provider delivery. A duplicate idempotency key returns the original acceptance result. A campaign endpoint should create a campaign record and stream batches rather than materializing tens of millions of requests in one synchronous call.

**Minimum records:**

- `PushEvent(event_id, user_id, kind, priority, payload_ref, created_at, expires_at)`
- `Device(user_id, device_id, platform, token, token_status, updated_at)`
- `UserPushPolicy(user_id, category, opted_in, quiet_hours, timezone, rate_limit)`
- `PushDelivery(event_id, device_id, state, attempts, next_attempt_at, provider_message_id, updated_at)` with a unique key on `(event_id, device_id)`
- `Campaign(campaign_id, audience_snapshot_or_query, schedule, state, accepted_count, provider_accepted_count, suppressed_count)`

Store references or minimal safe data in the event where possible. Password-reset codes and other secrets should not be included in broad logs, analytics, or long-lived queue records; prefer a short-lived, access-controlled reference and a short expiry.

## 6. Request paths

### Create and send a notification

1. The business service commits its event and an outbox row together, or calls the event API with an idempotency key.
2. The outbox relay publishes the event to the notifier. The originating API returns once the durable event is accepted.
3. The notifier checks preferences and limits, suppresses muted categories, and defers marketing during quiet hours. For each eligible device, it assigns a stable delivery ID and publishes to the relevant priority queue.
4. A worker leases a delivery job and atomically claims `(event_id, device_id)`. If already provider-accepted or suppressed, it acknowledges the redelivery without sending again.
5. Immediately before send, the worker rechecks token validity, current opt-in, quiet hours, and applicable limits. A policy change since queueing can suppress or defer the push.
6. The worker sends to APNs or FCM. On acceptance it records the provider response and acknowledges the queue message.
7. The provider attempts device delivery. This later hop is outside the server's control; provider acceptance is not proof the user saw a notification.

![The app saves a notification in the outbox. A queue worker sends it to the phone through APNs or FCM.](assets/delivery-path.jpg)

### Campaign path

1. The planner records the campaign and expands its audience in bounded batches.
2. The notifier filters the audience, creates one idempotent delivery record per eligible device, and routes send jobs to the bulk queue with campaign priority and expiry.
3. Bulk workers consume at a controlled rate, leaving reserved capacity and provider quota for urgent queues.
4. Campaign jobs blocked by quiet hours are scheduled for the user's next eligible local time. The worker checks settings again at release, so an opt-out made after scheduling still takes effect.
5. The campaign reports separate counts for planned, suppressed, provider-accepted, retried, expired, and failed jobs.

## 7. Delivery semantics and failure handling

A queue generally provides **at-least-once** delivery: a worker can send successfully and crash before acknowledging, so the same job returns. The queue cannot infer what happened at APNs/FCM. Keep a stable ID and a shared per-device dedupe record to make known repeats no-ops.

The worker claims a stable delivery ID atomically, then stores the provider outcome after it sends. A Redis `SET ... NX EX` key can serve as a temporary claim. Marking a delivery as sent before the provider call can lose it if the worker crashes before sending. Recording success after the call leaves a window where the provider accepted the request but the worker has no saved result. Use a client-visible ID for app-side dedupe when the app controls display.

APNs can merge requests with the same `apns-collapse-id`. FCM can replace an eligible message that is still pending. Use collapse for updates that can replace one another. The shared delivery record still governs server retries, and a push the user already saw may have no way to be recalled. [APNs request options](https://developer.apple.com/documentation/usernotifications/sending-notification-requests-to-apns?changes=_3_4) · [FCM message collapse](https://firebase.google.com/docs/cloud-messaging/customize-messages/collapsible-message-types)

### Amazon SQS visibility timeout and acknowledgment

ReceiveMessage makes a job temporarily invisible while it remains in SQS. If the worker finishes, it persists the delivery outcome and calls `DeleteMessage` with the receipt handle from the current receive. This delete is the queue acknowledgment (ACK). The response from APNs or FCM is a separate event. [Amazon SQS visibility timeout](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/sqs-visibility-timeout.html) · [DeleteMessage API](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/APIReference/API_DeleteMessage.html)

If the worker crashes before the delete, the message becomes eligible for redelivery when the timer expires. A redelivery carries a new receipt handle and the same application delivery ID. Choose a visibility window that covers normal processing and outcome recording. For a job still making progress, extend the window with `ChangeMessageVisibility`. A short window can overlap attempts, and a long window delays recovery. SQS Standard can still deliver duplicates, so the worker always checks the outcome record.

![Job 42 is hidden for 30 seconds and can return on the next poll at 34 seconds.](assets/visibility-timeout.jpg)

The worker receives job #42 at 0 seconds. With no acknowledgment, the job can appear again on the 34-second poll.

### Provider response handling

| Response or failure | Worker action |
| --- | --- |
| Provider accepts request | Save the provider outcome, then acknowledge the job. |
| `429` | Reduce the send rate and retry according to the provider's reason and guidance. |
| Temporary `500` / `503` or network timeout | Use exponential backoff and jitter. Honor `Retry-After` where supplied and stop at expiry or the retry limit. A timeout can leave the send outcome unknown. |
| Worker crashes before provider call | Lease expires; another worker retries the same ID. |
| Worker crashes after provider acceptance but before recording/ack | Reconcile if provider response is recoverable; otherwise retry can duplicate, so use provider collapse/idempotency features when supported and app-side IDs. |
| APNs `410 Unregistered` or FCM `UNREGISTERED` | Disable the stale token so later jobs skip it. |
| Invalid payload or credentials | Record the cause and fix the request or configuration before attempting again. |
| User opts out after enqueue | Suppress at send-time policy check and record the reason. |
| Quiet hours active | Defer to next allowed local time for eligible categories; expire time-sensitive content instead of sending it late. |
| Queue backlog or campaign burst | Preserve urgent worker capacity, throttle bulk consumption, scale from queue age/depth, and enforce provider quotas. |

Use the provider's response and recommended delays to choose the retry schedule. A 1, 2, 4 second sequence illustrates exponential backoff. It is not a universal provider setting. [APNs response handling](https://developer.apple.com/documentation/usernotifications/handling-notification-responses-from-apns) · [FCM error codes](https://firebase.google.com/docs/cloud-messaging/error-codes)

## 8. Priority, quiet hours, and user limits

Use separate queues (and reserved worker pools or concurrency) for **urgent**, **normal**, and **bulk** traffic. A single queue with a priority field may still have already-leased campaign work occupying every worker, so isolation must exist in scheduling and capacity, not only labels. Password reset codes are urgent and short-lived; new messages may be urgent or normal depending on product policy; likes/follows can be batched; campaigns are bulk.

Store quiet hours with an IANA timezone, not a fixed UTC offset. Calculate the next eligible local send time using timezone rules, including daylight-saving transitions. Recheck policy at send time. Apply per-user/category limits by aggregation (for example, send a few like alerts and roll up the rest), while exempting security-critical flows only according to explicit product policy.

## 9. Operations and observability

Watch queue age by priority, oldest urgent job, arrival and send rates, provider acceptance/error/throttle rates, retry counts, token invalidation, quiet-hour deferrals, dedupe hits, worker utilization, and campaign completion estimate. Alert on urgent queue age and provider throttling, not just queue depth. Keep audit outcomes but avoid exposing message bodies, reset codes, or device tokens in logs.

## 10. Open questions and assumptions

- Is “campaign delivered” defined as submitted to APNs/FCM, accepted by provider, or received/displayed on the phone? Only provider submission/acceptance is measurable reliably by this service.
- What are provider quotas, payload limits, and throughput per region/account?
- Which event kinds are urgent, batchable, expiring, or eligible for quiet-hour deferral?
- Are there multiple devices per user, and is the campaign audience counted by user or device? The calculation treats 35M phones as 35M device deliveries.
- What quiet-hour window, per-category limits, and campaign local-time rules apply?
- How long must dedupe outcomes be retained relative to queue retention and maximum retry age?
- Which provider collapse keys, expiration controls, or client-side deduplication behavior are available in the app?

## Learnings and summary

- Queue the work after durable acceptance and reserve workers for urgent jobs.
- Filter before publishing and recheck current eligibility immediately before send.
- Keep the delivery ID stable, record provider acceptance before ACK, and retry temporary failures within the notification's lifetime.

## References

- [Amazon SQS visibility timeout](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/sqs-visibility-timeout.html) and [receipt handles for DeleteMessage](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/APIReference/API_DeleteMessage.html)
- [Apple APNs requests](https://developer.apple.com/documentation/usernotifications/sending-notification-requests-to-apns?changes=_3_4) and [responses](https://developer.apple.com/documentation/usernotifications/handling-notification-responses-from-apns)
- [FCM HTTP v1 requests](https://firebase.google.com/docs/cloud-messaging/send/v1-api), [errors](https://firebase.google.com/docs/cloud-messaging/error-codes), and [collapsible messages](https://firebase.google.com/docs/cloud-messaging/customize-messages/collapsible-message-types)

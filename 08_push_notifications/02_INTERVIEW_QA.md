# Day 8: Push Notification Pipeline Interview Practice

Use these prompts to explain the [design](01_README.md), then compare your reasoning with the [worked answers](03_solution.md).

## 1. Why should the like API queue a push instead of calling APNs before responding?

**Answer:** Persist an event and enqueue delivery, then return without waiting for the provider.

- APNs/FCM latency no longer occupies the like request's thread.
- Workers absorb provider slowness and retry transient errors.
- An outbox or durable queue protects accepted work across process restarts.
- The trade-off is asynchronous delivery: API acceptance means queued, not delivered.

## 2. Estimate the campaign worker count.

**Given:** 35M phones, 10 minutes, 1,000 pushes/s/worker.

**Answer:** At least **59 workers** under ideal sustained throughput.

- `35,000,000 pushes ÷ 600 s ≈ 58,333.33 pushes/s`.
- `58,333.33 pushes/s ÷ 1,000 pushes/s/worker ≈ 58.33 workers`. Round up to 59.
- Add headroom for retries, failures, uneven work, and provider throttling.
- State whether the target is provider acceptance or actual device receipt.

## 3. A worker sends a push and crashes before acknowledging the queue. How do you avoid sending it twice?

**Answer:** Give the delivery a stable ID and use shared per-device outcome state to suppress a redelivery already known to be accepted.

- Atomically claim `(event_id, device_id)` before work and check the recorded state.
- Acknowledge already completed or suppressed jobs without resending.
- There is still a crash window after provider acceptance but before recording it. Without provider idempotency, strict exactly-once submission/display cannot be guaranteed.
- Use provider collapse controls or client-visible IDs for additional duplicate suppression where supported.

## 4. A campaign has filled the queue and a password reset arrives. How does it get through in seconds?

**Answer:** Route it to an isolated urgent queue with reserved workers/concurrency.

- Separate queue depth, worker pool, and provider rate budget from bulk campaigns.
- Enforce fair scheduling so bulk work cannot lease all capacity.
- Scaling the entire fleet may help throughput but does not guarantee the urgent event jumps ahead of millions already queued.

## 5. Put a new-follower push in order.

**Answer:** Follow the event through six steps: publish, enqueue, claim and deduplicate, check policy, send, then let the provider attempt delivery.

- **1–2:** Publish the follow event. The notifier checks eligibility, assigns a stable delivery ID, and enqueues the job at the right priority.
- **3–4:** A worker claims the job, skips known completed IDs, then checks token status, opt-in, quiet hours, and rate limits.
- **5–6:** If eligible, send to APNs/FCM; the provider then attempts delivery to the phone.
- A suppressed or deferred job is recorded as such rather than sent.

## 6. Match provider and user conditions to their handling.

| Condition | Action | Why |
| --- | --- | --- |
| APNs says token is no longer valid | Mark invalid and stop sends | Permanent token error; retrying wastes capacity. |
| FCM returns 503 | Retry with exponential backoff and jitter | Temporary service failure; jitter prevents synchronized retries. |
| One user has 30 like alerts in an hour | Send a few, then roll up the rest | Reduce interruption while preserving a useful summary. |
| A marketing push falls at 3 a.m. local time | Hold until the user's next allowed morning | Convert timezone-aware quiet hours into a future `not_before` time. |

## 7. What should “delivered within ten minutes” mean for a mobile push campaign?

**Answer:** Define the measurable milestone, usually submitted to or accepted by APNs/FCM within ten minutes.

- A provider acceptance response does not prove the phone received or displayed the notification.
- Device state, connectivity, operating-system policy, and provider behavior affect the final hop.
- Report planned, suppressed, submitted, provider-accepted, failed, and expired counts separately.

## 8. In Amazon SQS, when does the next worker see an unfinished job?

**Answer:** The job becomes eligible for another receive after the visibility timeout expires.

- A successful `DeleteMessage` is the queue ACK. Call it with the current receipt handle after saving the outcome.
- Extend visibility when processing is legitimately still in progress. A visibility timeout that is too long slows crash recovery.
- If a worker saves provider acceptance and crashes before ACK, the next worker sees that saved outcome and skips sending. If it crashes before saving, the provider outcome may be unknown. [Amazon SQS visibility timeout](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/sqs-visibility-timeout.html)

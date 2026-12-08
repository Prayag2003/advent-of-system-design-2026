# Day 8: Push Pipeline Worked Answers

These answers map to the supplied exercise. See the [design notes](01_README.md) for the full pipeline and the [interview prompts](02_INTERVIEW_QA.md) for practice.

## Q1 · Keep provider latency out of the API

**Answer: D — Put a job on a queue, answer right away, and let workers send the push.**

The API durably accepts the event and returns. A worker makes the APNs/FCM request, so provider slowness affects queue age rather than the like request's latency. Retry transient failures and monitor backlog. A durable outbox closes the gap where the app commits the like but fails before publishing its push event.

## Q2 · Campaign sizing

**Given:** 35,000,000 phones; 10 minutes; 1,000 pushes per second per worker.

1. Convert the window: `10 min × 60 s/min = 600 s`.
2. Required aggregate rate: `35,000,000 pushes ÷ 600 s ≈ 58,333.33 pushes/s`.
3. Divide by worker throughput: `58,333.33 ÷ 1,000 ≈ 58.33 workers`.
4. Round up: **59 workers minimum**.

At 59 workers, ideal capacity is `59 × 1,000 × 600 = 35.4 million` pushes: only 400,000 above the audience. This excludes retry traffic, provider throttling, worker failures, and uneven distribution, so production capacity needs headroom. The estimate assumes one delivery per phone and a sustained 1,000/s per worker.

The window should measure provider submission/acceptance. APNs/FCM cannot promise that every phone receives or displays the notification before the deadline.

The reading uses 30 million phones. Its separate result is `30,000,000 ÷ 600 ÷ 1,000 = 50 workers`.

## Q3 · Suppress retry duplicates

**Answer: D — Give each push an ID and skip IDs already marked sent in a shared store.**

Use a stable notification ID, with a delivery key such as `(notification_id, device_id)`. A worker checks/claims this key and records known outcomes. If the queue redelivers a job already marked provider-accepted, the worker acknowledges it without another send. Retain records longer than the queue's maximum retry/redelivery window.

If the provider accepted the send and the worker crashed before recording that result, the delivery record may still say `sending`. A retry can produce a duplicate. Provider collapse can merge eligible messages, with limits that depend on when and how a notification is delivered. [APNs collapse ID](https://developer.apple.com/documentation/usernotifications/sending-notification-requests-to-apns?changes=_3_4) · [FCM message collapse](https://firebase.google.com/docs/cloud-messaging/customize-messages/collapsible-message-types)

## Q4 · Keep urgent pushes ahead of a campaign

**Answer: C — Give urgent pushes their own queue, with workers that do nothing else.**

Separate urgent work from bulk jobs so a large campaign cannot occupy every worker or wait position. Reserve capacity and provider quota for urgent traffic. A single queue with a priority label may be insufficient if all workers have already leased bulk work. Password-reset jobs should also expire quickly so an old code is not sent after it is useful.

## Q5 · Order the new-follower notification

The six-step path, with policy evaluation placed before transmission, is:

1. Someone follows the user; the business event is published.
2. The notifier filters early, then assigns eligible deliveries a stable ID and enqueues them by priority.
3. A worker takes the job and skips it if the ID is already known as completed.
4. The worker rechecks current settings, quiet hours, token status, and user limits.
5. If eligible, the worker sends it to APNs or FCM.
6. APNs or FCM attempts delivery to the phone.

If the user is in quiet hours, defer eligible content to the next permitted time; if the push has expired, suppress it instead. Settings should be checked at send time because they may change while a job waits in a queue. The “notifier checks” step in the exercise's supplied list is therefore a gate before the provider send, not an afterthought.

## Q6 · Match failure and policy cases

| Case | Correct handling |
| --- | --- |
| APNs says the token is invalid | Delete/disable the token and stop sending to it. |
| FCM answers 503 Service Unavailable | Retry later with exponential backoff and jitter; respect provider retry guidance. |
| 30 like alerts in one hour | Send a few and combine the rest into a summary, according to the user's limits. |
| Marketing is due at 3 a.m. in the user's timezone | Hold until the next allowed morning; calculate using the user's timezone rules and recheck opt-in before sending. |

## Why the distractors fail

- Dropping slow sends loses work precisely during a provider incident.
- Sending from the phone would require shipping server credentials to an untrusted client.
- Longer API timeouts keep request capacity tied up and still do not isolate provider failure.
- Disabling redelivery trades duplicates for silent loss when a worker dies before sending.
- A queue cannot know whether an external provider accepted a send before a worker crashed.
- Matching notification text on the phone can discard two legitimate identical alerts.
- Bypassing the queue loses normal retry, policy, and audit behavior for urgent messages.
- Overnight-only campaigns still collide with users who need resets at night.
- Adding workers after a campaign begins does not reliably move an urgent event ahead of already leased backlog.

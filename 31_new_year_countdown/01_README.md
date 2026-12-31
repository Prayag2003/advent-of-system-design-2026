# Day 31 · A New Year countdown for 25 million users

[Interview practice](02_INTERVIEW_QA.md) · [Worked answers](03_solution.md) · [Video project](video-projects/midnight/README.md)

## 1. Problem

At 11:59 PM in Sydney, Mia opens a countdown on a phone that runs 3 minutes slow. At midnight, her browser should celebrate with everyone nearby. A friend in London still has 11 hours to go. Meanwhile, millions of people are about to open the app.

The design has three jobs. Give each city the right deadline, let each device count down locally, and prepare for each city's burst of traffic.

## 2. Requirements

### Functional requirements

- Display the seconds remaining until January 1 at 00:00 in the selected time zone. Default to the device zone when the user has no saved preference.
- Estimate the current time from a server sample and keep the display ticking locally. Recalculate after a suspended tab resumes.
- Schedule an opted-in greeting for the user's chosen city. Keep the city preference stable when the user travels.
- Show the celebration once when the countdown reaches zero. A visitor arriving just after midnight should see the celebration immediately.

### Non-functional requirements

- Support the estimated opening rate in the largest zone and a separate **15×** traffic surge in under **60 seconds**.
- Serve identical page assets from a CDN. Avoid network requests on each tick.
- Start extra capacity before the surge. A new server takes **4 minutes** to become ready.
- Track clock uncertainty. A single round trip gives an estimate. Network asymmetry, device sleep and push delivery delays limit precision.

## 3. Back of the envelope

**Given:** 25,000,000 users, 25% in the largest zone, one third of that zone opening the app in the first 60 seconds after midnight.

| Step | Calculation | Result |
| --- | --- | --- |
| Largest zone | 25,000,000 × 0.25 | 6,250,000 users |
| First minute | 6,250,000 ÷ 3 | About 2,083,333 opens |
| Average over that minute | 2,083,333 ÷ 60 | **34,722 opens/s** |

This is a minute average. A burst in the first few seconds can be higher. An open may involve several asset requests and a time check. Measure those paths independently. The scenario gives no cache hit rate, per-server throughput or distribution of opens within the minute.

For comparison, 1,000,000 already-open pages polling every second would create 1,000,000 requests/s. Local ticking removes that recurring load. The separate 15× example describes growth from a baseline, so it takes a measured baseline to turn that multiplier into a server count. [Traffic peaks](https://www.devmaxx.dev/articles/time-zones-and-traffic-peaks)

## 4. High-level design

```mermaid
flowchart LR
    B[Browser] -->|Page and assets| C[CDN edge]
    C -->|Cache miss| O[Object storage]
    B -->|One fresh time sample| T[Time endpoint]
    N[NTP sources] -->|Clock sync| T
    B -->|Selected city| P[Preferences API]
    P --> D[(Zone and opt-in)]
    Z[IANA zone rules] --> S[Midnight planner]
    D --> S
    S -->|UTC deadlines| Q[Scheduled push jobs]
    Q --> W[Push workers]
    W -->|Greeting| U[Device]
    S -->|Before each peak| A[Scheduled scaling]
    A --> T
    A --> W
```

The CDN serves the same HTML, script and artwork to every city. The browser resolves the deadline using the selected zone and the rules for the event date. A versioned, shared table of precomputed deadlines can also keep browsers and push workers aligned when device time-zone data is stale. [CDN basics](https://www.devmaxx.dev/articles/object-storage-and-cdns) · [CloudFront](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/Introduction.html)

The time endpoint returns a fresh timestamp. The planner uses the same event year and zone rules to enqueue greetings and schedule capacity. The time service, push workers and origin can each have a different bottleneck.

## 5. API and data model

| Interface | Example | Purpose |
| --- | --- | --- |
| `GET /new-year/2027/` | Shared page and versioned assets | Cache at the edge |
| `GET /time` | `{"utc":"2026-12-31T12:59:50.000Z"}` | Stamp the reply near send time. Use `Cache-Control: no-store` and bypass CDN caching |
| `PUT /me/preferences` | `{"zone":"Australia/Sydney","newYearPush":true}` | Validate the IANA identifier and save the choice |
| Event deadline | `2027, Australia/Sydney, 2026-12-31T13:00:00Z` | Resolve January 1 locally and record the rules version |
| Push job | `userId, eventYear, dueUtc, status` | Use a unique user and event key to suppress duplicate jobs |

A UTC offset is the difference between local time and UTC at a particular instant. A zone identifier tells the application which rules to use on a given date. Sydney uses UTC+10 in July and UTC+11 in December. [IANA time zone database](https://www.iana.org/time-zones)

## 6. Request paths and trade-offs

### A phone that runs slow

1. The browser loads the page and resolves the selected city's midnight to a UTC instant.
2. It records a monotonic start time, requests the server time and records the monotonic end time on receipt. A monotonic clock measures elapsed time without jumping when the user changes the wall clock.
3. A **200 ms** round trip suggests **100 ms** for the return trip if both directions are similar and server processing is small. Add that estimate to the server timestamp.
4. Anchor the estimated UTC time to the monotonic end time. On each redraw, subtract the estimated current time from midnight.

```js
const estimatedNow = serverUtcMs + roundTripMs / 2
const elapsed = performance.now() - receivedAt
const remaining = Math.max(0, deadlineUtcMs - estimatedNow - elapsed)
const seconds = Math.ceil(remaining / 1000)
```

Here `receivedAt` is the monotonic time at receipt. If the server replied at 12:59:50.000 UTC, the estimated receipt time is 12:59:50.100. Sydney has **9.9 seconds** left. A simple wall-clock implementation can store the difference between that estimate and the phone's clock. The monotonic anchor avoids later wall-clock adjustments. [High Resolution Time](https://www.w3.org/TR/hr-time-3/) · [NTP](https://www.rfc-editor.org/rfc/rfc5905)

A delayed callback should recompute the remaining time. After sleep or a long disconnect, get a fresh sample when possible. An offline first visit can use an available cached page and the device clock as a best estimate. A failed time check should use bounded retries with jitter.

### Midnight moves west

For the 2026–2027 transition, convert local January 1 midnight to UTC by subtracting the offset in effect at that instant.

| City | IANA zone | Offset | Midnight in UTC |
| --- | --- | --- | --- |
| Auckland | Pacific/Auckland | +13:00 | Dec 31, 11:00 |
| Sydney | Australia/Sydney | +11:00 | Dec 31, 13:00 |
| Tokyo | Asia/Tokyo | +09:00 | Dec 31, 15:00 |
| New Delhi | Asia/Kolkata | +05:30 | Dec 31, 18:30 |
| London | Europe/London | +00:00 | Jan 1, 00:00 |
| New York | America/New_York | −05:00 | Jan 1, 05:00 |

These six cities span **18 hours**. Cities with equal offsets can peak together. Group demand by UTC deadline and add overlapping windows. Recompute future jobs after relevant rule or preference changes.

![The six cities reach midnight from Auckland at 11:00 UTC on December 31 to New York at 05:00 UTC on January 1.](assets/midnight-utc.jpg)

### Prepare for the first minute

![The traffic spike takes less than a minute, but servers take four minutes to start. Capacity is scheduled an hour early.](assets/scheduled-scaling.jpg)

- **One hour before each large wave**, raise the scheduled capacity floor. Warm the page cache and verify that servers pass readiness checks.
- **At midnight**, watch time endpoint latency, cache misses, origin load, error rates and push queue age. Keep reactive scaling for surprises.
- **After the rush**, reduce capacity when the queue drains and the next wave has enough headroom. Recheck opt-in before dispatch. A provider can delay delivery even when the job starts on time.

[AWS scheduled scaling](https://docs.aws.amazon.com/autoscaling/ec2/userguide/ec2-auto-scaling-scheduled-scaling.html) · [Twitter’s traffic spike case study](https://blog.x.com/en/engineering/new-tweets-per-second-record-and-how)

# Day 31 · Worked answers

[Design notes](01_README.md) · [Interview practice](02_INTERVIEW_QA.md)

## Q1. Opens per second

**About 34,722 opens/s.**

- 25,000,000 × 25% = 6,250,000 users in the biggest zone.
- 6,250,000 ÷ 3 ≈ 2,083,333 opens in the first minute.
- 2,083,333 ÷ 60 seconds ≈ 34,722 opens/s on average.

The 20% acceptance range is approximately 27,778–41,667 opens/s. The individual seconds can be busier than the average. [Traffic peaks](https://www.devmaxx.dev/articles/time-zones-and-traffic-peaks)

## Q2. How should the countdown page tick?

**C. Serve one static page through a CDN and count down in the browser.** The browser knows the deadline and can update the screen locally.

- A creates a request per viewer per second.
- B requires a persistent connection and a message per viewer per second.
- D creates a fresh response for every visit and the displayed number starts aging immediately.

[Object storage and CDNs](https://www.devmaxx.dev/articles/object-storage-and-cdns)

## Q3. How should the page correct a slow phone clock?

**C. Ask once and add half the round trip.** With a 200 ms round trip and roughly symmetric paths, the reply is about 100 ms old. Compare the adjusted timestamp with the phone clock to estimate the offset. Use elapsed time for future ticks.

- A repeats the cost of polling and still has network delay.
- B ignores return travel time.
- D inherits any error in the device clock.

An asymmetric path can leave a residual error. [Network Time Protocol](https://www.rfc-editor.org/rfc/rfc5905)

## Q4. When does Sydney get the greeting?

**B. 1 AM, one hour late.** The saved UTC+10 offset schedules the send for December 31 at 14:00 UTC. Sydney is on UTC+11, so the local time is January 1 at 01:00. With `Australia/Sydney`, the planner would choose 13:00 UTC.

A assumes the offset stays fixed. C reverses the direction of the change. D assumes the job runs at midnight UTC. [IANA time zone database](https://www.iana.org/time-zones)

## Q5. In what order does midnight arrive?

**Auckland → Sydney → Tokyo → New Delhi → London → New York.** The original item numbers are **5 → 4 → 3 → 2 → 1 → 6**.

| City | December offset | UTC instant |
| --- | --- | --- |
| Auckland | +13:00 | Dec 31, 11:00 |
| Sydney | +11:00 | Dec 31, 13:00 |
| Tokyo | +09:00 | Dec 31, 15:00 |
| New Delhi | +05:30 | Dec 31, 18:30 |
| London | +00:00 | Jan 1, 00:00 |
| New York | −05:00 | Jan 1, 05:00 |

Subtract the offset from local midnight. The six waves cover 18 hours, including a half-hour boundary in New Delhi.

## Q6. How should the fleet handle the surge?

**B. Scale up on a schedule an hour before each big midnight.** Warm caches and check readiness. Reduce capacity after the rush when the remaining fleet can handle the next wave.

- A detects the spike earlier but servers still need 4 minutes.
- C keeps expensive peak capacity running all year.
- D leaves the busiest minute exposed while new servers start.

[AWS scheduled scaling](https://docs.aws.amazon.com/autoscaling/ec2/userguide/ec2-auto-scaling-scheduled-scaling.html) · [Traffic spike case study](https://blog.x.com/en/engineering/new-tweets-per-second-record-and-how)

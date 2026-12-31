# Day 31 · Countdown interview practice

[Design notes](01_README.md) · [Worked answers](03_solution.md)

## 1. How do you size the first minute?

Start with the largest time zone. A quarter of 25,000,000 users is 6,250,000. One third opening in a minute gives about 34,722 opens/s. Ask for the peak per second and the requests per open before sizing individual services. Add zone populations if their peaks overlap.

## 2. Why can the page be shared across cities?

The page contains the same script and artwork for everyone. It computes the selected city's deadline after loading. A CDN can reuse those bytes for many people. Keep user preferences and the current time outside the shared response.

## 3. How do you correct a slow phone clock?

Measure one request with a monotonic clock. If a reply takes 200 ms round trip, estimate that it was sent 100 ms before receipt. Add 100 ms to the server timestamp and anchor that estimate to the receipt time. A 20 ms outbound trip and a 180 ms return trip would leave the estimate 80 ms behind.

## 4. What if the browser pauses for 12 seconds?

Recompute the time remaining from the deadline whenever the browser redraws. A callback that simply decrements a counter would lose ticks. Recheck the time after device sleep when possible because elapsed-time behavior can vary across platforms.

## 5. What should you store when the user selects Sydney?

Store `Australia/Sydney`. The time-zone rules say which offset applies on January 1. A July offset of +10:00 would make the greeting one hour late. Confirm whether a traveler wants the saved home city or the device's current location.

## 6. Why does a New Delhi peak arrive on the half hour?

New Delhi uses UTC+05:30. Subtract 5 hours and 30 minutes from January 1 at 00:00 to get December 31 at 18:30 UTC. A scheduler that only wakes at whole hours would miss the target.

## 7. What if the time endpoint fails?

Keep the last valid sample and advance it using elapsed time. If there is no sample, show an approximate countdown from the device clock. Retry with backoff and jitter. A retry every second across millions of devices could worsen the outage.

## 8. Can the system promise a push at exactly midnight?

The system can target the dispatch time. Network and provider delays affect delivery. Use a unique job per user and event, recheck consent at send time, and reuse a provider idempotency key where supported. The in-page celebration can run locally without waiting for the push.

## 9. How do you know the fleet is ready?

Schedule capacity ahead of each peak. Check readiness, cache hit rate, origin requests, time endpoint latency and push queue age. A 4-minute startup delay is too long for a 15× increase in under 1 minute. Keep spare capacity if the next zone overlaps the current rush.

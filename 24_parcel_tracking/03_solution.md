# Day 24 · Parcel Tracking worked answers

[Design notes](01_README.md) · [Interview questions](02_INTERVIEW_QA.md)

1. **Capacity.** `22,000,000 × 8 = 176,000,000` scans/day. Ten hours is `36,000 s`. Dividing gives **4,889 scans/s** during the assumed active window. A **2–3×** peak assumption gives **9,778–14,667 scans/s** before extra retry volume. Visualize it as a conveyor with a rate counter.
2. **Append-only log.** Save each distinct accepted scan as its own event. Append corrections as new events. Show the accepted scan cards stacking in a sealed tower.
3. **Derived status view.** Project the saved history into a current badge and a timeline. The tower supplies a read view the tracking screen can query quickly.
4. **Partition by parcel ID.** Route `P-2048` to one lane. Other parcels can go to their own lanes and process in parallel. The lane preserves append order.
5. **Event time and arrival time.** The morning scan happened at **09:00** and arrived at **12:05**. The delivery scan happened at **12:00**. Append the late scan when it reaches the server and place it earlier in the customer timeline.
6. **Status rules.** Keep *Delivered* when an ordinary earlier-stage scan arrives. A clock can drift, so compare plausible scan times and apply valid transitions. A verified correction can explicitly reverse a mistaken delivery.
7. **Idempotency.** Retry scan `S-091` under the same ID. A unique insert combines the check and append atomically. Show two matching scan tokens meeting one accepting gate.
8. **Acknowledge after saving.** Reply *Saved* after commit. If the receipt is lost, the repeat receives another acknowledgment for the original entry.
9. **Queue and consumers.** Follow a scan from scanner to scan API, log, and status worker. A live eligible transition produces a text intent and the text queue feeds the sender.
10. **Subscriptions.** Only opted-in customers receive delivery texts. Save a stable send ID per subscription and transition and send it on retries when the provider supports idempotency. Reconcile an unknown provider result before starting a separate send.
11. **Replay.** Fix the projection code, rebuild a replacement from the log with text side effects disabled, catch up, validate, and switch reads over.

[Further reading · Martin Fowler, Event Sourcing](https://martinfowler.com/eaaDev/EventSourcing.html)

# Day 24 · Parcel Tracking interview questions

[Design notes](01_README.md) · [Worked answers](03_solution.md)

1. **A scan arrives after delivery. Where does it go?** Append the record to the log, place it earlier in the customer timeline by validated scan time, and keep the current status at Delivered.
2. **What if the clock is fast?** Keep raw scan and arrival timestamps. Flag implausible values, use per-source sequence when available, and apply allowed status transitions so ordinary scans cannot reopen a completed delivery.
3. **What if delivery itself was recorded in error?** Append an authorized correction referring to that event and recompute the affected state. Preserve the record of what originally happened in the system.
4. **How many scans per second must the service handle?** About **4,900/s** on average within the assumed 10-hour window. A **2–3×** peak assumption gives **9,800–14,700/s**, before extra retry traffic.
5. **Why partition by parcel ID?** The same parcel goes to one lane. Separate parcels can progress in parallel. The lane order reflects writes, and a scan can still arrive after a later real-world event.
6. **Two retries arrive at the same time. Can they both append?** Use the stable scan ID in an atomic unique insert on the owning shard. Accept one new record and acknowledge an identical repeat. Check mismatched payloads explicitly.
7. **When can the API say “saved”?** After the durable log write commits or after verifying an identical existing record. A lost acknowledgment triggers a retry with the original ID.
8. **How do you avoid a second text?** Persist one intent per subscription, transition, and channel. Respect opt-in, retry with the same send ID, and check what the provider supports for deduplication and uncertain outcomes.
9. **How do you rebuild without texting old customers?** Replay into a separate view with outbound side effects disabled. Catch up to live writes, validate the output, and switch the read pointer.

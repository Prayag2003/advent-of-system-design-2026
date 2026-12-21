# Day 21 · Job scheduler interview questions

[Design notes](01_README.md) · [Worked answers](03_solution.md)

1. **How do you find due reminders among 50,000,000 scheduled rows?**  
   Keep `run_at` in the database and poll the ready-only index ordered by `(run_at, id)` with a due-time bound and small limit. Use DB time. An optional 15-minute queue delay can help with near-term delivery. The table can hold reminders for the whole year.

2. **Two workers see the same due row. How do they claim it safely?**  
   Use a short transaction with `FOR UPDATE SKIP LOCKED`. Set the row running, record the owner and expiry, and increment the generation before committing. Run the handler after commit. Size the batch by free execution slots so jobs start before the lease ages out.

3. **What does the lease prove, and when can another worker run the job?**  
   It grants time-limited ownership of the job row. Renew every 20 s while the worker runs. If the last renewal is immediately followed by a crash, the lease expires 60 s later and the next sweep can add up to 15 s. Actual start also depends on sweep processing, poll delay, capacity, and any backoff.

4. **What if the old worker resumes after reclaim?**  
   Its lease generation is obsolete. Conditional updates prevent it from completing or renewing the new attempt. If it can still act on a downstream system, that system must enforce a fence or deduplicate by effect ID.

5. **The customer starts at 500 credits and both attempts add 100 for December. How do they end at 600?**  
   Use one transaction to insert the unique `credit_920` record and increase the balance only for the winning insert. The losing insert skips the balance update. If the transaction rolls back, the next attempt can apply the credit.

6. **What if the receiver processed the webhook but the connection dropped?**  
   Retry with the same delivery ID `wh_4821`. A cooperating receiver records the ID together with its effect. If the destination cannot deduplicate or reveal the prior result, the timeout may require reconciliation or a business decision about repeat delivery.

7. **How does the report survive leader failure without creating three runs?**  
   Elect one recurring scheduler with an etcd lease. Insert the occurrence under a unique `(schedule_id, scheduled_for)` key and advance the durable cursor in the same transaction. The replacement leader resumes from that cursor. Report delivery still needs idempotency for each recipient.

8. **How many workers are needed in the busiest hour?**  
   Peak rate is `(100,000,000 ÷ 86,400) × 3 ≈ 3,472.22 jobs/s`. Multiply by 8 s for about 27,778 concurrent jobs, then round up after dividing by 20. The floor is **1,389 workers** before retries and spare capacity.

9. **What if an endpoint goes down and every worker retries together?**  
   Cap exponential backoff and randomize the retry time. Apply endpoint-level limits and keep retries from taking all slots needed for new work. Quarantine permanent or exhausted failures in a dead-letter queue and preserve the delivery key on replay.

10. **How would you scale the table and detect a missed schedule?**  
    Shard the ready and expiry scans, assign workers to shards, and batch claim and expiry updates. Track first-attempt start lag, expired lease recovery lag, and recurring cursor age by shard. Revisit partitioning if one tenant or the midnight burst dominates a shard.

11. **Why add an outbox when the Jobs table is already durable?**  
    Direct database polling needs no outbox. If the dispatcher also sends an SQS wake-up, use one transaction to record the dispatch decision and the pending message. A relay can publish it after a restart. If the relay sends twice, each wake-up leads to the same conditional database claim.

12. **Does a message in an SQS dead-letter queue mean the job failed three times?**  
    SQS counts receives on the wake-up message. The Jobs table counts actual execution attempts. Inspect the job row to confirm its outcome and replay the job through the scheduler with its delivery ID preserved.

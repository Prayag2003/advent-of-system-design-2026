# Day 26 · Worked answers

[Design notes](01_README.md) · [Interview questions](02_INTERVIEW_QA.md)

## Q1 · The last Deluxe room — A

**Check and decrement in one update.** Both requests target the same inventory row for the hotel, room type and night. Jensen’s update changes 1 to 0. Mr. Trump’s update waits, checks the latest count and affects zero rows. Save the hold only if the update succeeds, inside the same transaction.

- **B** leaves a gap between the read and the insert at Read Committed.
- **C** allows another writer in when the Redis lease expires before checkout finishes.
- **D** moves the gap closer to the insert. Two guests can still pass the second read together.

[PostgreSQL transaction isolation](https://www.postgresql.org/docs/current/transaction-iso.html) · [Transactions and locking](https://www.devmaxx.dev/articles/database-transactions-and-locking)

## Q2 · A busy hotel — B

**Use a short row lock.** At 200 attempts/s and a 90% conflict rate, about 180 attempts/s fail their version check. If each retries, that creates another 180 requests before accounting for conflicts on those retries.

A guarded update already acquires a row lock. Use `SELECT … FOR UPDATE` when the transaction needs to read the row before making a more complex decision. Commit before payment. App server memory splits the count between servers, serializable transactions can still require retries, and immediate retries add load. [PostgreSQL row locks](https://www.postgresql.org/docs/current/explicit-locking.html)

## Q3 · Booking order — 1 → 2 → 3 → 4 → 5

1. Search reads availability from a replica.
2. The primary reserves the requested nights and commits a 10-minute hold.
3. The payment provider charges the card using a stable idempotency key.
4. A verified payment confirms the hold if it is still HELD and unexpired.
5. The guest receives a confirmation after the booking commits.

If the deadline passes first, the expiry transaction returns the room once. Refund a late successful charge and skip the confirmation.

## Q4 · Matching

| Tool | What it does |
| --- | --- |
| P1 · Unique constraint on room and night | Rejects a second active booking of the same physical room for that night. |
| P2 · SELECT … FOR UPDATE | Makes other writers of that row wait until the transaction finishes. |
| P3 · Version column | Detects a change since the application last read the row. |
| P4 · Hold with an expiry | Reserves the room during payment and lets the system return it after the deadline. |

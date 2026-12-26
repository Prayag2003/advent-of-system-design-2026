# Day 26 · Hotel booking interview questions

[Design notes](01_README.md) · [Worked answers](03_solution.md)

## 1. How can both guests see the last room?

A replica may be a few seconds behind the primary. Two searches can also happen before either guest checks out. The search page shows an estimate. The primary must still grant a hold.

## 2. What does a room-night represent?

One room for one night. Checking in on December 31 and checking out on January 2 needs two nights. Use the hotel’s local calendar for the stay and a precise timestamp for the payment deadline.

## 3. How much search traffic should the site handle?

About **60 million searches per day**. With a 3× peak, that is about **2,083 searches/s** and **7 bookings/s**. These estimates assume the same peak multiplier for both. The number of checkout attempts depends on retries and abandoned holds.

## 4. Why does a transaction around a read and an insert still allow two bookings?

At Read Committed, each transaction can read a count of 1 before either inserts its booking. A conditional decrement forces both writers to compete for the same row. A uniqueness constraint can also reject a duplicate physical-room assignment. [PostgreSQL isolation levels](https://www.postgresql.org/docs/current/transaction-iso.html)

## 5. When should you use a version check?

Use optimistic locking when concurrent changes are rare. A writer that read version 7 updates only if the row still has version 7. If another writer has already saved version 8, the first writer must read again. With two rooms initially available, the first writer leaves one room. The second writer can retry with version 8 and take it. A conflict alone tells you nothing about whether the hotel sold out.

## 6. What happens if one night in a three-night stay is full?

Roll back the entire transaction. If December 31 was available but January 1 is full, return December 31 to its original count. Process dates in the same order across requests to reduce deadlocks.

## 7. Why release the lock before charging the card?

A database lock protects a short write. A 10-minute hold protects the room while the guest pays. Commit the inventory decrement and hold together, release the lock and then call the payment provider.

## 8. What if the payment callback and expiry worker arrive together?

Both must change the same HELD record. Confirmation requires a verified payment and a time strictly before the deadline. Expiry wins at or after the deadline. The successful transition and its inventory or booking effects commit together. If a late charge succeeds after expiry, refund it once.

## 9. What if the app retries a payment after a timeout?

Use the same idempotency key for the same logical charge. Store the payment reference and check the provider’s result when the outcome is uncertain. A new payment attempt needs its own identity only after the first attempt has a known outcome. [Stripe idempotent requests](https://docs.stripe.com/api/idempotent_requests)

## 10. Does a unique room-night constraint solve every inventory problem?

It prevents two active assignments to Room 312 for the same hotel and night. If checkout sells a room type, first protect the available count for that type. Assign a physical room later and enforce uniqueness on the assignment. A multi-night booking that requires the same physical room also needs a room available on every night. [PostgreSQL constraints](https://www.postgresql.org/docs/current/ddl-constraints.html)

## 11. How does pessimistic locking differ from explicit locking?

Pessimistic locking is the decision to lock before making a change. Explicit locking is a way to ask the database for that lock. For example, `SELECT … FOR UPDATE` locks the chosen inventory row while the app checks the count and creates a hold. Another writer waits until the transaction ends. A plain `SELECT` can still see the last committed value. [PostgreSQL row locks](https://www.postgresql.org/docs/current/explicit-locking.html)

## 12. Does every booking need a separate lock statement?

For a simple count, a single conditional update is enough. The database locks the row as part of the update and checks that a room remains. Use an explicit lock when the app needs to inspect the current row and make several related decisions before saving. [PostgreSQL Read Committed behavior](https://www.postgresql.org/docs/current/transaction-iso.html)

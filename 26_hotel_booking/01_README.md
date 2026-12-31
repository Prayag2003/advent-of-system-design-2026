# Day 26 · Hotel booking

[Interview questions](02_INTERVIEW_QA.md) · [Worked answers](03_solution.md) · [English video](media/Day26-Hotel-Booking-English.mp4) · [Animation project](video-projects/resort/README.md)

## 1. Problem

On New Year’s Eve, Jensen and Alice and Mr. Trump both receive a confirmation for Room 312. The beach resort had only one Deluxe room left. How can both phones show availability while only one checkout succeeds?

A **room-night** is one room for one night. A stay from December 31 to January 2 consumes two room-nights, December 31 and January 1. January 2 is checkout day.

The bug is a **race condition**. Both app servers read the last available room before either saves a booking. The fix is to make the availability check and the reservation one database operation.

## 2. Requirements

### Functional

- Search by city, dates and party size. Show a room type only when it fits the party and has capacity on every requested night.
- Reserve every night together for **10 minutes** while the guest pays. Return the inventory when an unpaid hold expires.
- Confirm a paid, unexpired hold once. Refund an accepted charge if the hold has already expired.
- Send confirmation after the booking commits. Show alternatives when the final room sells out.

### Non-functional

- Prevent overselling, including during retries or simultaneous requests. The primary database decides availability at checkout.
- Keep searches responsive at an estimated peak of **2,083 searches/s**. Search can tolerate a few seconds of replication lag.
- Handle an estimated **7 bookings/s** at peak across the site. A single hotel can receive many more attempts than the number of successful bookings.

## 3. Back of the envelope

**Given:** **200,000 bookings/day**, **300 searches per booking**, busiest hour at **3×** the daily average, **10 minutes** per unpaid hold.

| Measure | Calculation | Estimate |
| --- | --- | --- |
| Searches per day | 200,000 × 300 | 60,000,000 |
| Average bookings per second | 200,000 ÷ 86,400 | 2.31 |
| Average searches per second | 60,000,000 ÷ 86,400 | 694 |
| Peak bookings per second | 2.31 × 3 | 6.94 |
| Peak searches per second | 60,000,000 × 3 ÷ 86,400 | 2,083 |

Assume searches and bookings peak together. The **200 attempts/s** at one hotel in Q2 is a separate contention example. A failed attempt is not a new booking. The prompt leaves the abandonment rate, stay length and search latency target open.

## 4. High-level design

```mermaid
flowchart TD
    Guests[Guests] --> App[App servers]
    App -->|Search city, dates, party| Replicas[(Read replicas)]
    App -->|Reserve and confirm| Primary[(Primary database)]
    Primary -->|Replicate changes| Replicas
    App -->|After hold commits| Pay[Payment provider]
    Pay -->|Payment result| App
    Expiry[Expiry worker] -->|Release expired holds| Primary
    Primary -->|Committed notification records| Mail[Email worker]
    Mail --> Guests
```

Search reads replicas, which may still show **1 left** after the primary has recorded **0 left**. The app checks the primary on checkout. A booking never depends on a search result being fresh.

The primary owns inventory, holds, confirmed bookings and pending notifications. The payment provider owns the charge. The expiry worker and the payment callback compete to change the same hold.

![The replica still shows one room while the primary shows none. The booking checks the primary.](assets/primary-check.jpg)

## 5. API and data model

| Request | Example |
| --- | --- |
| Search | `GET /rooms?city=Goa&arrival=2026-12-31&departure=2027-01-01&guests=2` |
| Start checkout | `POST /holds` with `hotel_id=42`, `room_type=Deluxe`, the stay dates and `checkout_id=J312` |
| Pay | `POST /holds/H312/pay` with `Idempotency-Key: pay-H312` |
| Look up result | `GET /holds/H312` returns the current state and expiry time |

The dates and identifiers are illustrative. The inventory row represents a **room type**. Room 312 is the physical room assigned to the winning booking.

| Record | Key and important fields |
| --- | --- |
| Inventory | `(hotel_id, room_type, night)`, capacity, remaining count, optional version |
| Hold | `hold_id`, unique checkout ID, guest, state, expiry time |
| Hold nights | `(hold_id, night)`, quantity and inventory key |
| Booking | Unique hold ID, payment reference, assigned room |
| Room assignment | Unique `(hotel_id, room_id, night)` for active assignments |
| Outbox | Unique event ID, booking ID, delivery status |

### Optimistic locking

Imagine a hotel with **two** Deluxe rooms left. Jensen and Mr. Trump each read the inventory row. It says `rooms_left = 2` and `version = 7`. The version is a revision number that increases whenever the row changes. Both guests can decide what to do without holding a database lock while they think.

When they save, each request includes the version it read. The database checks that version and applies the change in one statement.

```sql
UPDATE inventory
SET rooms_left = rooms_left - 1,
    version = version + 1
WHERE hotel_id = 42
  AND room_type = 'Deluxe'
  AND night = DATE '2026-12-31'
  AND rooms_left > 0
  AND version = 7
RETURNING rooms_left, version
```

| Action | Guest's version | Database after the action | Result |
| --- | --- | --- | --- |
| Both guests read | 7 | 2 rooms, v7 | Both see the same starting point |
| Jensen saves first | 7 | 1 room, v8 | One row changed |
| Mr. Trump tries to save | 7 | 1 room, v8 | Zero rows changed |
| Mr. Trump reads again and retries | 8 | 0 rooms, v9 | One row changed |

The failed update means the original conditions no longer match. A fresh read tells the app whether a retry is possible. If the room is gone, stop. If a room remains, check the booking details again and retry with the fresh version. Each successful update must advance the version.

![The old copy is at version 7. The fresh version 8 still has one room available.](assets/version-check.jpg)

This also works for a customer profile. Suppose one person changes the phone number and another changes the address. When the second person saves an old copy, the version check detects the conflict. The app can reload the profile and preserve the new phone number. [Microsoft's optimistic concurrency guide](https://learn.microsoft.com/en-us/ef/core/saving/concurrency)

### Pessimistic locking and explicit locks

When many requests compete for the same row, repeated version checks can waste work. Pessimistic locking makes writers take turns by locking the row before making the decision. **Explicit** means the application asks the database for the lock directly. Here is the first statement inside a short PostgreSQL transaction.

```sql
SELECT rooms_left
FROM inventory
WHERE hotel_id = 42
  AND room_type = 'Deluxe'
  AND night = DATE '2026-12-31'
FOR UPDATE
```

Jensen locks the row and reads 1. Mr. Trump tries to lock the same row and waits. Jensen saves the hold, decrements the count and commits. The lock releases. Mr. Trump now reads 0 and stops. If Jensen had rolled back, Mr. Trump could have found 1 instead.

An ordinary query can still read the last committed value while the writer holds the row lock. Other writers of that row wait. Keep the transaction short, because every waiting writer adds latency. [PostgreSQL explicit locking](https://www.postgresql.org/docs/current/explicit-locking.html)

### Reserve the last room with one conditional update

When the entire decision is whether the count is positive, PostgreSQL can check and decrement it in one statement. The update itself acquires the necessary lock.

```sql
UPDATE inventory
SET rooms_left = rooms_left - 1
WHERE hotel_id = 42
  AND room_type = 'Deluxe'
  AND night = DATE '2026-12-31'
  AND rooms_left > 0
RETURNING rooms_left
```

If the statement returns one row, the transaction can create the hold. For an existing inventory row, zero rows means the count is exhausted. At PostgreSQL’s Read Committed level, a competing update waits and then checks the condition against the updated row. If other writers use the version check, this update must also increment `version`. [PostgreSQL transaction isolation](https://www.postgresql.org/docs/current/transaction-iso.html)

### Choose exactly one outcome

```mermaid
stateDiagram-v2
    [*] --> HELD: Reserve all nights and commit
    HELD --> CONFIRMED: Paid before expiry
    HELD --> EXPIRED: Deadline reached
    CONFIRMED --> [*]: Send confirmation
    EXPIRED --> [*]: Return rooms once
```

For hold H312, confirmation requires verified payment and `state = 'HELD' AND expires_at > clock_timestamp()`. Expiry requires `state = 'HELD' AND expires_at <= clock_timestamp()`. Use primary database time and evaluate the deadline after obtaining the hold row lock.

Each handler changes the state and checks the affected row count in a short transaction. The winner either creates the booking and notification record or returns the reserved nights. The losing handler changes zero rows. A repeated callback for an already confirmed charge returns the booking. A successful late charge against an expired hold schedules a refund keyed by the charge ID.

## 6. Request paths and trade-offs

1. **Two guests click Book.** Jensen’s update changes the count from 1 to 0. The app creates H312 and commits. Mr. Trump’s update sees 0 and changes no rows. He can choose another room.
2. **A stay spans three nights.** Process December 31, January 1 and January 2 in date order. If January 1 is full, roll back the earlier decrement and stop. The guest keeps no partial reservation. Consistent ordering reduces deadlock risk. [PostgreSQL row locks](https://www.postgresql.org/docs/current/explicit-locking.html)
3. **The guest pays.** Release database locks at commit. The 10-minute hold protects the room while the guest enters card details. Retry the same charge with the same payment key. [Stripe idempotent requests](https://docs.stripe.com/api/idempotent_requests)
4. **The response gets lost.** Reuse the checkout ID to retrieve the original hold. A repeated payment callback cannot create a second booking because the hold has already changed state and the booking has a unique hold ID.
5. **The expiry worker runs twice.** Only the first transaction can move H312 from HELD to EXPIRED. Restore the count in that same transaction. A crash before commit rolls back both changes.
6. **The email service fails.** The booking and its pending notification commit together. The worker retries delivery using a stable notification ID. If the email provider supports deduplication, pass that ID through.

For a concrete comparison, suppose 200 updates attempt to save and 90% conflict. That produces 180 failed attempts. If each one retries once, the database sees 180 more attempts. A short row lock can replace repeated retries with waiting. Which approach performs better depends on how often writes collide and how long the lock lasts. [Transactions and locking](https://www.devmaxx.dev/articles/database-transactions-and-locking)

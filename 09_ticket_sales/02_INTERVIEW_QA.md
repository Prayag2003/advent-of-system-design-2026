# Day 9 · Ticket Sale Interview Practice

[Design notes](01_README.md) · [Worked answers](03_solution.md) · [Box-office slides](slides/index.html)

## 1. Trace two fans trying to hold A12 from different servers

**Answer.** Run one guarded database update against the same seat row and check how many rows changed.

- If two reads both report open, neither read reserves the seat.
- The first committed update wins. The other sees the updated row and changes zero rows while the hold remains active.
- A local lock protects one process. If you choose a database row lock instead, keep the read and write in the same short transaction.

## 2. Estimate the opening load. Can you size checkout from it?

**Answer.** The opening-minute average is about **333,333 requests/s** across the sale site.

- 2,000,000 fans × 10 requests/fan = 20,000,000 requests.
- Divide by 60 seconds. Individual seconds can exceed the average.
- Load-test checkout separately. Admission in fans/s depends on request mix, work per admitted fan, in-flight concurrency, and database and payment capacity.

## 3. Where do you put the waiting room, and what happens when checkout slows?

**Answer.** Put it before checkout. Admit the next fans only as fast as checkout can serve them.

- A refresh resumes the same queue ticket, and status requests stay away from the seat database.
- A signed pass grants admission for a particular sale and session.
- Slow or stop new admission when checkout or the database approaches saturation. Reserve capacity for existing holds to finish.
- A rate limiter still helps with abusive traffic. Fair admission requires a queue.

## 4. Maya closes the tab with A12 held. What makes the seat available again?

**Answer.** A hold expires after ten minutes. The next atomic claim treats that hold as expired using database time.

- A hold at 10:02 can be replaced at 10:12 or later.
- The new claim writes a fresh hold ID. A delayed callback or cancel from the old attempt cannot affect it.
- Cleanup may help reporting and storage. Reclaiming inventory works without it.

## 5. Trace a successful checkout and a payment result that arrives late

**Answer.** Queue → admit → hold → pay → finalize against that exact hold.

- Recheck the hold ID, owner, and expiry under the database’s write authority.
- If a late authorization loses the seat check, void it. If it was already captured, refund it.
- With separate capture, reserve the validated seat durably while capture is pending. If the response is lost, reconcile before releasing it or retrying with the same key.

## 6. What if the database fails over mid-sale?

**Answer.** Pause new inventory writes until the replacement writer can safely continue from acknowledged state.

- Fence the old writer so the two writers cannot sell the same seat independently.
- Preserve acknowledged commits. Use the order and idempotency record to resolve a lost response.
- Keep the waiting room available during the pause. The availability trade-off is checkout waiting time.

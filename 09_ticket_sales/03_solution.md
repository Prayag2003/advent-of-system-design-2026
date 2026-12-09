# Day 9 · Ticket Sale Worked Answers

[Design notes](01_README.md) · [Interview practice](02_INTERVIEW_QA.md) · [Interactive roadmap](roadmap/index.html)

| Question | Answer |
| --- | --- |
| 1 · Seat race | **C.** One conditional update, then check the row count. |
| 2 · First-minute estimate | **≈333,333 requests/s.** |
| 3 · Protect checkout | **D.** A waiting room with paced admission. |
| 4 · Abandoned seats | **A.** A hold expires after 10 minutes unless the sale is completed. |
| 5 · Order the flow | **Join → admit → hold → pay → finalize.** |

## Q1 · Close the gap between read and write

The exercise sketch is `UPDATE seats SET holder = 7 WHERE id = 12 AND holder IS NULL`. The database tests availability as part of the write. One committed row grants the seat to the winner. A competing update gets zero rows once the predicate fails. The full design adds event scope, a unique hold ID, expiry and a terminal sold state.

With Redis as an optional first check, `SET seat:hold:tour-1:A12 hold-maya-7f2 NX EX 600` lets one attempt create the temporary key on the current primary. Checkout still runs the guarded SQL update before granting a hold. [Redis example and safe release](01_README.md#redis-as-a-first-check-for-competing-holds)

| Choice | Reason |
| --- | --- |
| A · App server memory lock | Maya and Ravi hit different servers. Each server can acquire its own lock. |
| B · Faster cache read | The time between the read and write remains. A cached seat map can also show old availability. |
| C · Conditional update | The shared database changes the row only while it meets the condition. |
| D · Read again before writing | Both requests can complete the second read before either writes. |

## Q2 · Estimate the first minute

**Given:**

- 2,000,000 fans
- 10 requests per fan in the first minute
- 60 seconds in the minute
- 10-minute hold, used for seat availability

~~~text
2,000,000 fans × 10 requests/fan = 20,000,000 requests
20,000,000 requests ÷ 60 seconds ≈ 333,333 requests/s
~~~

The exercise accepts estimates within 20%, or about **266,667–400,000 requests/s**. The answer is the average offered request rate for that minute. Size the waiting room for bursts within that window and meter checkout against measured capacity.

## Q3 · Pace admission

Give fans a stable place in line and issue a signed pass when their turn comes. Checkout checks admission on its entry and hold routes.

| Choice | Reason |
| --- | --- |
| A · Return 429 whenever capacity is full | A limiter sheds load, but retries can amplify requests and retry timing determines who gets through. |
| B · Cache the sale and checkout pages | A CDN handles reads. Holds and sales still write authoritative inventory. |
| C · Scale app servers at 70% capacity | The burst can arrive before new instances are ready. Extra servers can also put more pressure on the seat database. |
| D · Pace a waiting room | The site can serve the line independently, and checkout sees controlled admission. |

## Q4 · Expire the hold at 10 minutes

Store `held_until` with the hold. Treat `held_until <= database time` as expired when a new request tries to claim the row. Finalization also checks that the hold belongs to the order and is still live.

| Choice | Reason |
| --- | --- |
| A · Expiring hold | The seat is claimable at the deadline, including when the fan closes the tab or loses connection. |
| B · Nightly cleanup | Abandoned holds can block the seat through the entire live sale. |
| C · Release only on payment or cancel | Closing the tab may leave the seat held indefinitely. |
| D · Charge before reserving | The seat can be gone by the time the charge completes, leaving a refund. |

## Q5 · Put the steps in order

1. The fan joins the waiting room and gets a place in line.
2. The waiting room admits them when their turn comes. Checkout validates the pass.
3. One conditional update holds their seat for ten minutes.
4. The fan pays through the payment provider.
5. Checkout confirms the sale only while the claim for that payment still owns the seat.

The last check matters because payment can finish after expiry. In the exercise flow, reject a late result and refund any completed charge. With separate authorization and capture, validate the hold after authorization, reserve the order for capture, and void the authorization if validation fails. Confirm the ticket after capture succeeds.

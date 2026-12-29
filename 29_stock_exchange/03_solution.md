# Day 29 · Stock exchange worked answers

[Design notes](01_README.md) · [Interview practice](02_INTERVIEW_QA.md)

## Q1. Who trades first?

**B. Carol 200, then Alice 400.** Carol's higher bid wins even though she arrived last. She trades at $50.06. The remaining 400 sell at $50.05 to Alice, who arrived before Bob at that price.

Alice keeps 100 shares ahead of Bob's 300. A reverses the tie-breaker, C splits the fill proportionally and D ignores Carol's better price.

## Q2. How many shares rest?

**200 shares at $50.11.**

| Ask | Shares taken | Buy quantity remaining |
| --- | ---: | ---: |
| $50.10 | 400 | 700 |
| $50.11 | 500 | 200 |
| $50.12 | 0 | 200 |

The buyer cannot pay $50.12. The 800 shares there remain on the ask side. The 200 unfilled shares become a bid at the buyer's limit.

## Q3. How should one stock be matched?

**B. Use one writer for this stock and run independent books on other cores.** Each command sees the result of the previous one. A lock in A can allow a later command to win. Sorting fills in C cannot change who traded. The example database commit in D takes 1 ms, ten times the 100 µs budget.

## Q4. Opening minute load

**About 14,957 orders/s** for the busiest stock.

- 6.5 hours × 3,600 seconds/hour = 23,400 seconds.
- 700,000,000 ÷ 23,400 ≈ 29,915 orders/s across the exchange on average.
- 700,000,000 ÷ 23,400 × 10 × 0.05 ≈ 14,957 orders/s for the busiest stock at the open.

This uses the question's 700 million orders. The [article](https://www.devmaxx.dev/articles/order-books-and-matching) uses a separate 500 million example. The exercise's million-per-second figure is an illustrative capacity assumption.

## Q5. What happens to one order?

1. The trader submits a limit order.
2. The gateway validates the order and checks the trader's limits.
3. The sequencer assigns the next number and records the command in the durable log.
4. The engine applies the command to the book.
5. Both parties receive their fills. The market data feed publishes the updated quotes.

## Q6. How do you recover the book?

**D. Load the snapshot and replay every subsequent command in sequence order.** A snapshot through 40 means the first replayed command is 41. Include cancellations and orders that never traded.

A loses original priority. B can misorder events when gateway clocks disagree. C misses resting orders and cancellations. A standby that processes the same journal can reduce recovery time. [LMAX architecture](https://martinfowler.com/articles/lmax.html)

## Q7. Match each component to its job

| Component | Job |
| --- | --- |
| Order book | Holds resting orders by price and then time. |
| Sequencer | Gives every accepted command its position in the agreed order. |
| Snapshot | Saves state through a known sequence so recovery can skip earlier events. |
| Market data feed | Publishes the best prices after changes. |

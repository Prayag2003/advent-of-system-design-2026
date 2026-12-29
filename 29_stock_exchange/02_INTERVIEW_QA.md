# Day 29 · Matching engine interview practice

[Design notes](01_README.md) · [Worked answers](03_solution.md)

## 1. Why does the last buyer get the first trade?

Carol bids $50.06. A seller willing to accept $50.05 gets the best eligible resting price first. Time matters only when two orders share a price.

## 2. Does a partial fill move an order to the back?

Under the exercise's price-time rule, Alice's remaining 100 shares retain their original priority. A new order at that price would join behind Bob.

## 3. How can the book support fast cancellations?

Keep an order ID index that points to the order's node in its price queue. Unlink it, update the level's total and remove an empty level. Sequence the cancellation with new orders.

## 4. What happens if a cancellation races a sell?

If the cancellation comes first, the seller sees the reduced book. If the sell comes first, the cancellation can remove only the unfilled remainder. The sequence number settles the race.

## 5. Why use integer prices?

Integer cents avoid rounding ambiguity when grouping orders by price. A venue with a different tick size can store integer ticks instead.

## 6. Can several workers safely share one book?

They can prepare independent work in parallel. A single writer applies the commands in sequence. A lock around a price level alone does not preserve that sequence.

## 7. What does the Disruptor do?

It lets several consumers read the same event from a reusable ring. Each consumer tracks its own progress. In LMAX the core waits for decoding, journaling and replication before applying the event.

## 8. How does LMAX differ from one thread per stock?

Fowler describes one thread for business logic across markets. The exercise assigns a writer to each book and can distribute independent books across cores. Both designs keep the state changes ordered.

## 9. What must a snapshot contain?

Save the remaining quantity and priority of every order, plus the last applied sequence. Include any other state that affects decisions, such as applicable rules and deduplication records.

## 10. What if the engine crashes after a fill but before the trader receives it?

Replay the committed command, reconstruct its execution report and use a stable fill ID. A recipient can deduplicate a repeated report. Only the active engine should publish.

## 11. Why separate private fills from public market data?

Traders need details of their own executions. Subscribers need market information such as the best bid and ask. A private fill can change quantity while the best price stays the same.

## 12. What would you benchmark?

Measure end-to-end latency during bursts, including durable log writes, queue time, matching and output delivery. Include orders that sweep several levels and a standby takeover. A high average throughput can hide slow individual orders.

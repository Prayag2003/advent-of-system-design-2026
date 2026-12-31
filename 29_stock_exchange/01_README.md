# Day 29 · How a stock exchange matches orders

## 1. Problem

Alice arrives first. Carol arrives last. A seller offers 600 shares. Carol gets the first trade and Bob gets nothing. Is the exchange being fair?

It depends on the rule. This exchange uses **price-time priority**. It chooses the best eligible price first and uses arrival order to break ties at that price. The system has to apply that rule even when orders arrive through different gateways or the engine crashes.

## 2. Requirements

### Functional requirements

- Accept limit buys, limit sells and cancellations. Check the trader's permissions and limits before accepting an order.
- Match against the best eligible resting order. Keep any remaining quantity on the book for a regular resting limit order.
- Send private execution reports to both parties and publish changes to the best bid and ask.
- Recover open orders, remaining quantities and queue positions after a crash.

### Non-functional goals

- Preserve a single authoritative sequence for each book. Replaying the same commands from the same state must reproduce the same fills.
- Target **100 µs** from arrival to response in the exercise. Measure gateway checks, sequencing, durable logging, matching and delivery together. A **1 ms** commit on the critical path would exceed the entire target.
- Keep the book in memory and design the journal and failover path for the required durability. A fast match alone says little about end-to-end latency.

## 3. Back of the envelope

**Given:** 700 million orders in a 6.5-hour session, a 10× opening burst and a 5% share for the busiest stock.

The busiest book sees about **14,957 orders/s** in the opening minute under these assumptions. That supports testing a single writer for the book. Measure tail latency on the real workload, including cancellations and orders that cross several levels. [Worked calculation](03_solution.md#q4-opening-minute-load)

## 4. High-level design

```mermaid
flowchart LR
    T[Traders] --> G[Gateway]
    G -->|Validated commands| S[Sequencer]
    S -->|Numbered events| J[(Durable journal)]
    J -->|Committed sequence| E[Single writer per book]
    J -->|Same sequence| R[Standby]
    E --> B[(In-memory book)]
    E -->|Private fills| T
    E -->|Quote changes| F[Market data feed]
    B -->|State and last sequence| P[(Snapshot)]
    P -->|Restore| R
```

The **gateway** validates the message and checks available limits. The **sequencer** establishes the order in which accepted commands take effect. The **journal** records those commands before matching. The **engine** owns the book and produces fills and quote changes. The **standby** applies the same inputs and stays ready to take over.

## 5. API and data model

A buyer submits a limit order. Use integer cents for this example so price comparisons are exact.

```json
{"clientOrderId":"A1","symbol":"XYZ","side":"BUY","limitCents":5005,"shares":500}
```

The exchange assigns a sequence number after validation. A retry with the same trader and client order ID should return the original outcome. A cancellation names the order and enters the same sequence as new orders.

| Structure | Purpose |
| --- | --- |
| Bid levels | Highest price first |
| Ask levels | Lowest price first |
| Queue at each price | Earliest resting order first |
| Order ID index | Locate an open order for cancellation |
| Snapshot | Save all open quantities, queue positions and the last applied sequence |

A price level can use a FIFO queue. A sorted map of levels lets the engine find the best price and remove empty levels. A partial fill reduces the quantity at the head of the queue while preserving its position.

## 6. Follow a trade through the book

### What a limit means

A buyer's limit is the **most** they will pay. A seller's limit is the **least** they will accept. A bid is a buy order and an ask is a sell order. An order that waits for a match is **resting**.

The difference between the highest bid and lowest ask is the **spread**. For example, a $50.06 bid and a $50.10 ask leave a $0.04 spread. A sell at $50.05 can trade with either bid at $50.05 or above.

![The order book shows green bids beside orange asks. Carol leads with 200 shares at $50.06.](assets/order-book.jpg)

### Why Carol goes first

| Arrival | Buyer | Bid | Waiting before | Filled | Waiting after |
| --- | --- | --- | ---: | ---: | ---: |
| 3 | Carol | $50.06 | 200 | 200 | 0 |
| 1 | Alice | $50.05 | 500 | 400 | 100 |
| 2 | Bob | $50.05 | 300 | 0 | 300 |

The seller's 600 shares meet Carol's 200 first. The trade uses **Carol's resting price of $50.06**. At $50.05, Alice was first, so the remaining 400 go to her. Alice's last 100 stay ahead of Bob's 300. The next best bid is $50.05 for 400 shares in total.

![Alice fills 400 of her 500 shares and keeps the remaining 100 ahead of Bob.](assets/partial-fill.jpg)

### How a buy walks the book

Reset the book. A buyer wants 1,100 shares at $50.11 or less. The engine takes 400 at $50.10 and 500 at $50.11. The next ask is $50.12, so the buyer stops there. The remaining **200 shares rest as a new bid at $50.11**. The 800 shares at $50.12 stay available.

For each match, take the smaller of the two remaining quantities. Remove an exhausted order and continue until the incoming order is filled or the best opposite price falls outside its limit. [Order books and matching](https://www.devmaxx.dev/articles/order-books-and-matching)

### Why a single writer helps

Suppose two buyers want the last share. If the commands are numbered 41 and 42, the first must see the share and the second must see the result. A lock prevents simultaneous edits but cannot guarantee that command 41 acquires it first. A single writer reads commands in sequence. Independent books can run on separate cores.

## 7. The LMAX architecture

Martin Fowler describes a design with **one business-logic thread across markets**. The exercise assigns one writer to each book. Both designs preserve a predictable order for state changes. LMAX runs independent input and output work concurrently around its core. [The LMAX Architecture](https://martinfowler.com/articles/lmax.html)

```mermaid
flowchart TD
    N[Network receiver] --> I[Input Disruptor ring buffer]
    I --> D[Decode message]
    I --> J[Write durable journal]
    I --> R[Replicate input]
    D --> C[Single-threaded business logic]
    J --> C
    R --> C
    C --> O[Output Disruptors by topic]
    O --> M[Encode messages]
    M --> S[Send to subscribers]
```

The **Disruptor** coordinates work using a shared ring of reusable slots. Imagine event 41 arriving in one slot. The decoder, journal writer and replicator can read that event in parallel. Each tracks progress with its own sequence counter. The core waits until all three have finished the required work for 41, applies it in sequence and emits results. The producer checks progress before reusing a slot.

![The decoder has reached event 40, while the journal and replica are at 39.](assets/disruptor.jpg)

The core can process event 40 once all three readers have reached it.

The ring is temporary. The durable journal is what lets the exchange recover. Output Disruptors handle encoding and delivery by topic, keeping network work outside the business-logic thread. [Input and output Disruptors](https://martinfowler.com/articles/lmax.html)

## 8. Recover a crashed book

![The snapshot at 40 shows Alice and Bob. Command 41 cancels Alice’s order and command 42 fills 100 shares for Bob.](assets/replay.jpg)

1. Load a snapshot through sequence 40. It includes the remaining quantities and FIFO order at every price.
2. Apply each logged command starting at 41. If 41 cancels Alice's last 100 and 42 sells 100 at $50.05, Bob now trades. Reversing the commands would give Alice that fill.
3. Stop at the last committed sequence. Check for gaps before accepting more orders.
4. Ensure only the active engine can publish. Give fills stable IDs so recipients can recognize a repeated report after failover.

This is **event sourcing**. The journal contains the inputs that recreate the state. A trade table misses unfilled orders and cancellations. A standby can consume the journal continuously, reducing the work at takeover. LMAX runs replicas that process the same input and selects one processor's output. [LMAX recovery](https://martinfowler.com/articles/lmax.html)

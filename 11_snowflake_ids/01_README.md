# Day 11 · Snowflake IDs

[Slides and videos](slides/index.html) · [MP4 clips](media/README.md) · [Interview questions](02_INTERVIEW_QA.md) · [Worked answers](03_solution.md) · [Series index](../README.md)

## Problem

Maya and Ravi send messages at nearly the same time. Different app servers handle their requests. Each server needs a unique 64-bit ID before it inserts the message on a shard. The conversation view uses those IDs to page through the newest messages first.

Twitter faced a related problem in 2010. As it moved from MySQL toward Cassandra, it needed a way to issue tweet IDs that fit in 64 bits, sorted roughly by creation time, and could be generated without coordinating workers on each ID. Snowflake combined a timestamp, worker number, and sequence. In this chat design, the same scheme runs inside each app server. [Twitter Engineering’s Snowflake announcement](https://blog.x.com/en/engineering/announcing-snowflake) · [Archived 2010 Snowflake project](https://github.com/twitter-archive/snowflake/tree/snowflake-2010)

## Requirements

### Functional requirements

- Assign every new message an ID before inserting it on its conversation's shard.
- Keep each message ID unique across app servers, shards, and data centers.
- Load each conversation in descending ID order and use the oldest ID on the page as the cursor for older messages.

### Non-functional requirements

| Requirement | Target or behavior |
| --- | --- |
| ID size | **64 bits** with the top bit set to zero for signed storage |
| Peak load | **30,000 IDs/s** on the busiest app server |
| Fleet capacity | **3,000 app servers** to plan for |
| Generation latency | **Zero network calls per ID**. The message insert still goes to its shard. |
| Ordering | Timestamp-first order with millisecond resolution. Clock skew and same-millisecond ties can differ from actual send order. |
| Clock tolerance | NTP can move the clock forward or back by a few milliseconds. Gate generation when a backward step would reuse time. |

## Back of the envelope

**Given:**

- Busiest server at peak: **30,000 IDs/s**. Q3 spreads them evenly over the second.
- Planned fleet: **3,000 servers**.
- ID width: **64 bits**. Q4 fixes one zero bit and 12 sequence bits.
- Timestamp unit: **milliseconds since a common custom epoch**.

| Quantity | Calculation | Result |
| --- | --- | --- |
| IDs per millisecond under even load | 30,000 ÷ 1,000 | **30 IDs/ms** |
| Minimum sequence width | 2⁴ = 16 < 30 ≤ 32 = 2⁵ | **5 bits** |
| Chosen sequence capacity | 2¹² | **4,096 IDs/ms per worker** |
| Worker width | 2¹¹ = 2,048 < 3,000 ≤ 4,096 = 2¹² | **12 bits** |
| Timestamp width | 64 − 1 − 12 − 12 | **39 bits** |
| Lifetime from epoch | 2³⁹ ms ÷ 31,557,600,000 ms/year | **≈17.4 years** |

The classic Snowflake layout uses **1 + 41 + 10 + 12** bits. Its 10 machine bits cover 1,024 slots, split into five data-center bits and five worker bits in the archived implementation. Its timestamp lasts about 69.7 years. The chat layout uses **1 + 39 + 12 + 12** bits. Moving two bits from time to worker ID quadruples worker capacity and quarters the lifetime. Use 365.25 days per year for both estimates. Actual sub-millisecond bursts and fleet-wide throughput are unspecified. [Archived Twitter ID generator](https://github.com/twitter-archive/snowflake/blob/snowflake-2010/src/main/scala/com/twitter/service/snowflake/IdWorker.scala#L22-L32)

Bit 63 is the most significant bit. The worker and timestamp fields share the same upper budget in both layouts, while the sequence occupies bits 11–0 in either layout.

| Field | Classic Snowflake | Chat with 3,000 servers |
| --- | --- | --- |
| Fixed zero | 1 bit at 63 | 1 bit at 63 |
| Elapsed milliseconds | 41 bits at 62–22 | 39 bits at 62–24 |
| Worker ID | 10 bits at 21–12 | 12 bits at 23–12 |
| Sequence | 12 bits at 11–0 | 12 bits at 11–0 |

The classic layout shifts the timestamp left by 22 bits. The chat layout shifts it by 24 because it reserves two more worker bits. [Devmaxx’s guide to unique ID generation](https://www.devmaxx.dev/articles/unique-id-generation)

## High-level design

```mermaid
flowchart LR
    C["Senders"] -->|Send message| H
    subgraph A["App servers in multiple data centers"]
        H["Message handler"] -->|Local call| G["Snowflake generator"]
        G -->|64-bit ID| H
    end
    W["Worker ID allocation"] -.->|Provision once per worker| G
    H -->|Insert by conversation ID| S[("Message shards")]
    S -->|Commit result| H
```

- **App server.** Validate the message, call its in-process generator, then route the insert by `conversation_id`.
- **Generator.** Combine elapsed milliseconds, worker ID, and per-millisecond sequence. Protect timestamp and sequence together with a local lock or an equivalent atomic update. Separate worker IDs prevent collisions across servers.
- **Worker allocation.** Assign globally unique worker IDs during provisioning. Budget one slot per independent generator. Fence the old holder and recover its durable timestamp reservation before reusing a worker ID. If that state is unavailable, assign an unused slot or keep the worker out of service.
- **Shard.** Own the durable message and the conversation's descending-ID index. Use the conversation as the routing key so a page of history can stay on one shard.

### API and data model

```text
POST /conversations/{conversation_id}/messages
  { "client_message_id": "...", "body": "On my way" }
  → { "message_id": "16777388032" }

GET /conversations/{conversation_id}/messages?before=16777388032&limit=50
  → older messages in descending message_id order

Message
  message_id          BIGINT primary key
  conversation_id     shard key
  sender_id
  client_message_id
  body
  unique (conversation_id, sender_id, client_message_id)
  index  (conversation_id, message_id DESC)
```

Store the ID as a signed 64-bit integer and send it through JSON as a decimal string so JavaScript clients retain all bits. The idempotency constraint returns the original ID if the sender retries after a commit. The history query uses `message_id < before` within the conversation.

### ID generation

The zero bit keeps the packed value non-negative. For the chat layout, use the same custom epoch on every server.

```text
bits     63   62 … 24       23 … 12       11 … 0
field    0    elapsed_ms    worker_id     sequence
width    1    39            12            12

id = (elapsed_ms << 24) | (worker_id << 12) | sequence
```

At elapsed millisecond **1,000**, worker **42** issues `16777388032` with sequence 0 and `16777388033` with sequence 1. At a new millisecond the sequence starts at zero again. Check every field's bounds before packing, and plan an epoch or ID-format migration before the time field fills. Resetting the epoch under the existing ID namespace can repeat values.

![The 64-bit chat ID packs a zero bit, 1,000 milliseconds, worker 42 and sequence zero.](assets/snowflake-fields.jpg)

### Request paths and trade-offs

- **Successful send.** The server generates an ID in memory, sends the row to the shard, and acknowledges the sender after commit. Timestamp order is approximate across servers. Within one timestamp, worker bits break cross-server ties and the sequence orders IDs on one worker.
- **Sequence exhaustion.** After sequence 4,095, wait locally for a newer clock tick before issuing another ID. Wrapping the counter within that millisecond would repeat an ID. An evenly spread rate of 30 IDs/ms says little about a concentrated burst.
- **Backward clock step.** If the last issued millisecond was 1,000 and NTP moves the clock to 995, hold generation through 1,000. Resume at 1,001 or later and reset the sequence. The rollback gap is 5 ms. With integer milliseconds, the first strictly newer tick is 6 ms beyond 995. For a rollback beyond a configured wait limit, stop issuing IDs on that worker and alert. The prompt gives no threshold.
- **Restart and reassignment.** One implementation reserves a bounded interval of timestamps by persisting its upper bound before serving from it. Extend the reservation in advance, without per-ID persistence. On restart, wait past the previously reserved bound before reusing the same worker ID, or take an unused worker ID. This covers the crash between issuance and any later write to disk. Treat missing or stale reservation state as unsafe for reuse.
- **Write timeout.** Retrying the send with the same client message ID lets the shard return the committed row. The generator can leave gaps when an insert fails or loses an idempotency race.

### UUIDv4 and UUIDv7 in a B-tree

Both UUID formats occupy **16 bytes** in binary storage. UUIDv4 keys scatter inserts through the index. UUIDv7 starts with a **48-bit Unix-millisecond timestamp**, so recent inserts tend to touch the same few leaf pages, particularly when the database compares UUIDs in byte order. That improves locality once the full index no longer fits in memory. Inserts can still split pages and check uniqueness. Range-sharding on the ID can concentrate new writes on the newest range. [RFC 9562 §5.7 and §6.11](https://www.rfc-editor.org/rfc/rfc9562.html#section-5.7)

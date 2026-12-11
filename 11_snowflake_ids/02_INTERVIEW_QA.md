# Day 11 · Snowflake ID interview questions

[Design notes](01_README.md) · [Worked answers](03_solution.md) · [Browser slides](slides/index.html)

1. **Why pack time, worker, and sequence together?**  
   Timestamp bits give approximate time order, worker bits give each generator its own namespace, and the sequence distinguishes IDs that share a worker and millisecond. Each server can generate an ID from local state once it has a worker ID.

2. **Walk through one message send.**  
   The app server validates the send and generates an ID locally. It routes the row by conversation ID and inserts it on the conversation's shard. It acknowledges after commit. A retry with the same client message ID returns the row already stored by the shard.

3. **How many sequence bits cover 30,000 IDs/s?**  
   Evenly spread over 1,000 milliseconds, the rate is 30 IDs/ms. Five bits provide 32 values. The 12-bit design provides 4,096 values per millisecond so it can absorb larger bursts. Measure burst size at millisecond granularity when sizing this field.

4. **What does supporting 3,000 workers cost?**  
   Twelve worker bits provide 4,096 slots. With one fixed bit and 12 sequence bits, 39 bits remain for elapsed milliseconds. That lasts about 17.4 years from the chosen epoch, one-quarter of the lifetime of a 41-bit timestamp.

5. **Can you recover exact send order by sorting IDs?**  
   Sorting compares encoded milliseconds first. Two workers can have skewed clocks, and the worker ID breaks ties at the same encoded time. If strict order inside a conversation is a product requirement, assign a separate conversation sequence at the shard or another serialization point.

6. **What happens at sequence 4,095?**  
   The generator has issued all 4,096 sequence values for that timestamp. It waits for a strictly newer timestamp and starts again at sequence 0. Bound local queueing so a stalled clock cannot silently hold requests indefinitely.

7. **What happens if the clock moves from 1,000 to 995?**  
   Gate issuance until the clock exceeds the last-issued timestamp. At 1,001 or later, start with sequence 0. Stop issuance and alert if the gap exceeds the operating limit.

8. **Is keeping the last timestamp in RAM enough after a restart?**  
   RAM is enough during one process lifetime. Before issuing IDs, durably reserve a bounded timestamp interval for that worker. After a restart, resume beyond its persisted upper bound or take an unused worker ID. When reassigning a used ID, fence the previous owner and recover the reservation before enabling the replacement.

9. **Why does UUIDv7 help an index that outgrew memory?**  
   The timestamp prefix groups new keys into a narrow range of the B-tree, so a small set of leaf pages stays hot. UUIDv4 scatters recent inserts across the keyspace. Both UUID types use 128 bits, so the benefit comes from page locality. [RFC 9562 §6.11](https://www.rfc-editor.org/rfc/rfc9562.html#section-6.11)

10. **How would you shard and paginate messages?**  
    Route by conversation ID and use an index on `(conversation_id, message_id DESC)`. Send the oldest ID in one page as the exclusive cursor for the next. Range-sharding on an increasing message ID can focus new writes on one shard.

11. **What happens when the timestamp field fills?**  
    Reject out-of-range generation and migrate beforehand to a new layout or namespace with an explicit compatibility plan. Truncating the timestamp or resetting the epoch under existing worker IDs can repeat stored values.

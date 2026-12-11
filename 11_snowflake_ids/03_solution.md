# Day 11 · Worked answers

[Design notes](01_README.md) · [Interview questions](02_INTERVIEW_QA.md) · [Browser slides](slides/index.html)

## Q1. Which ID generation scheme meets the constraints?

**B. Pack a timestamp, a machine ID, and a sequence into 64 bits.** A server reads its clock and increments a local counter. Provisioned machine IDs distinguish servers, and the timestamp in the most significant bits gives approximate time order.

| Choice | What it provides | Limitation |
| --- | --- | --- |
| A. Central auto-increment | One increasing sequence | Every ID depends on a database round trip and that database's availability. |
| B. Snowflake | Local generation in 64 bits and timestamp-first sort order | Worker identity and clock rollback need explicit handling. |
| C. UUIDv4 | Local random generation | The values are 128 bits and have no time prefix. |
| D. Ranges from a central counter | Local generation while a block has unused IDs | A server using an old block can assign smaller IDs to newer messages. |

## Q2. What does each part of a classic Snowflake ID do?

| Part | Width | Job |
| --- | ---: | --- |
| P1. Fixed zero bit | 1 bit | Keeps the packed signed integer non-negative. |
| P2. Elapsed timestamp | 41 bits | Places earlier encoded milliseconds before later ones. |
| P3. Machine ID | 10 bits | Gives each worker a distinct portion of the ID space. |
| P4. Sequence | 12 bits | Distinguishes IDs one worker issues within a millisecond. |

This is the classic layout. Q4 adjusts the timestamp and machine fields for the chat fleet.

## Q3. How many sequence bits cover 30,000 IDs/s?

**5 bits.** At the stated even rate, `30,000 IDs/s ÷ 1,000 ms/s = 30 IDs/ms`. Four bits yield 16 patterns and five bits yield 32. A 12-bit sequence yields 4,096 values, from 0 to 4,095. If a worker uses all of them in one millisecond, it waits for a newer tick.

## Q4. How long does the timestamp last with 3,000 workers?

**About 17.4 years from the custom epoch.**

1. `2¹¹ = 2,048` is too few. `2¹² = 4,096` covers 3,000 workers.
2. `64 − 1 − 12 − 12 = 39` timestamp bits.
3. `2³⁹ = 549,755,813,888` milliseconds of capacity.
4. `549,755,813,888 ÷ (1,000 × 60 × 60 × 24 × 365.25) ≈ 17.4 years`.

The classic 41-bit timestamp has four times that capacity, or about 69.7 years. Each additional worker bit halves the time span with sequence width held fixed.

## Q5. Why can switching from UUIDv4 to UUIDv7 speed up inserts?

**B. New entries tend to land on the newest pages of the B-tree, which can stay hot in memory.** UUIDv7's millisecond prefix puts recent keys near each other. UUIDv4 spreads inserts through the index, including pages that may be cold once the index exceeds memory. [RFC 9562 §6.11](https://www.rfc-editor.org/rfc/rfc9562.html#section-6.11)

- **A.** Index ordering alone says little about shard distribution. Range sharding by ID can concentrate recent writes.
- **C.** Both versions occupy 16 bytes in binary form.
- **D.** A primary key still requires a uniqueness check.

The “last page” in choice B is shorthand for the small set of pages at the recent end of the index. Same-millisecond ties and concurrent inserts can touch multiple pages.

## Q6. What should the generator do when NTP moves the clock backward?

**A. Wait until the clock passes 1,000, and alert if the gap is large.** Pause the local generator at 995 and resume at 1,001 or later with a fresh sequence. A rollback of 5 ms takes about 5 ms to reach 1,000. The next integer tick is the first safe one under the stated policy.

- **B.** Restarting can discard the last issued millisecond and sequence, so reuse of the worker ID needs a restart-safe timestamp reservation.
- **C.** Issuing at an earlier timestamp with the same worker and sequence can repeat an ID.
- **D.** Picking a random sequence only changes the chance of hitting a previously issued triple.

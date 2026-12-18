# Day 18 · Collaborative docs worked answers

[Series index](../README.md) · [Design notes](01_README.md) · [Interview Q&A](02_INTERVIEW_QA.md)

[Q1 · Offset](#q1--where-does-bob-apply-alices-insert) · [Q2 · Order](#q2--how-does-the-server-handle-two-edits-based-on-v41) · [Q3 · Offline](#q3--how-do-the-laptops-merge-directly) · [Q4 · Presence](#q4--how-should-cursors-travel) · [Q5 · Storage](#q5--how-many-gb-per-day) · [Q6 · Lifecycle](#q6--what-happens-after-a-keystroke)

## Q1 · Where does Bob apply Alice's insert?

**Position 11.** Bob deletes the four characters in `[5, 9)`. All four are before Alice's original insertion boundary, so the boundary moves from 15 to **15 − 4 = 11**. Bob applies `insert(11, "!")` to his already-edited copy. This adjustment is an operational transformation. [Devmaxx · Operational transforms and CRDTs](https://www.devmaxx.dev/articles/crdts-and-operational-transforms)

## Q2 · How does the server handle two edits based on v41?

**C. Give them versions 42 and 43, transform the second against the first, and distribute both committed edits.**

Suppose Bob reaches the sequencer first. It appends his delete as v42. Alice's insert was based on v41, so the server transforms it to position 11 against v42, appends that canonical insert as v43, and publishes it. The version identifies the operation in committed history. The transform precedes its durable append.

| Choice | Result |
| --- | --- |
| A · Lock the document | Restores the single-editor wait the new design is meant to remove. |
| B · Keep the later timestamp | Discards one user's work. Clock skew can also change the winner. |
| C · Sequence and transform | Preserves both changes in an authoritative, replayable history. |
| D · Apply raw edits in arrival order | After Bob's delete, raw offset 15 points four characters past Alice's intended boundary. |

[Google Drive Blog · Making collaboration fast](https://drive.googleblog.com/2010/09/whats-different-about-new-google-docs.html?m=0)

## Q3 · How do the laptops merge directly?

**A. Use a sequence CRDT.** It uses stable identities and relative placement, so an edit can refer to the same element even if another laptop has shifted its numerical offset. The laptops exchange missing changes and converge when both have received the same changes and their dependencies. Last-writer-wins can discard a laptop's entire contribution. Locking prevents concurrent work. The centralized OT protocol in Q2 requires a sequencer, which this scenario lacks. [Yjs document updates](https://docs.yjs.dev/api/document-updates) · [Automerge](https://automerge.org/docs/hello/)

## Q4 · How should cursors travel?

**D. Send throttled cursor updates over the live socket and keep only the latest state in memory.** Supersede old updates, prioritize edit traffic, and expire presence when a client leaves or stops sending heartbeats. Logging or writing every cursor move creates durable work for transient state. Polling every five seconds makes cursor motion visibly stale. [Figma multiplayer](https://www.figma.com/blog/how-figmas-multiplayer-technology-works/) · [Yjs awareness and presence](https://docs.yjs.dev/getting-started/adding-awareness)

## Q5 · How many GB per day?

**About 400 GB/day**, using decimal units.

| Step | Calculation | Result |
| --- | --- | --- |
| Count operations | 4,000,000 docs/day × 1,000 edits/doc | 4,000,000,000 edits/day |
| Write the log | 4,000,000,000 × 50 B | 200 GB/day |
| Count snapshots | 4,000,000,000 ÷ 1,000 | 4,000,000 snapshots/day |
| Write snapshots | 4,000,000 × 50,000 B | 200 GB/day |
| **Total** | **200 GB + 200 GB** | **400 GB/day** |

A snapshot adds 50 bytes per edit on average and caps routine replay at roughly one 1,000-edit interval when the snapshot worker keeps pace. This calculation covers logical writes before replication and storage overhead.

## Q6 · What happens after a keystroke?

**Correct order for the displayed items is 1 → 2 → 4 → 3 → 5.**

1. Show the letter immediately in the local editor.
2. Send the edit and its base version.
3. Transform it against edits the server committed after that base version.
4. Append the transformed edit as the next committed version.
5. Broadcast the new version to collaborators and acknowledge the author.

The submitted order swapped the append and transform. The durable log must contain the operation in the coordinates of the preceding committed version, so replay and live delivery produce the same result.

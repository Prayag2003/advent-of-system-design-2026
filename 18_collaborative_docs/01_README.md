# Day 18 · Collaborative docs

[Series index](../README.md) · [Interview Q&A](02_INTERVIEW_QA.md) · [Worked answers](03_solution.md) · [Open the slides](dist/collaborative-docs/index.html) · [Editable slide project](video-projects/collaborative-docs/README.md)

[Recording script](video-projects/day-18-edit/recording-script.md) · [YouTube video](media/Day18-Collaborative-Docs-YouTube.mp4) · [Instagram video](media/Day18-Collaborative-Docs-Instagram.mp4) · [Editable video project](video-projects/day-18-edit/README.md)

## Contents

1. [Problem](#1-problem)
2. [Requirements](#2-requirements)
3. [Back of the envelope](#3-back-of-the-envelope)
4. [High-level design](#4-high-level-design)
5. [API and data model](#5-api-and-data-model)
6. [Follow one concurrent edit](#6-follow-one-concurrent-edit)
7. [Open, reconnect, and recover](#7-open-reconnect-and-recover)
8. [Direct offline sync with a CRDT](#8-direct-offline-sync-with-a-crdt)
9. [Live cursors and presence](#9-live-cursors-and-presence)
10. [Scaling and trade-offs](#10-scaling-and-trade-offs)
11. [References](#11-references)

## 1. Problem

Replace single-editor locking with a shared editor. Alice and Bob open the same trip notes at version **41**, each on their own device. Alice inserts `!` at position **15** while Bob deletes four characters starting at **5**. Both see their own changes immediately. Once they receive and integrate both edits, their text must match.

An edit is a small operation such as `insert(15, "!")` or `delete(5, 4)`. Positions start at zero. An insert goes *before* the character at that position, and the document length is a valid append position. A delete covers a half-open range, so Bob removes characters at offsets 5 through 8.

## 2. Requirements

| Functional | Non-functional |
| --- | --- |
| Open the same document on multiple clients and edit it concurrently. | Show local keystrokes immediately, even while the network is slow. |
| Send small insert and delete operations carrying the document version they refer to. | Converge on the same text once clients integrate the same committed edits and their pending work settles. |
| Persist accepted edits and load a document from a snapshot plus newer edits. | Plan for 4 million edited documents and 4 billion edits per day. |
| Show live collaborator cursors and viewer presence. | Make acknowledged edits durable. Keep cursor traffic lightweight and disposable. |

**Scope and assumptions.** The main design covers plain-text editing through a central sync service. Direct laptop-to-laptop sync is a separate design case in the prompt. The exercise uses character offsets and ASCII examples. An implementation must specify one interoperable wire unit, such as Unicode scalar values, and map UI selections and grapheme deletion into that unit consistently. Rich text, peak demand, and numeric latency targets are open.

## 3. Back of the envelope

**Given:**

- 4,000,000 edited documents per day.
- 1,000 edits per edited document per day.
- 50 bytes per stored edit.
- A 50 KB snapshot every 1,000 edits. Use decimal KB and GB.

| Quantity | Calculation | Result |
| --- | --- | --- |
| Edit volume | 4,000,000 × 1,000 | 4 billion edits/day |
| Average ingress | 4,000,000,000 ÷ 86,400 seconds | ≈46,300 edits/s |
| Operation log | 4 billion × 50 B | 200 GB/day |
| Snapshots | 4 billion ÷ 1,000 × 50,000 B | 200 GB/day |
| **Total logical data written** | **200 + 200 GB** | **400 GB/day** |

This is raw daily write volume at the stated cadence. Indexes, protocol overhead, replication, compression, and retention affect infrastructure and storage bills. Delivery volume depends on room size, and the daily mean cannot tell us peak throughput. Keeping only the latest snapshot changes retained storage, while the same production cadence still writes about 200 GB of snapshots per day.

## 4. High-level design

```mermaid
flowchart LR
    A["Alice · local text + pending edits"]
    B["Bob · local text + pending edits"]
    S["Sync server · one sequencer per document"]
    L[("Durable operation log + versioned snapshots")]
    P["Room presence · latest state in memory"]
    A <-->|"WebSocket · edit stream + presence"| S
    B <-->|"WebSocket · edit stream + presence"| S
    S <-->|"Append edits · load snapshots and replay"| L
    S <-->|"Replace cursor state · expire sessions"| P
```

- **Clients** render edits optimistically, keep a confirmed version and a pending queue, and integrate incoming commits in version order.
- **Sync server** authorizes users, routes each document to its sequencer, transforms stale operations, and broadcasts durable commits. All clients of a document share one authoritative history.
- **Operation log and snapshots** provide recoverable text. The log contains operations in canonical coordinates. A snapshot describes the document at an exact committed version.
- **Presence** carries the latest cursor, selection, and session state. It is reconstructed from connected clients after a restart.

**Operational transformation (OT)** rewrites an operation so it refers to the intended location after another operation changes the document. A sequence number tells the server *which edits came first*. OT tells it *where the later edit now belongs*.

## 5. API and data model

The fields below are illustrative. Send one edit at a time per client per document while queuing later keystrokes locally. This keeps each submitted edit expressible against a known confirmed server version.

| Message | Example fields | Purpose |
| --- | --- | --- |
| `join` | `docId, lastConfirmedVersion?` | Authorize access, bootstrap text or resume, and subscribe to newer commits. |
| `edit` | `docId, editId, baseVersion, op` | Submit a stable logical edit ID and a position-based operation. |
| `commit` | `docId, version, editId, canonicalOp` | Deliver one accepted operation to the room. For the author, this also acknowledges the edit ID. |
| `presence` | `docId, seq, version, anchor, head` | Replace the room's latest cursor or selection for this connection. |

```json
{
  "type": "edit",
  "docId": "trip-notes",
  "editId": "alice-17",
  "baseVersion": 41,
  "op": { "type": "insert", "position": 15, "text": "!" }
}
```

In the slides, Alice’s `(version, character)` pair is `(41, "!")`. The insert also carries position `15` in that base version. After Bob’s delete commits at v42, the transformed insert has position `11` and commits at version `43`.

| State | Key | Values and constraints |
| --- | --- | --- |
| Document head | `docId` | Latest committed `version` and snapshot pointer. |
| Operation log | `(docId, version)` | Canonical operation, edit ID, author, and original base version. Edits are uniquely identified within the document by their authenticated author and stable edit ID. |
| Snapshot | `(docId, version)` | Serialized text at that version. Publish a pointer only after the snapshot is durable. |
| Presence | `(docId, sessionId)` | Latest sequence, position, expiry, and display metadata. Keep one entry per live session. |

For each edit, verify write access, resolve duplicate IDs, validate the input against its base, and transform through the intervening commits in ascending order. Check the transformed result against the head. Atomically append the canonical operation and advance the head, then publish. Use a conditional head update or a fenced writer across failover so two servers cannot assign the same version.

## 6. Follow one concurrent edit

Use `Meet very early tomorrow` as the text at v41. Alice's cursor is after `early`. Bob removes `very`, leaving the surrounding spaces.

| View | Operation | Result |
| --- | --- | --- |
| Alice's local copy | `insert(15, "!")` | `Meet very early! tomorrow` |
| Bob's local copy | `delete(5, 4)` | `Meet  early tomorrow` |
| Bob's copy after Alice's edit | `insert(11, "!")` | `Meet  early! tomorrow` |
| Alice's copy after Bob's edit | `delete(5, 4)` | `Meet  early! tomorrow` |

Bob deletes before the target, so Alice's insertion boundary shifts left by four. Bob's deleted range is before Alice's insertion, so it stays at 5 on Alice's optimistic copy. If Alice commits first, the canonical insert is at 15 and Bob's subsequent delete remains at 5. Either ordering gives the same result for these specific edits.

```mermaid
sequenceDiagram
    participant A as Alice
    participant B as Bob
    participant S as Sync server
    participant L as Durable op log
    B->>B: Apply delete(5, 4) locally
    A->>A: Apply insert(15, "!") locally
    B->>S: Delete based on v41
    A->>S: Insert based on v41
    S->>L: Append delete(5, 4) at v42
    L-->>S: Commit v42
    S-->>B: v42 acknowledges Bob's edit
    S-->>A: v42, rebase pending insert to 11
    S->>S: Transform Alice's insert through v42
    S->>L: Append insert(11, "!") at v43
    L-->>S: Commit v43
    S-->>A: v43 acknowledges Alice's edit
    S-->>B: v43, apply insert at 11
```

A client integrates ordered commits into its confirmed state and rebases pending edits so the visible text still includes those edits. When its own commit arrives, it removes the matching pending ID and incorporates the canonical operation once into the confirmed state. In the example, Alice already sees `!`, so v43 must never add a second one to her visible copy.

**Other conflicts.** Concurrent inserts at the same boundary need a deterministic ordering policy. Overlapping deletes must remove shared characters once. An insertion inside a concurrently deleted span needs an explicit policy for where inserted text survives or when it is removed. Use a tested OT implementation with a matching client protocol. The arithmetic here covers one disjoint insert/delete pair.

## 7. Open, reconnect, and recover

```mermaid
flowchart LR
    S["Load snapshot v1000"] --> R["Replay v1001 through v1042"]
    R --> D["Document at v1042"]
    D --> T["Subscribe from v1043"]
```

- **Open.** Capture a bootstrap head and establish a replayable handoff to the live stream. Apply the latest durable snapshot and all subsequent operations up to that head, then process buffered newer commits in order. The example replays 42 operations. At the stated snapshot cadence, plan for a suffix of at most about 1,000 edits when snapshots keep up. Lag can extend it.
- **Lost acknowledgement.** Resend the same logical edit ID. If it committed, the server returns the existing result. Persist the deduplication mapping alongside accepted writes for the retry window and consult it before checking whether the old base has expired.
- **Gap or restart.** Resume after the last confirmed version. A gap in published notifications is repaired from durable history. A new sequencer reconstructs from the snapshot and log and resumes at the next version. An append that won the commit but missed the broadcast remains replayable.
- **Base version too old.** Transforming pending positional edits needs intervening history. If it has expired, preserve the local work and fetch a fresh snapshot for explicit reconciliation or recovery. Applying stale offsets directly can edit the wrong text.
- **Compaction.** Publish a verified snapshot first. Trim old operations only after accounting for reconnect, deduplication, and product history retention. A snapshot bounds reconstruction work without requiring deletion of the log.

## 8. Direct offline sync with a CRDT

A **conflict-free replicated data type (CRDT)** defines how independently edited copies merge. A sequence CRDT can identify inserted characters using a pair such as `(replica, counter)`. The counter is local to that replica. An insertion names a stable anchor, and a deletion names the element it removes. A character keeps its ID when another edit changes its visible offset.

```mermaid
flowchart LR
    A["Alice's laptop · local edit A"] <-->|"Exchange missing changes"| B["Bob's laptop · local edit B"]
    A --> M["Both render the same merged sequence"]
    B --> M
```

**Insert and delete while offline.** Start with `Meet`, whose shared characters have IDs `S:1` through `S:4`. Alice inserts `!` with ID `A:1` after `S:4`. Bob’s delete `B:1` targets `S:2`, the first `e`. Bob’s `t` slides left but stays `S:4`. Once both laptops integrate the missing edit, both render `Met!` using visible IDs `S:1, S:3, S:4, A:1`. [Animated ID walkthrough](dist/collaborative-docs/index.html#offline)

**Two inserts at the same anchor.** Start again from `Meet`. Alice inserts `!` as `A:1` and Bob inserts `?` as `B:1`, both after `S:4`. Each laptop sees its own edit first. Under the example rule `A:1` before `B:1`, both display `Meet!?` after merging. Actual libraries define their own deterministic ordering rules. [Automerge conflicts](https://automerge.org/docs/reference/documents/conflicts/) · [Animated convergence walkthrough](dist/collaborative-docs/index.html#crdt-convergence)

**Dependencies and retries.** An insertion needs its anchor before it can be placed in the sequence. Yjs uses state vectors to summarize the updates a replica has and let peers send the missing changes. Yjs binary updates can arrive out of order or be applied multiple times. After all required updates arrive, the copies agree. IDs and causal metadata have a storage cost even when the visible text is small. [Yjs document updates](https://docs.yjs.dev/api/document-updates)

| Choice | Good fit | Main cost |
| --- | --- | --- |
| Centralized OT | Online docs with one authoritative order and a versioned operation log. | Client reconciliation, transform correctness, and access to intervening history. |
| Sequence CRDT | Long offline edits and direct peer synchronization. | Identity and causal metadata, dependency exchange, and safe history compaction. |

## 9. Live cursors and presence

Use a separate message type on the same live socket. Coalesce frequent pointer movement into the latest update and give durable edits priority. Keep the latest state per session in memory, expire it after missed heartbeats, and remove it promptly on a clean disconnect. A newer cursor message makes a missed older one irrelevant.

A cursor also needs a coordinate system. Send a position relative to a known version and map it through document edits before drawing it, or use a stable relative anchor if the editor supports one. For positional presence, send coordinates mapped into the declared version. Delay or omit a cursor whose referenced version is unavailable. See [Yjs awareness and presence](https://docs.yjs.dev/getting-started/adding-awareness) and [Figma's multiplayer architecture](https://www.figma.com/blog/how-figmas-multiplayer-technology-works/).

## 10. Scaling and trade-offs

| Situation | Design response |
| --- | --- |
| Many documents active | Partition by `docId`. Different documents commit independently. Keep sockets in gateways and forward each edit to its document's sequencer. |
| One very popular document | Keep one commit order and distribute broadcast work across gateways. Use bounded queues, skip superseded presence messages, and recover committed edits by version when a connection falls behind. |
| Snapshot worker falls behind | Track the age and version lag of the latest snapshot. Keep the necessary log suffix while the worker catches up. |
| Large bursts or old submissions | Track pending age, transform backlog, commit latency, and fan-out lag. Cap accepted batch sizes and define how far back online clients can rebase. |

**Interview summary.** Apply locally, submit with a base version, transform through accepted edits, append the canonical edit, then broadcast it. Snapshots shorten replay. Use memory for presence and a sequence CRDT when peers must merge independently.

## 11. References

- [Devmaxx · Collaborative editing with operational transforms and CRDTs](https://www.devmaxx.dev/articles/crdts-and-operational-transforms)
- [Google Drive Blog · Making collaboration fast](https://drive.googleblog.com/2010/09/whats-different-about-new-google-docs.html?m=0)
- [ProseMirror · Collaborative editing and rebasing](https://prosemirror.net/docs/guide/#collab)
- [Yjs · Document updates](https://docs.yjs.dev/api/document-updates) and [Awareness and presence](https://docs.yjs.dev/getting-started/adding-awareness)
- [Automerge · Documentation](https://automerge.org/docs/hello/)
- [Figma · How Figma's multiplayer technology works](https://www.figma.com/blog/how-figmas-multiplayer-technology-works/)

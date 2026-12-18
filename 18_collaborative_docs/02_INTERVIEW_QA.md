# Day 18 · Collaborative docs interview Q&A

[Series index](../README.md) · [Design notes](01_README.md) · [Worked answers](03_solution.md)

[Editing and convergence](#editing-and-convergence) · [Durability and recovery](#durability-and-recovery) · [Presence, offline sync, and scale](#presence-offline-sync-and-scale)

## Editing and convergence

### 1. How do you make editing feel instant and still converge?

Apply edits immediately to the visible local document and queue them for the server. Maintain a confirmed state and unacknowledged local edits. Integrate committed operations in version order and rebase the pending queue across those operations. After everyone integrates the same committed history and their pending work settles, the visible text matches.

### 2. Alice inserts at 15 as Bob deletes four characters at 5. What does each client apply?

Bob receives Alice's insertion at **11**, because four characters before its target disappeared. Alice can apply Bob's deletion at **5**, because her exclamation mark was inserted after the entire deleted range. From `Meet very early tomorrow`, they both reach `Meet  early! tomorrow`.

### 3. Why does a server sequence number alone fail?

A sequence number tells the client when to apply an operation. An offset still describes the document at the operation's base version. If the head has advanced, transform the offset and range through intervening commits before recording the next operation.

### 4. How do same-position inserts and overlapping deletes work?

Define a consistent tie-break for inserts at the same boundary. For two partially overlapping deletes, the second operation removes only the originally selected characters that survive the first. Cover these cases alongside insert-inside-delete and boundary behavior in the same transform rules on client and server.

### 5. Why can Alice see a duplicate character if the client mishandles its own commit?

Alice applied the character optimistically. On acknowledgement the client integrates the canonical change into the confirmed state and removes the matching pending edit by ID. Applying the canonical insert directly to the already optimistic view would display it twice. A commit that arrives out of order must wait for the missing versions.

## Durability and recovery

### 6. What happens if the server crashes just after committing an edit?

The append and head advance are durable together. A replacement sequencer restores the head and starts with the next version. Clients catch up from the log. A retry carrying the same authenticated edit ID returns the original committed entry even if the original acknowledgement vanished.

### 7. What stops an open document from missing edits during bootstrap?

Capture a consistent bootstrap head and provide replay starting at the following version. For example, load snapshot v1000, replay through v1042, then consume v1043 onward in order. Have the stream buffer concurrent commits or recover them by version from the log.

### 8. Can the log be discarded when a snapshot is complete?

A snapshot makes earlier operations unnecessary for rebuilding that version of the text. Reconnecting OT clients, idempotent retries, and product history can still need older records. Apply their retention rules before trimming, and provide explicit recovery for clients older than the retained context.

### 9. How do you save a reconnecting client's work if its base version has expired?

Preserve its pending work, fetch the current document, and give the client a reconciliation path using its saved base and local text where available. Old numeric positions may refer to different characters. If autonomous offline merging is a core product requirement, a CRDT may be a better fit.

## Presence, offline sync, and scale

### 10. Where do cursors live, and how do they stay attached to the right text?

Use a throttled, latest-only presence message on the live socket. Hold per-session state in memory, expire stale sessions, and map versioned cursor coordinates through edits or use relative anchors. Preserve capacity for durable edit traffic when a viewer falls behind.

### 11. Why is a sequence CRDT suitable for direct laptop sync?

Stable identities and a deterministic merge rule let each laptop edit independently and later integrate the other's changes. Both copies converge after exchanging all required updates. The trade-off is metadata and dependency management, especially for long offline periods and deleted anchors. [Yjs document updates](https://docs.yjs.dev/api/document-updates)

### 12. How do you arrive at 400 GB/day, and which number drives capacity planning?

Four billion edits at 50 bytes produce 200 GB of logical log writes. Four million snapshots at 50 KB produce another 200 GB. The mean ingress is about 46,300 edits/s. Size live delivery separately using peak edit rates and the distribution of room sizes, and size physical storage using retention and replication.

### 13. How does the system handle a document with thousands of viewers?

Route commits for the document through one sequencer. Distribute delivery across socket gateways, reduce presence traffic, and let lagging consumers recover by version from the durable log. Fan-out scales across gateways while commit order stays consistent.

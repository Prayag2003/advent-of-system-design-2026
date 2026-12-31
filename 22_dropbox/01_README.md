# Day 22 · Dropbox-style file sync

[Slides](dist/file-sync/index.html) · [Interview questions](02_INTERVIEW_QA.md) · [Core answers](03_solution.md) · [Editable slide project](video-projects/sync/README.md)

## 1. Problem

Your phone already has a copy of `film.mp4`. You edit the 400 MB video on your laptop, and you want the updated video to show up on your phone. Sending the entire video again would waste time and bandwidth.

Split the video into pieces called **chunks**. In this example, the edit changes two of the 100 chunks. The laptop uploads those two pieces. The phone downloads just 8 MB, reuses the 98 pieces it already has, and puts them back in order. The ordered list is called a **manifest**. If both devices edited the video independently while offline, sync should keep both edits.

## 2. Requirements

### Functional

- Sync uploads, edits, renames, and deletions across laptop, phone, and web.
- Store files from small notes to multi-GB videos. Transfer only missing chunks when content can be reused.
- Queue local edits while offline, resume interrupted transfers, and reconcile when devices reconnect.
- Preserve diverging edits as recoverable versions or visible conflict copies.

### Non-functional

- Show committed changes to connected devices within seconds. Time to download the file depends on its size and connection speed.
- Confirm a version only when its manifest and every referenced chunk are durable.
- Verify chunk integrity on upload and download. Authorize each file and chunk operation within its sync namespace.
- Make retries safe when requests or responses are lost. Offline edits remain on the device until the service can accept them.

## 3. Back of the envelope

**Given:**

| Input | Value |
| --- | ---: |
| File size | 400 MB |
| Saves per day | 25 |
| Chunk size in this example | 4 MB |
| Changed chunks per save | 2 |

Use decimal units and assume the first copy is already synced, with no compression or retry overhead. At a fixed 4 MB chunk size, the example file has 100 chunks.

| Upload strategy | Calculation | Data per day |
| --- | --- | ---: |
| Whole-file upload | 400 MB × 25 | 10,000 MB |
| Changed chunks | 2 × 4 MB × 25 | 200 MB |
| Saved | 10,000 MB − 200 MB | **9,800 MB = 9.8 GB** |

Each save uploads 8 MB, a 98% reduction in file bytes in this example. Manifest traffic, churn inside compressed files, and retransmissions change the real total. Content-defined chunk sizes vary, so use the assumed 4 MB chunks for this estimate. [Sizing reference supplied with the prompt](https://www.devmaxx.dev/articles/file-sync-and-chunking)

## 4. High-level design

```mermaid
flowchart LR
    L["Laptop · local index and pending edits"] -->|compare and commit| S[Sync API]
    P["Phone and web · local cache"] -->|read changes and manifests| S
    S -->|transaction| M[("Metadata DB · files, versions, change log")]
    S -->|verify and register chunks| B[("Blob store · immutable chunks")]
    L -. authorized upload .-> B
    B -. authorized download .-> P
    M -->|committed change| N[Notification service]
    N -->|new changes available| P
```

| Part | Responsibility |
| --- | --- |
| Local index | Tracks file IDs, last applied version, cached chunk hashes, the change cursor, and pending local edits. |
| Sync API | Authenticates transfers, checks chunk availability, issues scoped transfer URLs, and validates version commits. |
| Metadata DB | Owns names, parent folders, version heads, manifests, tombstones, and a durable change log. |
| Blob store | Stores verified immutable chunks. A version can reuse chunks from earlier versions. |
| Notification service | Tells clients to check the change feed. Devices recover missed notifications using their cursor. |

The API is the control path. Large bytes can go directly between clients and the blob store using authorized URLs. The baseline publishes a version after its chunks are durable. Dropbox describes a streaming enhancement that overlaps uploading with downstream fetching. A client can prefetch bytes while keeping the visible version tied to the committed manifest. [Dropbox Engineering on streaming sync](https://dropbox.tech/infrastructure/streaming-file-synchronization)

## 5. API and data model

| Operation | Contract |
| --- | --- |
| `POST /uploads` | Supply the namespace, file ID, base version, and proposed manifest. Return an upload ID and missing chunk URLs after authorization. |
| `GET /uploads/{id}` | Return durable, verified chunks and the work still needed. Reissue expired URLs while the session is valid. |
| `POST /files/{id}/commit` | Supply the upload ID, base version, manifest, and mutation ID. Return the saved outcome on retry. |
| `GET /changes?after=cursor` | Return ordered changes and the next cursor for the authorized namespace. |
| `GET /versions/{id}` | Return the ordered manifest and scoped download URLs for an authorized version. |

```text
File(namespace_id, file_id, parent_id, name, head_version, deleted)
Version(version_id, file_id, base_version, ordered_chunks)
Chunk(namespace_id, sha256, byte_length, object_key, verified)
Upload(upload_id, base_version, expiry, pinned_chunks)
Change(namespace_id, seq, file_id, version_id, event_type)
Mutation(namespace_id, mutation_id, outcome)
```

In a transaction, validate the upload’s verified chunk references, compare the file head with the base version, add the immutable version, and record the change and mutation outcome. Use an indexed uniqueness constraint on names within a parent, according to the product’s case rules. Keep stable file IDs across renames. Pin chunks during active uploads and protect chunks referenced by retained versions from garbage collection.

## 6. Follow the edit

### Chunking and deduplication

Suppose a tiny file contains `ABCDEFGHIJKL`, and you insert `X` at the start.

| How the file is split | Pieces in file order | Pieces reused |
| --- | --- | --- |
| Before the edit | `ABC`, `DEF`, `GHI`, `JKL` | |
| After the edit, cut every 3 bytes | `XAB`, `CDE`, `FGH`, `IJK`, `L` | 0 |
| After the edit, cut where bytes match | `XABC`, `DEF`, `GHI`, `JKL` | 3 |

The last row shows the case where the cut rule matches after `C`, `F`, and `I`. The three matching chunks keep their IDs, so the client only uploads `XABC` if the server already has the original file.

![Inserting X shifts all fixed boundaries. Content-defined chunking reuses DEF, GHI and JKL.](assets/chunk-boundaries.jpg)

Fixed-size boundaries are simple and suit in-place changes. Inserting bytes near the beginning changes the offsets of the remaining content. A rolling fingerprint over a sliding window lets **content-defined chunking** cut where the bytes meet a boundary rule. After the window passes the insertion, later boundaries can line up with the original content. Use minimum and maximum chunk sizes and a consistent chunker version across devices. [Restic on content-defined chunking](https://restic.readthedocs.io/en/latest/100_references.html)

The rolling fingerprint chooses boundaries. A standard SHA-256 digest identifies each finished chunk, and the server recomputes it on upload before registering the chunk. The manifest keeps hashes in file order and can reference a chunk more than once. Scope the missing-chunk lookup to an authorized deduplication namespace. Account-wide or shared-folder deduplication can reuse bytes within that namespace. The installer question illustrates the storage ideal across 1,000 users, while this design keeps deduplication within permission boundaries.

### Save and resume

1. The laptop snapshots its local edit of `film.mp4`, chunks it, and computes a proposed manifest based on `v7`.
2. It asks which chunks are missing. Chunks 18 and 19 changed, so it uploads those 8 MB. If the connection drops after chunk 18 is verified, the session reports only chunk 19 as missing on reconnect.
3. The sync API verifies durable chunk references, then commits `v8` and a change record in one metadata transaction. A lost commit response is recovered by retrying the same mutation ID.
4. The notifier advertises that a change is available. The phone reads changes after its cursor, fetches the manifest, and downloads the two missing chunks. It verifies the bytes, assembles the file in a temporary path, and installs it atomically. It advances its applied cursor once the update or pending work is durably tracked.

Each chunk is a separately retryable object. A transfer protocol with resumable parts can reduce the retry unit further when individual transfers are large. [Amazon S3 on retrying interrupted upload parts](https://docs.aws.amazon.com/AmazonS3/latest/userguide/mpuoverview.html)

### Preserve offline edits

The phone and laptop both edit `v7`. The laptop commits `v8` first. When the phone tries to commit with base `v7`, the server sees the mismatch and durably preserves the phone’s candidate as a conflict copy, such as `film (Phone conflict).mp4`. Return its identity to the phone and publish both changes through the feed. For suitable text formats a three-way merge can use the common base. For arbitrary binary files, keep both. If a delete races an offline edit, retain the edit as a separate recoverable copy and honor the tombstone on the original path.

![Both devices start from v7. The laptop saves v8 and the phone’s edit survives as a separate copy.](assets/conflict-copy.jpg)

On the receiving device, check that the local file has not changed again before installing a remote version. A missed push or expired cursor triggers a feed catch-up or fresh snapshot while preserving pending local edits. Use per-namespace sequencing to keep changes ordered and shard namespaces independently as the system grows.

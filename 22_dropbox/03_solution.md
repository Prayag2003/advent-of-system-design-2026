# Day 22 · Core answers

[Design notes](01_README.md) · [Interview questions](02_INTERVIEW_QA.md)

The supplied prompt contains five question bodies.

## Q1 · Choose boundaries that survive an insert

**D — Cut wherever a rolling hash of the bytes matches a pattern.** The boundaries are tied to nearby bytes. After the window passes the insertion, later chunks typically realign. The first chunk and potentially its neighbors change. Fixed 4 MB and 64 KB cuts both shift which bytes they contain. Whole-file compression still uploads a replacement file. [Restic’s content-defined chunking](https://restic.readthedocs.io/en/latest/100_references.html) · [Dropbox streaming sync reference](https://dropbox.tech/infrastructure/streaming-file-synchronization)

## Q2 · Reuse chunks of an identical installer

**C — Name chunks by a hash of their bytes and upload only missing hashes.** Identical bytes produce the same SHA-256 digest and can be reused within the deduplication scope. The ordered chunk list describes the file. File names, timestamps, sizes, and paths cannot establish byte equality. Compression can reduce each upload but does not combine identical copies. In the ideal global-dedup example, the first upload stores the bytes and later uploads reuse them. This design scopes the lookup to authorized namespaces.

## Q3 · Compute saved upload bytes

- Whole file per save = 400 MB × 25 = 10,000 MB/day.
- Changed chunks per save = 2 × 4 MB × 25 = 200 MB/day.
- Saved = 10,000 MB − 200 MB = **9,800 MB/day = 9.8 GB/day**.

The estimate assumes decimal units, an existing base version, and negligible metadata overhead. [Reference supplied with the prompt](https://www.devmaxx.dev/articles/file-sync-and-chunking)

## Q4 · Match each responsibility

| Part | Job |
| --- | --- |
| P1 · Blob store | Stores immutable chunks named by hash within their namespace. |
| P2 · Metadata database | Stores files, versions, and the ordered chunk list for each version. |
| P3 · Notification service | Tells other devices to check for folder changes. |
| P4 · Local device index | Tracks the last synced chunk hashes so the device can identify what changed. |

## Q5 · Order the laptop-to-phone flow

1. Cut the laptop file into chunks and hash them.
2. Ask the server which chunk hashes are missing.
3. Upload only the missing chunks.
4. Commit the new ordered manifest with its base version.
5. Notify the other devices of the committed change.
6. The phone fetches the chunks it lacks.

Commit follows durable chunk storage, so another device can fetch every chunk in the manifest. The base version detects a competing edit. The durable change feed lets a device recover if it misses the notification.

# Day 22 · Interview questions

[Design notes](01_README.md) · [Core answers](03_solution.md)

1. **Why do two hashes appear in a content-defined chunker?** The rolling fingerprint decides where to cut. A standard SHA-256 digest identifies and verifies the chunk after the cut. Minimum and maximum lengths bound the size of chunks.
2. **Why does inserting a sentence at the beginning change fixed-size chunks?** Offsets stay fixed while content shifts. A content-defined boundary can reappear at its original content once the rolling window passes the insertion.
3. **What does the laptop send for a typical save in the prompt?** Two 4 MB chunks and the ordered manifest. At 25 saves that is 200 MB of chunk data per day and 9.8 GB less than whole-file uploads, assuming decimal units.
4. **The phone loses its connection after uploading chunk 18. What does it retry?** It checks its upload session and resumes from the missing chunks. If chunk 18 was already verified and stored, it retries only chunk 19. A pending version stays invisible to other devices.
5. **The metadata commit succeeded but its response was lost. What happens?** Retry with the same mutation ID. The server returns the original committed version or conflict-copy outcome from the same transaction.
6. **The laptop and phone both edit `v7` offline. How do you preserve both edits?** Validate the supplied base version against the current head. Once the laptop commits `v8`, the stale phone commit preserves its candidate as a conflict copy. A supported text format may allow a three-way merge.
7. **An edit and a delete arrive from different devices. Which should win?** Keep a tombstone for the deleted path and save the competing edit as recoverable content. Stable file IDs also distinguish renames from a delete followed by creation.
8. **How does a client recover after it misses a notification?** It resumes from the last durably tracked change cursor. Notifications merely wake it. If the cursor aged out, reconcile a fresh snapshot with the local index and pending edits.
9. **Can the server skip a chunk upload across unrelated accounts?** A shared existence check can reveal whether another account already holds the bytes. Scope missing-chunk queries and transfer permissions to a deduplication namespace that the caller is allowed to use.
10. **How do you garbage-collect blobs without racing a commit?** Pin chunks for active upload sessions. Protect referenced chunks while versions are retained. Delete an unreferenced chunk only after checking the pin and reference state and applying a cleanup grace period.
11. **Can you make multi-GB files appear within seconds?** Announce the committed version quickly and fetch content on demand. Transfer time depends on bytes and bandwidth. When appropriate, prefetch chunks while preserving the rule that only committed versions become visible.

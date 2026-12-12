# Day 12 · Worked answers

[Design notes](01_README.md) · [Interview questions](02_INTERVIEW_QA.md)

## Q1. Why use short segments?

**D. The player can switch versions every few seconds, and CDNs can cache each piece.** The same time interval starts at an aligned decode point in each rendition, so the player can request the next interval at a different quality. CDN edges reuse each cacheable segment across viewers requesting the same rendition and interval. [HLS specification](https://www.rfc-editor.org/rfc/rfc8216.html)

- **A.** Typical HLS and DASH delivery is client-initiated HTTP fetching.
- **B.** More frequent independent starts can introduce keyframe overhead.
- **C.** Segmenting the file still lets a client fetch its pieces. DRM is a separate content-protection mechanism.

## Q2. How much data leaves the CDN during the premiere?

**900 TB in decimal units.**

1. 200,000 × 5 Mbps = 1,000,000 Mbps = 1 Tbps.
2. 2 hours = 7,200 seconds.
3. 1 Tbps × 7,200 s ÷ 8 = 900 TB, or 4.5 GB per viewer.

This is viewer-facing CDN traffic at the supplied average bitrate over the full two hours.

## Q3. How much storage does one year of uploads add?

**985.5 TB, about 986 TB.**

1. The five renditions together use 12 Mbps ÷ 8 = 1.5 MB/s.
2. 1.5 MB/s × 3,600 s = 5.4 GB per source hour across the entire ladder.
3. 500 hours/day × 5.4 GB/hour × 365 days = 985,500 GB = 985.5 TB.

The 12 Mbps already includes all five versions. Source-file retention and replication would add storage.

## Q4. What happens at 2 Mbps in the tunnel?

**D. The player detects the draining buffer and fetches subsequent segments at a lower bitrate.** A 4-second segment at 6 Mbps is 24 Mb, or 3 MB. At 2 Mbps it takes 12 seconds to download, draining about eight seconds of buffered playback per completed segment if playback continues throughout. The player chooses a rendition comfortably below measured throughput, such as the given 0.5 Mbps version. Its equivalent segment takes about one second under the same payload assumptions.

- **A.** The lower renditions already exist, and the player measures delivery at the client.
- **B.** Repeatedly waiting for 1080p segments drains the buffer and eventually stalls.
- **C.** The player selects the rendition URL. A CDN serves the requested object.

At Devmaxx’s illustrative 480p rung of 1.5 Mbps, the same four seconds take three seconds to download on a 2 Mbps link, giving the player one extra second of buffered playback per completed segment under these assumptions. [ABR walkthrough](01_README.md#abr-decision-by-decision)

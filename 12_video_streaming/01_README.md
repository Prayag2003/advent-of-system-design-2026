# Day 12 · Video streaming

[Interview questions](02_INTERVIEW_QA.md) · [Worked answers](03_solution.md) · [Series index](../README.md)

[Presentation](slides/index.html) · [MP4 clips](media/README.md) · [Editable animation project](video-projects/streaming/README.md)

## Problem

A creator uploads a high-quality film before Friday’s premiere. The service prepares it once for 200,000 concurrent viewers. One viewer starts on 8 Mbps Wi-Fi in 1080p, then enters a tunnel and drops to 2 Mbps. The player should switch quality before its buffer empties and remember the viewer’s place if they leave.

Assume the premiere is a prerecorded on-demand asset released at a scheduled time. The prompt gives no requirement for a synchronized playhead or live ingest.

[Devmaxx’s guide to bitrate ladders, segments, and adaptive bitrate](https://www.devmaxx.dev/articles/video-streaming-and-abr)

## Requirements

### Functional

- Accept a high-quality upload and produce five renditions, from 240p at 0.5 Mbps to 1080p at 6 Mbps, totaling 12 Mbps.
- Package renditions into short, time-aligned segments and publish a manifest so clients can discover the available qualities and media URLs.
- Start playback and adapt quality to measured delivery speed and buffer depth.
- Save each viewer’s playback position periodically and restore it on a later session.

### Non-functional

- **Premiere capacity:** handle 200,000 concurrent viewers averaging 5 Mbps each.
- **Startup and continuity:** measure time to first frame, startup failure rate, and rebuffer time. The prompt gives no numeric latency or stall targets.
- **Upload throughput:** process 500 source hours/day and finish the premiere transcode and validation before release.
- **Reliability:** keep progress writes off the segment-delivery path and avoid publishing references to incomplete media. Playback depends on the connection sustaining a usable rendition or having enough buffered media to bridge the outage.

## Back of the envelope

**Given:**

- Premiere audience: 200,000 concurrent viewers
- Premiere duration: 2 hours
- Average watched bitrate: 5 Mbps/viewer
- Upload volume: 500 video hours/day
- Combined bitrate of the five renditions: 12 Mbps

Use decimal GB/TB, 365 days/year, and an illustrative 4-second segment. Assume the given bitrates cover the payload being estimated. Exclude protocol overhead, source files, replication, and media tracks outside that bitrate.

| Quantity | Calculation | Result |
| --- | --- | ---: |
| Premiere edge throughput | 200,000 × 5 Mbps | **1 Tbps** |
| Premiere CDN egress | 1 Tbps × 7,200 s ÷ 8 | **900 TB** |
| Storage per source hour | 12 Mbps × 3,600 s ÷ 8 | **5.4 GB** |
| New rendition storage per day | 500 × 5.4 GB | **2.7 TB** |
| New rendition storage per year | 2.7 TB × 365 | **985.5 TB** |
| Media GETs, one segment stream per viewer | 200,000 ÷ 4 s | **50,000/s** steady state |
| Progress writes at an assumed 5-second interval | 200,000 ÷ 5 s | **40,000/s** before coalescing |

The GET estimate excludes separate audio requests, retries and initialization objects. The launch burst can exceed the steady request rate. CDN egress measures bytes sent to viewers. Origin traffic depends on cache misses, cache topology, and request coalescing.

## High-level design

```mermaid
flowchart LR
  C[Creators] -->|Upload source| U[(Source object storage)]
  U -->|Upload completed| Q[Transcode queue]
  Q --> T[Transcode five renditions and package]
  T -->|Write segments and playlists| O[(Versioned origin storage)]
  T -->|Publish validated version| M[(Video catalog)]
  V[Viewers and player] -->|Play and progress| A[App servers]
  A -->|Entitlement and ready version| M
  A -->|Read and write resume position| P[(Watch progress)]
  A -->|Manifest URL and resume position| V
  V -->|Pull playlists and segments| E[CDN]
  E -->|Cache miss| O
```

- **Upload and transcode.** Issue a scoped upload URL. A completed upload queues a job keyed by video and source version. Workers encode the ladder with matching presentation-time boundaries and independently decodable starts across switchable renditions. Package the files and validate timelines, initialization data, and playlist references before publishing.
- **Origin and CDN.** Store immutable, versioned media. For HLS, the multivariant playlist links to rendition media playlists, which list the segment URLs. The player fetches them over HTTP through the CDN. A shield cache can consolidate misses from many edges. [HLS specification](https://www.rfc-editor.org/rfc/rfc8216.html) · [Apple’s HLS authoring guide](https://developer.apple.com/streaming/hls-authoring-specification-for-apple-devices.html)
- **App servers.** Authorize playback, resolve the ready asset version, and return a playback URL and resume position. Enforce access at the CDN before serving protected cached content. Keep per-viewer authorization separate from the shared cache key wherever possible.

## API and data model

```text
POST /videos/uploads                 -> video_id, upload_url
POST /videos/{video_id}/play         -> session_id, manifest_url, resume_ms
PUT  /videos/{video_id}/progress      {session_id, sequence, position_ms}

Video: video_id, owner_id, source_version, ready_version, release_at, state
AssetVersion: video_id, version, manifest_key, duration_ms, state
WatchProgress: viewer_id, video_id, session_id, sequence, position_ms
```

Scope progress by authenticated viewer and video. Reject out-of-order updates within a session using its increasing sequence. Define which concurrent session may update the shared resume point, such as the most recently started playback session. Accept backward seeks from that session. Coalesce regular writes and attempt a final update on pause or exit.

## Request paths and trade-offs

### Production ingest, encoding, and publication

1. **Upload and probe.** The upload API creates the video record and issues scoped multipart upload credentials. The creator uploads directly to source storage. Once the upload is complete, verify its size and checksum, then probe duration, frame rate, audio tracks, and timestamps. Record the exact source version so a later upload cannot change what a queued job reads.
2. **Schedule and encode.** Put the job on a durable queue keyed by video, source version, and encoding profile. Reserve capacity for the premiere and scale workers using queue age and estimated processing time. For a long asset, a distributed encoder can process source time ranges in parallel, then assemble each output with a consistent timeline. At 500 source hours per day, the pipeline must process about 21 source hours per wall-clock hour on average. Worker count depends on measured encoding speed across the full ladder and the burst you need to absorb.
3. **Package and validate.** The encoder creates compressed samples. The packager groups samples into timed, independently decodable segments and writes playlists. Check codec declarations, peak bitrates, timestamp alignment, audio sync, and segment references. Test startup, seeking, and switching with representative clients. Production ladders may vary by title and device. A low-motion talk and a fast action film can need different bitrates at the same resolution. [Apple’s HLS authoring specification](https://developer.apple.com/streaming/hls-authoring-specification-for-apple-devices.html)
4. **Publish atomically.** Write each attempt to an isolated prefix. Once all objects are readable and validated, conditionally update the catalog’s ready-version pointer for the expected source. Duplicate queue deliveries can reuse the completed result, and a late worker cannot replace a newer encode. Keep the previous version available while sessions still reference it. Separate readiness from the scheduled release so preparing assets early cannot unlock the premiere.

### HLS from the play button to the first frame

HLS defines how the player discovers and fetches media over HTTP. ABR is the player’s policy for selecting the next quality. DASH has the same basic separation and describes its streams in an XML MPD. The example below uses HLS with fragmented MP4 (fMP4). [HLS specification](https://www.rfc-editor.org/rfc/rfc8216.html) · [Apple’s CMAF and HLS guide](https://developer.apple.com/documentation/http-live-streaming/about-the-common-media-application-format-with-http-live-streaming-hls/)

1. **Authorize playback.** The app checks entitlement and release time and returns a versioned URL such as `/film/v3/master.m3u8`, playback credentials, and the resume position.
2. **Read the multivariant playlist.** Each `EXT-X-STREAM-INF` entry describes a playable variant and points to a media playlist. `BANDWIDTH` declares the peak segment bitrate of the playable combination. `AVERAGE-BANDWIDTH`, when present, describes its average. `CODECS` and `RESOLUTION` help the player filter variants. Separate audio and subtitle tracks can be referenced by `EXT-X-MEDIA` groups.
3. **Load the selected media playlist.** `EXTINF` gives the duration of the following segment. `EXT-X-MAP` points to initialization data such as track configuration. The player fetches that data and the media around the requested playhead, then starts when it has enough to decode and play. `EXT-X-ENDLIST` says the playlist is complete.
4. **Switch on the same timeline.** If the last 1080p segment covers 0–4 s, the next 480p segment must begin at 4 s and let the decoder enter independently. The player loads the new playlist and initialization data if needed. Segment numbers are local to each playlist, so use the presentation timeline to match positions. [HLS specification](https://www.rfc-editor.org/rfc/rfc8216.html)

An illustrative multivariant playlist showing two of the five rungs for a short sample. The declared peak rates are examples, distinct from the nominal rates used for sizing.

```m3u8
#EXTM3U
#EXT-X-INDEPENDENT-SEGMENTS
#EXT-X-STREAM-INF:BANDWIDTH=1800000,RESOLUTION=854x480
480p/index.m3u8
#EXT-X-STREAM-INF:BANDWIDTH=7000000,RESOLUTION=1920x1080
1080p/index.m3u8
```

The complete media playlist for the eight-second 480p sample.

```m3u8
#EXTM3U
#EXT-X-VERSION:7
#EXT-X-TARGETDURATION:4
#EXT-X-PLAYLIST-TYPE:VOD
#EXT-X-MAP:URI="init.mp4"
#EXTINF:4.000,
seg-000.m4s
#EXTINF:4.000,
seg-001.m4s
#EXT-X-ENDLIST
```

At `/film/v3/480p/index.m3u8`, the first segment resolves to `/film/v3/480p/seg-000.m4s`. Separate audio would add its own playlist and media requests. A live event would keep publishing new segments and updating media playlists as viewers follow the live edge. Low-Latency HLS can expose partial segments before a full segment is ready. Friday’s prerecorded premiere can serve completed playlists from cache once access opens. [Apple’s Low-Latency HLS guide](https://developer.apple.com/documentation/HTTP-Live-Streaming/enabling-low-latency-http-live-streaming-hls)

![The player requests a master playlist, a 480p playlist, initialization data and the first two segments.](assets/hls-requests.jpg)

### ABR decision by decision

The Devmaxx example uses a five-rung H.264 ladder totaling **12 Mbps**. Each rung has a nominal bitrate. Actual segment sizes vary with the encode. [Devmaxx’s bitrate ladder](https://www.devmaxx.dev/articles/video-streaming-and-abr)

| Rung | Resolution | Nominal bitrate |
| --- | --- | ---: |
| 1080p | 1920 × 1080 | 6 Mbps |
| 720p | 1280 × 720 | 3 Mbps |
| 480p | 854 × 480 | 1.5 Mbps |
| 360p | 640 × 360 | 1 Mbps |
| 240p | 426 × 240 | 0.5 Mbps |

A player typically starts conservatively, measures delivered media bytes over time, and uses the playable buffer in seconds to decide how aggressively it can move up. Decoder capability and viewport can cap the choices. [dash.js ABR rules](https://dashif.org/dash.js/pages/usage/abr/)

Use an illustrative policy that budgets 80% of measured throughput and checks that the expected download fits before the buffer runs out. Estimate download time from segment size and safe throughput, leaving room for request latency, initialization, and audio. In production, variable bitrate means that individual segments can exceed estimates based on averages. Fast downshifts and slower upgrades help the player recover without oscillating. [dash.js buffer rule](https://dashif.org/dash.js/pages/usage/abr/insufficient-buffer-rule.html)

**Tunnel example.** Assume the player has six seconds buffered at the instant it chooses its next four-second segment. At 8 Mbps the illustrative budget was 6.4 Mbps. At 2 Mbps it falls to 1.6 Mbps, making 480p a candidate. The table uses nominal video sizes and the actual 2 Mbps link, excluding overhead.

| Choice | Segment size | Download time | Playback effect |
| --- | ---: | ---: | --- |
| 1080p at 6 Mbps | 3 MB | 12 s | Buffer empties after 6 s |
| 480p at 1.5 Mbps | 0.75 MB | 3 s | Buffer grows from 6 s to 7 s on arrival |
| 360p at 1 Mbps | 0.5 MB | 2 s | Buffer grows to 8 s on arrival |

![At 2 Mbps, a 480p segment takes 3 seconds and a 1080p segment takes 12 seconds against a 6-second buffer.](assets/bandwidth-drop.jpg)

The 480p download finishes with three seconds to spare. The 1080p download would take twice as long as the buffer lasts.

If the connection drops during a 1080p request, the player can use partial download progress to estimate the remaining time and abandon the request when replacing it at lower quality is likely to finish sooner. If the stall has already started, it can restart from a lower rung and rebuild its buffer. A complete outage can only be bridged by already buffered media. After the tunnel, climb once throughput stays higher and the buffer recovers. [dash.js ABR rules](https://dashif.org/dash.js/pages/usage/abr/)

### How a segment moves through the CDN

After the app authorizes playback, the player fetches the HLS playlists and segments from the CDN. Suppose it has buffered `1080p/seg-010.m4s` for 40–44 s. When the link drops, its next video request can target `/film/v3/480p/seg-011.m4s` for 44–48 s, fetching the corresponding playlist and initialization data first if needed. Match the time interval across playlists. The segment numbers here are illustrative.

1. **Authorize.** The edge validates the request’s credentials. A versioned path identifies the shared object. The rendition and segment interval are part of that identity.
2. **Miss.** If the edge has no usable cached copy, it pulls the object upstream, optionally through a shield. It caches the response and delivers the bytes to the player.
3. **Hit.** A second authorized player requesting the same version and 480p interval at that edge can reuse the cached response. A 1080p request uses a different cache entry. The player’s ABR decision determines which URL it asks for.

### Operating the premiere

- **Cache shared assets.** Use immutable versioned paths for completed VOD playlists, initialization files, and segments. The edge verifies a scoped signed cookie or URL before serving even a cache hit. Configure the cache key so validated per-viewer credentials do not fragment it. Keep the origin private and keep personalized play and progress responses outside the shared media cache. For licensed content, DRM adds encrypted media and a separate license exchange. Test that credentials can refresh during a long session.
- **Absorb the release burst.** Warm likely startup variants where supported, check geographic edge capacity, and load-test both cold caches and the playback API. The edge handles viewer requests, and a shield helps collapse concurrent misses across locations. Measure origin requests and origin bytes separately from edge hit rate. A popular cold segment, a long tail of seeks, and a CDN failover produce different miss patterns. Retry transient segment fetches within the remaining buffer budget. If a second CDN is configured, test that it serves the same version and honors access rules. [CloudFront Origin Shield](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/origin-shield.html)
- **Protect resume state.** At a five-second interval, jitter updates and partition storage by viewer ID to spread writes. Use a conditional update on the active session and sequence so a delayed write from another session cannot overwrite a recent seek. Keep progress updates asynchronous to media delivery. During a progress outage, playback continues and a later successful update can restore the latest position.
- **Watch the player as well as servers.** Collect play-to-first-frame time, startup failure rate, rebuffer time divided by playing plus rebuffering time, and delivered quality. Break them down by device, app version, region, ASN, and CDN. Correlate a spike in stalls with segment fetch times and errors. A rise isolated to one encode across CDNs points toward packaging or decoding. A rise isolated to one delivery path is a reason to check edge and origin health.
- **Tune segment length from measurements.** Shorter segments give the player more switch opportunities at the cost of more GETs and potentially more frequent keyframes. Longer segments lower request count and can improve encoding efficiency, but a large in-flight download is harder to finish when a connection drops.

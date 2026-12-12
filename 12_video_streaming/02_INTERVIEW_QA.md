# Day 12 · Video streaming interview questions

[Design notes](01_README.md) · [Worked answers](03_solution.md)

1. **What goes through the app servers?** Playback authorization, asset selection, and resume state. The CDN delivers the video payload directly to the player.
2. **Why align segment boundaries across renditions?** The next segment in another rendition should represent the same point in playback and start where the decoder can enter independently. Match timestamps and random-access boundaries.
3. **What does an HLS player fetch first?** The multivariant playlist describes available versions. The selected media playlist provides segment references. The player fetches required initialization data and media.
4. **What protects the origin when Friday’s premiere opens?** Shared versioned URLs, edge caching, a shield, and collapsed forwarding reduce repeated fetching. Warm likely startup assets and test cold-cache behavior.
5. **What does the 1 Tbps estimate measure?** Aggregate CDN-to-viewer payload throughput at 200,000 concurrent viewers and 5 Mbps each. Origin capacity depends on the cache miss workload.
6. **How does the player react to the tunnel?** It uses download throughput and buffer depth to request a lower rendition for the next segment. It may still stall if the buffer empties before that segment arrives.
7. **How do you publish a new encode safely?** Stage segments and playlists under a new version, validate them, and atomically switch the catalog pointer only when that version is ready.
8. **Can the server just save the highest watched position?** Viewers can seek backward intentionally. Use ordered updates within an authorized session and a defined winner for simultaneous devices.
9. **What trade-off changes with segment length?** Shorter segments improve adaptation opportunities but increase HTTP request volume and can add encoding overhead if keyframes become more frequent.
10. **What would you measure during the premiere?** Startup latency, startup failures, rebuffer ratio, quality distribution, edge cache hit rate, origin throughput, and errors by device and region.
11. **What changes when the player switches from 1080p to 480p?** It fetches media at the same next presentation time from the 480p playlist and loads that variant’s initialization data if needed. Verify matching timestamps and independently decodable starts when packaging.
12. **Why might 480p at 1.5 Mbps still be risky on a 2 Mbps link?** That bitrate is nominal. A complex segment can be larger, the audio may download separately, and the link may dip further. Estimate the time until the segment is playable against the remaining buffer.
13. **Can two viewers with different signed credentials hit the same cache entry?** Yes, if the edge checks both credentials independently and the cache key represents the same shared media bytes. Keep the asset version and rendition in the key.
14. **What happens if a timed-out encoding worker finishes after its replacement?** Keep outputs under separate attempt prefixes and require a conditional catalog update. A stale attempt can leave objects for cleanup without changing the version viewers receive.
15. **How would you distinguish a bad encode from a slow CDN?** Compare errors by asset version, rendition, and CDN. Decode failures for the same rendition across delivery paths suggest an encode or packaging defect. Slow segment fetches concentrated on one delivery path point toward that path.

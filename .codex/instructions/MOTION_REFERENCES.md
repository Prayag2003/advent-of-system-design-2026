# Motion references for Advent lessons

## Day 4 · Pastebin

User-supplied references for pacing, animation effects, overlays, and editing.

- [Instagram reel DgSUoEIPRaR](https://www.instagram.com/reel/DgSUoEIPRaR/?knvt=MWRlejlrYzI4MzA1Zg==)
- [Instagram reel DfZiMLtSaca](https://www.instagram.com/reel/DfZiMLtSaca/?cnvx=MWFxZzAwaTZlNmk3NA==)
- [Instagram reel DfxptmQSYaf](https://www.instagram.com/reel/DfxptmQSYaf/?lqvp=cWNoMGN2eWVwMDk4)

Playback was unavailable during the Day 4 review. Keep these links for future visual reference.

The [Day 4 HTML slides](../../04_pastebin/slides/index.html) use a lavender-and-cream editorial layout and axonometric component models. Day 3’s animation is the reference for depth, legibility, and following a request through distinct stages. Day 4 keeps component positions stable across its write, read, and revocation scenes. The animation runs in the browser and uses the same slides for manual navigation and timed recording.

## Days 16–17 · Request paths on a stable map

The setupashwin reel compares a reverse proxy, load balancer, and API gateway. Around 0–3 seconds it previews the three roles on one diagram. Around 4–9 seconds it shifts between angled and overhead views while keeping the same actors and routes recognizable. Around 12–22 seconds it moves closer to the reverse proxy and uses one accent color to identify the component and the active request. [Instagram reference](https://www.instagram.com/reel/DhApCdGhujO/?gwpx=dW1qdDNlZGhuNndm)

For a short architecture clip, keep actors in fixed positions, highlight the stage and matching path together, and send a visible packet along that path. Use shallow depth to distinguish infrastructure from labels. Give each stage enough time to read, and leave the final owner or durable state visible. Day 16 applies this to the batch append, consumer read, and durable upsert. Day 17 applies it to the conversation query and the owning shard.

## Day 17 · Teach the system before naming the technique

- Ground each new term in a concrete example. Split one table into visible row groups before defining sharding. Highlight two rows with the same shard key, then follow that key through the hash function and the routing lookup. Keep the field value, hash output, and shard identity visibly distinct.
- Motivate fan-out with two queries over the same topology. A query for one conversation has its placement key. A count across all conversations supplies only a time filter, so the router asks each shard in parallel and combines its local count.
- Build up to consistent hashing. Change the divisor in a modulo example, place the key and shard tokens on a small numbered ring, and walk clockwise. Show a key that changes owner and a key that keeps its owner when a new token arrives. Use a separate comparison to introduce virtual nodes and the fleet-scale migration estimate.
- Use the camera to reveal the relevant relationship. An angled view shows the app, router, and owning shard as separate components. A near-overhead view makes parallel routes easy to compare. A close-up can follow a packet or ownership handoff. Keep the labels screen-facing and give viewers a stationary view before the next move.
- Match the visual to the question. Use a row table for a shard key, arithmetic for modulo, a ring for ownership, and a shared time axis for slow replies. Carry colors and type across scenes so the deck feels consistent.

[Day 17 slide deck](../../17_database_sharding/dist/database-sharding/index.html)

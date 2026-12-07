# Day 7 · Chat App Interview Practice

Try each prompt aloud before reading the suggested answer. Use the [design notes](01_README.md), [worked answers](03_solution.md), or [Chat App](roadmap/index.html) to trace the same flows.

## 1. You need fast chat updates with little traffic when the chat is quiet. How would you choose a transport?

- Polling is easy to implement. A phone that polls every few seconds generates empty requests during quiet periods and can wait an entire interval for an update.
- Long polling holds an outstanding request until a message or timeout, then starts another. It can work when a persistent bidirectional connection is unavailable.
- Use WebSocket for active sessions. Either side can send over the open connection. Use mobile push as a hint to sync when the app is inactive.

## 2. How many chat servers do you need at peak?

- At one connection per online user, `170M × 10% = 17M` open connections.
- At `50,000 connections/server`, the capacity floor is `17M ÷ 50,000 = 340 servers`.
- In a deployment, model device count, resource use per socket, uneven load, and spare capacity during failures and maintenance.

## 3. Ben receives #42 while his last contiguous message is #40. What happens?

- His app knows #41 is missing. It holds #42 and requests the messages after #40, then displays #41 and #42 in sequence.
- Allocate the sequence alongside the write within the conversation. Client clocks and arrival times can disagree across devices.
- If Ana’s writes can reach the server out of order, the committed sequence gives everyone the same order. Preserving her tap order as well requires sending in order or carrying sender order explicitly.

## 4. The server committed a send, but Ana never got the reply. What does she see after retrying?

- Ana retries with the same client message ID. The service looks up that ID within the sender and conversation and returns the existing sequence and acceptance.
- The original commit includes a recoverable delivery event. A worker can still deliver after the gateway restarts.
- If the first attempt never committed, the retry can commit it and acknowledge it as a new message.

## 5. What evidence lets Ana’s app show each receipt?

- **Accepted** follows the durable server commit. Ana sees one tick in the prompt.
- **Delivered** follows an acknowledgment from Ben’s app after it receives the message. Ana sees two ticks.
- **Read** follows a separate acknowledgment when Ben views the chat. A live event or receipt sync can inform Ana when she reconnects.

## 6. Ben is offline and never gets the push. How does the chat recover?

- Ana’s write has already committed. On reconnect, Ben reports the highest contiguous sequence cached on that device for each conversation that needs syncing.
- The server returns the missing ranges from durable storage. Ben merges those pages with any live deliveries and deduplicates by conversation and sequence.
- A retention or membership boundary may require an explicit reset or a new cursor.

## 7. How do you size heartbeats and keep them from arriving in a burst?

- One heartbeat every 30 seconds from 17M connections gives `17M ÷ 30 ≈ 566,667 heartbeats/s` at peak on average.
- Stagger timers and allow grace for a missed beat. Shorter intervals detect dead sockets sooner and consume more capacity and battery.
- Track heartbeat volume, timeout rate, and reconnect rate separately.

## 8. What changes when one conversation has a very large group?

- Keep one durable message and order it within the conversation. Batch or partition delivery across devices so a slow recipient can catch up independently.
- Watch the ordered write path for that conversation. Moving unrelated conversations to other partitions frees shared capacity.
- Track send to commit latency and delivery lag separately so a slow fan-out does not hide an overloaded sequencer.

## 9. Walk through the HTTP/1.1 WebSocket handshake.

- The client asks for `Upgrade: websocket`. The server validates the handshake and replies `101 Switching Protocols` when it accepts.
- Both sides then send WebSocket frames over that connection. An active socket lets the server deliver immediately while Ben’s app is online.
- If the app goes offline, a push can prompt it to reconnect. The app resumes from its saved sequence.

## 10. Ana connects to Server 12 and Ben connects to Server 27. Trace live delivery.

- Server 12 passes the send to the message service. Once it commits, a delivery event can be processed.
- The worker looks up Ben’s current device session and publishes to Server 27’s channel. Server 27 writes to its own socket for Ben.
- A missing or stale route can delay live delivery. Push can prompt a reconnect and the durable log supplies missed messages.

## 11. A group has 300 connected members across 40 servers. How many forwards do you need?

- Group the resolved recipients by destination gateway. Send 40 gateway-targeted forwards for this batch.
- With one device per member, gateways still write to 300 sockets in total. The savings are between servers.
- Keep a single authoritative message for that group conversation so disconnected members can recover it later.

## 12. What does the presence system do when Ben misses a heartbeat?

- The gateway renews an expiring lease on each heartbeat. With a 30-second interval and a two-miss policy, the lease expires about 60 seconds after the last heartbeat, before any grace period.
- Check for another live device before marking the user offline. Deliver changes to viewers subscribed to Ben’s presence, such as those with the chat open.

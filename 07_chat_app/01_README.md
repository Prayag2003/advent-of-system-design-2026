# Day 7 · WebSockets, acks, and delivering every chat message

[Interactive roadmap](roadmap/index.html) · [Interview practice](02_INTERVIEW_QA.md) · [Worked answers](03_solution.md) · [Checkpoint clips](media/README.md) · [Editable animations](video-projects/chat-relay/README.md)

## 1. Problem

Ana sends “Running late,” followed by “Start without me.” When Ben is online, the server should reach his phone immediately. If the second message takes a faster route, the app should still show both in the right order. If Ben’s phone is off for a day, the messages should appear once each when he reconnects.

Start with text messages in direct conversations. Extend delivery to groups after the direct path works.

## 2. Requirements

### Functional requirements

1. **Send and receive text.** Allow participants to exchange messages while online and read missed messages after reconnecting.
2. **Keep the conversation ordered.** Display messages in the same order on each device and recover missing messages when the app detects a gap.
3. **Show receipts.** Report server acceptance, delivery to the recipient app, and read status as separate events.
4. **Show presence.** Indicate whether a user has an active session and update interested viewers when that changes.
5. **Deliver to groups.** Route one stored group message to the connected devices of authorized members.

### Non-functional requirements

1. **Low latency.** Push new messages over existing connections during active chat so the recipient can get them immediately.
2. **Durability.** An accepted message survives a gateway restart and remains available for catch-up within retention.
3. **One copy on screen.** Make both send retries and duplicate deliveries safe. Visible deduplication is a property of the application.
4. **Peak capacity.** Support the peak number of sockets and heartbeats with spare capacity for failures and reconnects.

## 3. Back-of-the-envelope sizing

**Given:**

- 170 million daily users
- 10% online at peak
- 50,000 connections per chat server
- One heartbeat every 30 seconds per open app

Assume one open connection per online user and stagger heartbeat timers.

| What to size | Calculation | Peak estimate |
| --- | --- | ---: |
| Open connections | 170,000,000 × 10% | **17,000,000** |
| Chat servers at the connection limit | 17,000,000 ÷ 50,000 | **340** |
| Inbound heartbeats per second | 17,000,000 ÷ 30 | **≈ 566,667/s** |
| Inbound heartbeats per fully loaded server | 50,000 ÷ 30 | **≈ 1,667/s** |

The connection limit is an input to measure under realistic traffic. Idle sockets still use memory, file descriptors, and connection state. Size the fleet above 340 for uneven load, rolling deploys, and the burst of reconnects when a gateway goes down. The heartbeat figure counts inbound heartbeats and assumes they’re spread out. Message throughput and storage need send rate, payload size, and retention inputs.

The supplied reading uses a separate 50-million-user example. At 10% peak concurrency it yields 5 million connections, 100 servers, and about 166,667 heartbeats per second. The Day 7 answers use 170 million.

## 4. High-level design

```mermaid
flowchart LR
  A["Ana’s phone"] <-->|"WebSocket"| G12["Chat server 12"]
  B["Ben’s phone"] <-->|"WebSocket"| G27["Chat server 27"]
  G12 -->|"Send"| M["Message service"]
  M <-->|"Commit or read by sequence"| L[("Durable conversation log")]
  M -->|"Accepted after commit"| G12
  L -->|"Committed event"| W["Delivery worker"]
  G12 -->|"Renew local sessions"| R[("Session registry")]
  G27 -->|"Renew local sessions"| R
  W -->|"Look up Ben’s gateway"| R
  W -->|"Publish to gateway 27 channel"| Q["Live routing"]
  Q --> G27
  W -->|"No live session"| P["APNs / FCM"]
  P -.->|"Wake hint"| B
  G27 <-->|"Sync pages and receipts"| M
```

| Component | Responsibility |
| --- | --- |
| Chat gateway | Authenticates the connection, holds local sockets, renews session leases, and forwards protocol events. |
| Message service | Checks membership, deduplicates sends, assigns a conversation sequence, and commits before acknowledging. |
| Durable log and outbox | Store one message and one recoverable delivery event together. Supply ordered pages on reconnect. |
| Session registry | Maps user devices to gateways with expiring leases. Redis is one implementation option. |
| Delivery worker | Looks up online recipients and routes a committed event to their gateways. May request push for offline devices. |
| Push provider | Sends a best effort signal that can prompt the app to catch up. |

A send carries `conversation_id`, `client_message_id`, and the body. Deduplicate by `(conversation_id, sender_id, client_message_id)`. Store and read messages by `(conversation_id, sequence_number)`. The per-device sync cursor records the highest contiguous sequence in each conversation. Delivery and read receipts are separate progress markers.

## 5. Getting messages to the phone

| Approach | How it works | Delay and cost |
| --- | --- | --- |
| Polling | Phone asks on a timer. | Delivery can wait a full interval. Quiet chats still generate requests. |
| Long polling | Server holds the request for news or a timeout. The client asks again after the reply. | Lower delay than fixed polling, with a new request after the response. |
| WebSocket | Both sides send frames over an open connection. | The server can deliver immediately. The gateway keeps a socket per connected device. |
| Push notification | APNs or FCM can notify the user or give an inactive app a chance to sync. | Timing and delivery are best effort and depend on device and platform behavior. |

With the classic HTTP/1.1 handshake, the client sends `Upgrade: websocket` and the server accepts with `101 Switching Protocols`. Both can then send frames over the same underlying TCP connection. [RFC 6455](https://www.rfc-editor.org/rfc/rfc6455.html#section-1.3)

Apple documents that APNs persistent storage keeps only one notification per app per device when it cannot deliver. Treat the push as “you have new messages.” The app reads the actual messages from the durable log. [Apple APNs delivery documentation](https://developer.apple.com/documentation/usernotifications/viewing-the-status-of-push-notifications-using-metrics-and-apns)

## 6. Keeping order

The message service commits “Running late” as **#41** and “Start without me” as **#42**. If #42 reaches Ben first, his app holds it and fetches after #40. Once it has #41, it can show #41 followed by #42. The sequence tells the app both the ordering and where to look for a gap.

![Ben’s app holds message 42 because 41 is missing after cursor 40.](assets/missing-message.jpg)

**Before sync.** Ben has received #42, but the last uninterrupted sequence ends at #40.

![After fetching message 41, Ben’s app displays both messages and advances to 42.](assets/ordered-messages.jpg)

**After sync.** Both messages are visible and the cursor advances to #42.

Allocate the next sequence as part of the durable write for that conversation. Independent conversations can write in parallel. A global sequence would make them share one ordering point, and phone timestamps can drift. If sends can reach the server out of tap order, preserve Ana’s local order with ordered submissions or an explicit sender ordering rule. The conversation sequence itself reflects commit order.

## 7. Acks, ticks, and retries

| Step | Event | Meaning in the prompt |
| ---: | --- | --- |
| 1 | Ana’s app sends the message with a client ID. | Send is pending. |
| 2 | The service commits the message with the next conversation sequence. | The message is recoverable. |
| 3 | The server acknowledges the commit to Ana. | **One tick.** The server has accepted it. |
| 4 | The recipient gateway sends the stored message to Ben. | Live delivery is attempted. |
| 5 | Ben’s app acknowledges that it received the message. | **Two ticks.** It reached Ben’s app. |
| 6 | Ben opens the chat and the app sends a read receipt. | The app reports that Ben saw the conversation. |

If the first ack is lost after the commit, Ana resends with the same client message ID. The service returns #41 again. Ben may also see #41 through both live delivery and sync. Upserting by conversation and sequence gives his UI one copy.

## 8. Offline delivery

If Ben’s phone is off, #41 stays in the conversation log. A push may prompt him to return. Either way, on reconnect his app submits its last contiguous sequence for each conversation that needs catch-up. With a cursor of #40, the message service returns #41 onward, in order, using pages if needed. Ben merges those pages with live events and persists the new cursor only after saving the contiguous messages.

## 9. Presence

Each open app sends a heartbeat every 30 seconds. In this design, the gateway expires a session after two missed beats, about 60 seconds from the last heartbeat before any grace period. A user is online while at least one device has a live lease. When a connection returns, the gateway creates a new lease and the app catches up on messages. Send presence changes to people viewing the chat or otherwise subscribed to that presence.

## 10. Routing between servers

Ana is connected to **Server 12** and Ben to **Server 27**. After #41 commits, the delivery worker asks the shared registry where Ben is connected. It publishes the event to Server 27’s channel. Server 27 writes it to Ben’s local socket. If Ben has no live session, the worker can request a push and Ben can recover from the log when he returns.

Redis Pub/Sub can carry this live hop. Redis delivers these events at most once to subscribers, so a lost event must be recoverable through a sync on reconnect, a detected gap, or periodic reconciliation if the socket stays open. The durable conversation log and outbox carry the reliability obligation. [Redis Pub/Sub delivery semantics](https://redis.io/docs/latest/develop/pubsub/#delivery-semantics)

## 11. Group delivery

A group message to **300 connected members across 40 gateways** can use **40 gateway-targeted forwards**. Group recipient device routes by their gateway ID, send one copy to each gateway, and let each gateway write to its local recipients. With one device per member the system still makes 300 local socket deliveries. Each device can recover missed messages from the same conversation log.

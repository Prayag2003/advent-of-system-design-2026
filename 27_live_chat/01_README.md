# Day 27 · How does live chat reach 200,000 people?

[Reel](media/Day27-Live-Chat.mp4) · [Interview practice](02_INTERVIEW_QA.md) · [Worked answers](03_solution.md) · [Video project](video-projects/live-chat/README.md)

## 1. Problem

Maya types “What a save!” in a live stream. Her phone sends one message to gateway 7. The other viewers are connected to different gateways. How can the message reach them in about two seconds, and how can someone watching tomorrow see it at the right moment?

## 2. Requirements

### Functional requirements

- Keep a WebSocket open per viewer. Let a viewer join a room, send a message and receive updates over the same connection.
- Check sender limits before publishing. Deliver messages to the gateways serving that room.
- Save accepted messages for replay. In a crowded room, sample ordinary messages for live display while preserving the streamer's, moderators' and each viewer's own accepted messages.

### Non-functional goals

- Target **under 2 seconds** from send to display for selected messages. Measure this at the receiving client.
- Plan around **50,000 open connections per gateway**. Measure bandwidth, processing time and queue depth separately.
- Bound the work for slow connections so one viewer cannot delay the rest of the room.

## 3. Back of the envelope

**Given:**

- **200,000 viewers**, one active chatter per **200 viewers**.
- **1 message per chatter every 20 seconds** on average.
- **50,000 WebSockets per gateway**.

| Calculation | Result |
| --- | --- |
| 200,000 ÷ 200 | 1,000 chatters |
| 1,000 ÷ 20 seconds | 50 incoming messages/s |
| 50 × 200,000 | 10,000,000 viewer deliveries/s |
| 200,000 ÷ 50,000 | At least 4 gateways by connection count |

The delivery estimate assumes every viewer, including the sender, receives every message. With four evenly loaded gateways, each would handle **2,500,000 deliveries/s**. Four is a lower bound. Payload size, peak rates and available bandwidth determine whether more are needed.

The separate overload example has **60,000 chatters** sending **600 messages/s**. It gives no total viewer count. A viewer who sees around **10 ordinary messages/s** receives about **60 times fewer** ordinary messages. Protected messages add traffic.

## 4. High-level design

```mermaid
flowchart TD
    A["Maya's app"] -->|WebSocket| G["Gateway 7 · check limits"]
    G -->|Publish once| R["Room channel · match-27"]
    R -->|One copy| G
    R -->|One copy each| B["Other subscribed gateways"]
    G -->|Next batch| V["Local viewers including Maya"]
    B -->|Next batch| W["Their local viewers"]
    R -->|Asynchronous consumption| P["Replay writer"]
    P --> D[("Chat history")]
```

A **gateway** owns the open sockets and a list of local viewers by room. A **channel** is a named destination. The broker delivers a published message to each subscribed gateway. Each gateway then distributes its copy to its local sockets. This last step is **fan-out**.

For a room spread across 40 gateways, one publish reaches 40 subscribers, including gateway 7. The gateway subscribes when its first local viewer joins and leaves the channel when its last viewer leaves. [WebSocket protocol](https://www.rfc-editor.org/rfc/rfc6455) · [Publish and subscribe](https://redis.io/docs/latest/develop/pubsub/)

![Gateway 7 publishes one chat message to match-27, a channel with 40 subscribed gateways.](assets/room-channel.jpg)

**Publish once.** Gateway 7 sends “What a save!” to the room channel. Each subscribed gateway receives a copy.

![Gateway 7 sends its copy to five local viewers over their open connections.](assets/local-fan-out.jpg)

**Fan out locally.** This example shows five viewers connected to Gateway 7.

## 5. API and data model

Example client message on the socket

```json
{"type":"chat.send","roomId":"match-27","clientId":"m42","text":"What a save!"}
```

The gateway gets the sender identity and role from the authenticated session. It checks room membership and applies the sender's cooldown and rate limit. A rejected request receives a retry time. An accepted event includes a stable message ID, a room ID, sender ID, role, text and a timestamp relative to the stream.

Use a durable event stream with independent live subscriptions and a replay consumer. The replay writer stores each message once by ID and indexes it by room and stream time. A replay request can then read a time range. [Event streaming](https://kafka.apache.org/intro/)

## 6. Request paths and trade-offs

1. Maya sends a message over her existing connection.
2. Gateway 7 checks slow mode and her rate limit.
3. The gateway publishes one event to the room channel.
4. Every subscribed gateway receives a copy.
5. Each gateway selects messages for its viewers and pushes the next batch. The replay writer saves the accepted event independently.

**What if the replay writer falls behind?** Keep the durable events until the worker catches up. A retry with the same message ID should update the same record. A transient pub/sub channel alone can lose messages when a consumer disconnects.

**What if a viewer's network stalls?** Cap the outbound queue. Drop older ordinary messages first, and reconnect a persistently slow client. Keep a separate allowance for priority messages and monitor its use.

**What if the room gets noisy?** Select a readable subset of ordinary messages per viewer and merge protected messages by ID so a moderator sees their own message once. Batching reduces the number of frames. Sampling reduces the number of messages inside them.

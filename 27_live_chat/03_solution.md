# Day 27 · Live chat worked answers

[Design notes](01_README.md) · [Interview practice](02_INTERVIEW_QA.md)

## Q1. How many deliveries per second?

**10,000,000 deliveries/s.**

1. 200,000 viewers ÷ 200 = **1,000 chatters**.
2. 1,000 chatters ÷ 20 seconds = **50 messages/s**.
3. 50 messages/s × 200,000 recipients = **10,000,000 deliveries/s**.

This counts every viewer, including the sender. At 50,000 WebSockets each, the room requires at least four gateways.

## Q2. How does gateway 7 reach the other 39?

**C. Publish once to the room's channel, which its gateways subscribe to.** Each subscriber gets a copy and pushes it to its own viewers.

- A requires every gateway to know and reach all the others.
- B exceeds the connection capacity of one gateway.
- D creates 200,000 database polls per second for this room alone.

## Q3. What helps most with full links?

**A. Send each viewer about 10 messages/s, plus the streamer's messages.** Preserve moderator messages and each viewer's own messages too. For comparable sizes, 600 ÷ 10 gives about **60× less ordinary message traffic**.

- B moves the same total traffic between gateways.
- C groups messages in 500 ms batches. A viewer still receives all 600 messages each second.
- D allows one message per sender every 30 seconds. At an even rate, 60,000 ÷ 600 = 100 seconds between messages per sender, so the limit never activates.

## Q4. Match the techniques

| Technique | Job |
| --- | --- |
| Slow mode | Limit how often each chatter can send. |
| Batching | Group many messages into one frame. |
| Sampling | Give each viewer a readable subset. |
| Subscribe per room | Deliver only the rooms a gateway serves. |

## Q5. Trace one message

1. The app sends a message over its WebSocket.
2. The gateway checks slow mode and the sender's limit.
3. The gateway publishes to the room channel.
4. Every subscribed gateway receives one copy.
5. Each gateway pushes the next batch to its viewers.

A separate consumer saves accepted messages for replay.

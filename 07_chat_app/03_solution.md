# Day 7: Chat App Question Answers

[Design notes](01_README.md) · [Interview practice](02_INTERVIEW_QA.md) · [Chat App](roadmap/index.html)

## 1. Match message delivery methods

| Method | Behavior |
| --- | --- |
| P1 · Polling every few seconds | Asks over and over; most answers are empty. |
| P2 · Long polling | Server holds each request open until there is news, then the app asks again. |
| P3 · WebSocket | One open connection; either side can send whenever it likes. |
| P4 · Push notification | May wake an inactive app on a best effort basis, subject to platform behavior. |

For chat, use a persistent bidirectional connection for active sessions and push as a wake-up hint for background sessions. A reconnect always syncs from durable message storage.

## 2. How many chat servers at peak?

1. Online users: `170,000,000 × 1/10 = 17,000,000`.
2. Connections per server: `50,000`.
3. Minimum server count: `17,000,000 ÷ 50,000 = 340`.

**Answer: 340 servers at the stated connection limit.** Real deployments need spare capacity for failure, uneven load, maintenance, reconnect bursts, and multiple devices per user.

## 3. How should Ben order messages that arrive out of order?

**B — use a sequence number stamped by the server per conversation.** The sequence is allocated at the durable storage/ordering point. Every participant uses the same order; a missing number signals a gap to fetch. Phone clocks drift and arrival order merely repeats the network reordering problem. A global app-wide counter would serialize unrelated conversations unnecessarily.

This assumes both messages committed in Ana’s send order and were reordered on the way to Ben. If the writes are reordered before commit, the sequence still gives a consistent conversation order. Preserving Ana’s tap order would require ordered sends or an explicit sender ordering rule.

## 4. Put one message's lifecycle in order

**Answer in the supplied step labels: 1 → 2 → 3 → 4 → 6 → 5.** Step 6 confirms delivery. Step 5 reports that Ben viewed the chat.

1. Ana's app sends the message on its connection.
2. Server commits it with the next conversation sequence number.
3. Server acknowledges the durable commit to Ana (one tick in the prompt's convention).
4. Server pushes the stored message down Ben's connection.
5. Ben's app acknowledges receipt; Ana sees delivered/two ticks in the prompt's convention.
6. When Ben opens the chat and sees it, his app sends a separate read receipt.

If Ben was offline, steps 4–6 happen after reconnect and sync. The message is already safe on the server after step 3. A delivery acknowledgment is not a read receipt.

## 5. Ben is offline for an hour

**B — persist the message on the server; use push to wake the app, then sync from Ben's last sequence.** Push delivery is best effort and may be delayed or collapsed, so it cannot be the canonical copy. Within the retention window, Ben can recover whether or not the push arrives. A gateway’s memory can disappear on restart, and relying on Ana to resend would require her device to stay online.

## 6. Heartbeats per second

At the stated peak there are `17,000,000` online app connections. Each sends one heartbeat every 30 seconds:

`17,000,000 ÷ 30 = 566,666.7`

**Approximately 566,667 heartbeats per second.** This is an average if heartbeat times are spread evenly. Add jitter to avoid synchronized bursts, and account separately for reconnect traffic and retries.

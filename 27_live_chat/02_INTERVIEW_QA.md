# Day 27 · Live chat interview practice

[Design notes](01_README.md) · [Worked answers](03_solution.md)

## 1. Why can 50 incoming messages per second become 10 million deliveries?

Each incoming message has 200,000 recipients. Delivering all 50 to every viewer takes 50 × 200,000 deliveries/s. Sampling changes the recipient count for ordinary messages.

## 2. Is four gateways enough?

Four is the minimum for 200,000 sockets at 50,000 per gateway. Check the bandwidth and CPU cost of 2.5 million deliveries/s per gateway before choosing the fleet size. Leave room for failures and bursts.

## 3. Why does gateway 7 also subscribe?

Its own viewers need the published event. Sending through the shared channel gives them the same delivery path as everyone else. If the sender displays a local preview, reconcile it with the server event by ID.

## 4. How do you keep channels relevant?

Track the number of local viewers in each room. Subscribe on the first join and unsubscribe after the last departure. A gateway serving several rooms can subscribe to each of those channels.

## 5. How would you debug a missed two-second target?

Measure time spent in sender checks, broker delivery, batch queues, network writes and client rendering. If the queue grows while a link stays full, reduce ordinary messages per viewer. If only the batch timer is slow, shorten it.

## 6. What happens when a replay worker crashes?

A durable stream lets it resume from its last saved position. Reprocessing the same ID must leave one stored message. With transient pub/sub alone, events published during the outage may be lost.

## 7. When would slow mode help?

It helps when individual senders post faster than the cooldown allows. In the exercise, 60,000 people share 600 messages/s. At an even rate of one message per 100 seconds, a 30-second cooldown changes nothing.

## 8. What happens if a moderator sends a message during sampling?

Keep it for each viewer alongside the streamer's and that viewer's own messages. Deduplicate by message ID. A surge of priority messages can exceed the ordinary sampling budget, so track that load separately.

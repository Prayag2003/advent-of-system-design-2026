# Multi-region failover · Interview questions

[Design notes](01_README.md) · [Worked answers](03_solution.md)

## 1. How do RPO and RTO differ?

**RPO** limits how far back the recovered data can be. **RTO** limits how long the service can take to recover. Measure the actual recovery point and time during a drill and compare them with each objective.

## 2. Why does a 40-second promotion still lead to 310 seconds of modeled downtime?

The last of three 10-second health checks may arrive at 30 seconds. Add 40 seconds to promote and up to 240 seconds for an old DNS response cached just before publication. Fresh resolutions can succeed around 70 seconds under the same assumptions.

## 3. Can a DNS update prevent split brain?

DNS directs new resolutions. An old endpoint may still receive cached or existing traffic. Enforce one writer through fencing and audit that stale owners cannot commit, including during a network partition.

## 4. Does an asynchronous replica always lose exactly its measured lag?

Lag is an estimate. Some writes may already be durable in the standby even if replay is behind, or recovered logs may be available. Inspect the recoverable commit position and compare it with what the primary acknowledged.

## 5. How can EU users read their own writes without making every write wait for Europe?

Return the commit position on the write. Use the local replica when it has applied that position, and temporarily route only the affected reads to the current primary otherwise.

## 6. What keeps the two $80 withdrawals safe?

One home writer approves each account's writes. It performs the balance check and debit atomically. After the first withdrawal the remaining $20 cannot cover the second. A disconnected non-owner refuses or defers the withdrawal.

## 7. When would you require synchronous cross-region writes?

Consider them if critical acknowledgments must survive regional loss and the product can accept the inter-region latency and reduced write availability during a partition. Required remote acknowledgments put the roughly 80 ms round trip on the critical path.

## 8. What happens when the original region comes back?

Keep the promoted region as the writer. Reconcile ambiguous operations, rebuild a replica from its data, and verify it catches up before a planned ownership switch.

## 9. What do you test besides the database promotion?

Check ingress routing, app readiness, credentials, queues, regional quotas, external dependencies, DNS behavior, idempotent retries, and stale-writer rejection. Measure recovery from a real client’s perspective.

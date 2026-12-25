# Day 25 · Interview questions

[Design notes](01_README.md) · [Worked answers](03_solution.md)

1. **How do you make a postmortem blameless?** Document what the on-call engineer saw, which safeguards were available, and how the action became possible. Assign an owner and a test to each proposed change.
2. **How would you catch a silent backup failure?** Check the age of the newest usable backup and restore it into an isolated database. Verify expected rows and application reads. Test the alert path separately.
3. **Where should a capacity floor live?** In the tool executing the change. Recheck remaining capacity at execution time and account for concurrent removals. A reviewer may be looking at an outdated count.
4. **Can 1% be too large?** Yes. Here it is 40,000 machines. Choose a smaller group if that many devices would overwhelm repair staff. Include representative versions, hardware, and workloads.
5. **What if a canary crashes before it can report an error?** Compare expected heartbeats with actual reports and monitor from outside the agent. Missing devices block promotion.
6. **What does a separate recovery path need?** Independent connectivity, authentication, operator tools, and rehearsed procedures. Test them while the normal network and DNS are unavailable.
7. **Why can rollback increase damage?** The older version may interpret a new message differently. Test both versions against live message formats and disable the unsafe behavior before switching.
8. **What comes first during an outage?** Stop the ongoing harm, watch the customer-facing indicators, then deploy the permanent fix and review the cause. Where the cause remains uncertain, use the safest reversible mitigation.
9. **How do a canary and cells work together?** Try a change on a limited group. Keep cells isolated so a local failure stays local. Shared infrastructure and a global push can defeat that separation.
10. **When should releases slow down?** When the error budget is exhausted, follow the agreed policy. A team can reserve exceptions for urgent fixes and focus the rest of its work on reliability.

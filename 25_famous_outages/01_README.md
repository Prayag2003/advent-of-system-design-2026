# Day 25 · Seven famous outages

[Interview questions](02_INTERVIEW_QA.md) · [Worked answers](03_solution.md) · [Watch the 2:55 lesson](media/Day25-Famous-Outages.mp4) · [Narration and editable project](video-projects/outages/README.md)

## 1. Problem

You manage an agent installed on **4,000,000 machines**. A change crashes each updated machine within minutes. How do you find out before the whole fleet gets it?

The **blast radius** is the part of the system that a failure can affect. Count affected machines, users, requests, or regions. A **blameless postmortem** reconstructs what happened, identifies which safeguards failed, and gives someone responsibility for testing a fix. The useful question is what made the mistake possible under the conditions people actually faced. [Google SRE on postmortems](https://sre.google/sre-book/postmortem-culture/)

## 2. Requirements

### Functional

- Treat code, configuration, and agent content as changes with a version and a deployment plan.
- Start with a representative group. Compare it with machines running the previous version before promoting the change.
- Pause automatically on a crash spike, missing health reports, or an unsafe capacity change. Keep an independent way to stop the feature and reach the machines.
- Practice restoring backups, check rollback compatibility, and record the timeline and results of every incident.

### Non-functional

- Limit the first stage to **1%** of the fleet and observe it for **1 hour** before considering promotion.
- Keep a failed change from spreading between independent cells. Test shared dependencies such as identity, deployment tools, and routing.
- Measure customer-visible errors and recovery time. Declare a reliability target and an error-budget policy before the rollout.

## 3. Back of the envelope

**Given:** **4,000,000 machines**, **1%** in the first stage, **1 hour** between stages. Assume every updated machine crashes within minutes and the rollout stops before stage two.

| Quantity | Calculation | Result |
| --- | --- | --- |
| First stage | 4,000,000 × 0.01 | **40,000 machines** |
| Still on the previous version | 4,000,000 − 40,000 | **3,960,000 machines** |
| Exposure compared with a full release | 4,000,000 ÷ 40,000 | **100× smaller** |

This is a hypothetical fleet. Microsoft estimated the real CrowdStrike incident affected **8.5 million Windows devices**. The two numbers describe different populations. [Microsoft's estimate](https://blogs.microsoft.com/blog/2024/07/20/helping-our-customers-through-the-crowdstrike-outage/)

## 4. High-level design

```mermaid
flowchart LR
    Change[Versioned change] --> Check[Capacity and compatibility checks]
    Check --> Controller[Rollout controller]
    Controller --> Canary[First 1%]
    Canary --> Health[Crash, heartbeat and error monitoring]
    Control[Previous version] --> Health
    Health --> Gate{One hour and healthy?}
    Gate -->|Yes| Next[Next group]
    Next --> Health
    Gate -->|Failure or missing evidence| Stop[Pause rollout]
    Stop --> Recovery[Disable feature or repair]
    Access[Independent operator access] --> Recovery
    Recovery --> Review[Blameless review and tested actions]
```

The controller owns the target list and stage. Monitoring compares the **canary** with the unchanged **control** group. A failed check closes the gate immediately. A successful hour permits the next stage only if enough machines reported and the agreed checks passed. [Google SRE on canary releases](https://sre.google/workbook/canarying-releases/)

## 5. API and data model

A simple rollout request names a version and an explicit first stage.

```json
{"change_id":"agent-25","version":"v2","first_stage_percent":1,"observe_seconds":3600}
```

- `POST /rollouts` validates the plan. Store the target list, version, stage, start time, and decision under one change ID.
- `GET /rollouts/agent-25` shows expected and reporting machines, crash counts, baseline errors, and the reason for the current decision.
- `POST /rollouts/agent-25/pause` prevents additional assignments. A repeated pause is safe. A feature kill switch separately disables the behavior already deployed.

Use a durable stage transition such as `OBSERVING → PAUSED` or `OBSERVING → APPROVED`. Require the expected current stage on promotion so a stale worker cannot override a pause.

## 6. Seven failure paths

![GitLab’s failed database dumps left a six-hour-old snapshot as the recovery option.](assets/restore-snapshot.jpg)

**GitLab, 2017.** A scheduled restore test would have exposed the missing dumps before the outage.

![Facebook’s backbone outage also cut access to its repair tools.](assets/recovery-network.jpg)

**Facebook, 2021.** An independent access path lets engineers reach the systems they need to repair.

| Incident | What let the damage spread | What to test |
| --- | --- | --- |
| GitLab, 2017 | A primary database was wiped. Dumps had failed and warning emails bounced. | Restore a recent copy and verify data. Alert on missing or stale backups. [GitLab](https://about.gitlab.com/blog/postmortem-of-database-outage-of-january-31/) |
| Amazon S3, 2017 | A mistyped input removed too much regional capacity. | Reject changes below a subsystem's safe minimum. Rehearse full restarts. [AWS](https://aws.amazon.com/message/41926/) |
| Cloudflare, 2019 | A firewall rule exhausted CPU across the network. | Test expensive inputs and stage the rule with automated rollback. [Cloudflare](https://blog.cloudflare.com/details-of-the-cloudflare-outage-on-july-2-2019/) |
| CrowdStrike, 2024 | Rapid Response Content triggered Windows crashes. | Stage content updates and watch missing heartbeats as well as explicit crashes. [CrowdStrike](https://www.crowdstrike.com/en-us/blog/falcon-content-update-preliminary-post-incident-report/) |
| Facebook, 2021 | The backbone failure also removed normal access and broke internal tools. | Rehearse recovery through a separate network with independent access. [Meta Engineering](https://engineering.fb.com/2021/10/05/networking-traffic/outage-details/) |
| Knight Capital, 2012 | A reused flag triggered dormant code. Removing the new version from seven servers widened the failure. | Test old readers with new messages and independently stop order flow. [SEC order, paragraphs 15–18 and 24](https://www.sec.gov/files/litigation/admin/2013/34-70694.pdf) |
| Fastly, 2021 | A valid customer setting exposed an earlier software bug. | Disable the trigger, confirm recovery, deploy the fix, and review the incident. [Fastly](https://www.fastly.com/blog/summary-of-june-8-outage) |

A **cell** is an independent copy serving a subset of customers. A shared dependency can still connect their failures. An **error budget** is the amount of failure a service objective allows over a measured window. For a 99.9% successful-request target, the budget is 0.1% failed requests. When it runs out, apply the team's release policy and prioritize reliability. [Google SRE on error-budget policy](https://sre.google/workbook/error-budget-policy/)

**Review exercise.** A canary disappears from monitoring. Treat missing evidence as a reason to pause. Check whether telemetry failed or the machines crashed. An hour of silence cannot prove health. If the new version emitted incompatible messages, stop the producer before bringing back an old reader.

# Day 25 · Worked answers

[Design notes](01_README.md) · [Interview questions](02_INTERVIEW_QA.md)

## Q1 · GitLab — D

**Restore a backup on a schedule and verify the data.** A failed restore reveals a missing export even when warning emails bounce. GitLab recovered from a manual snapshot roughly six hours old and lost subsequent database changes. Running the same broken job more often or copying its missing output would not help. [GitLab's postmortem](https://about.gitlab.com/blog/postmortem-of-database-outage-of-january-31/)

## Q2 · Amazon S3 — A

**Enforce minimum capacity inside the tool.** A mistyped input removed more servers than intended in US-EAST-1. S3's index and placement subsystems needed a full restart. AWS slowed removals and added a minimum-capacity guard. Night scheduling and extra readers leave the dangerous command executable. [AWS incident report](https://aws.amazon.com/message/41926/)

## Q3 · Cloudflare — B

**Use quick stages and automatic rollback on CPU spikes.** A firewall rule's regular expression caused excessive backtracking and consumed CPU across the network. Errors lasted around 27 minutes. A small, representative first stage checks real traffic while a weekly release would delay urgent protection. Extra CPU or review alone leaves the same exposure to a global push. [Cloudflare's report](https://blog.cloudflare.com/details-of-the-cloudflare-outage-on-july-2-2019/)

## Q4 · CrowdStrike — 40,000 machines

**4,000,000 × 1% = 40,000.** The machines crash within minutes, the next stage waits one hour, and the team stops. The remaining **3,960,000** machines keep the old version. This example assumes all updated devices crash. Microsoft estimated **8.5 million affected devices** in the real incident. CrowdStrike proposed a staged deployment starting with a canary. [Microsoft](https://blogs.microsoft.com/blog/2024/07/20/helping-our-customers-through-the-crowdstrike-outage/) · [CrowdStrike](https://www.crowdstrike.com/en-us/blog/falcon-content-update-preliminary-post-incident-report/)

## Q5 · Facebook — D

**Keep independent recovery access.** A maintenance command disconnected the backbone. DNS servers withdrew their routes because they could no longer reach the data centers. A cached address could not restore connectivity. Normal access and internal tools also failed. Rehearse a separate network, logins and tools, then restore traffic gradually. [Meta Engineering](https://engineering.fb.com/2021/10/05/networking-traffic/outage-details/)

## Q6 · Knight Capital — A

**All eight servers could now execute the old behavior.** Seven servers received new code. One still interpreted the reused flag as a command to run the defective Power Peg function. The rollback removed the new code from the other seven while incoming orders still carried that flag. The wider failure illustrates the need for compatibility checks, version verification, and a way to stop trading immediately. The SEC reported a **$460 million loss** after roughly **45 minutes** of erroneous trading. [SEC announcement](https://www.sec.gov/newsroom/press-releases/2013-222) · [SEC order, paragraphs 15–18 and 24](https://www.sec.gov/files/litigation/admin/2013/34-70694.pdf)

## Q7 · Fastly — 1 → 2 → 3 → 4 → 5

1. Monitoring detects the errors and pages an engineer.
2. Disable the setting that triggers the bug.
3. Verify the network is recovering.
4. Roll out a permanent fix.
5. Write a blameless review with owners and action items.

The valid change triggered an existing bug. **85%** of the network returned errors. Detection took under a minute and **95%** of the network was operating normally within **49 minutes**. The permanent fix began rolling out later that day. [Fastly's incident summary](https://www.fastly.com/blog/summary-of-june-8-outage)

## Q8 · Matching

| Part | Job |
| --- | --- |
| P1 · Canary | Give a small group the change first and compare its health with the old version. |
| P2 · Kill switch | Disable a feature quickly without deploying again. |
| P3 · Cells | Isolate independent copies so a local failure reaches only a subset of customers. |
| P4 · Error budget | Track the failure allowed by a reliability target and slow risky changes when that allowance runs out. |

[Google SRE on canaries](https://sre.google/workbook/canarying-releases/) · [Error-budget policy](https://sre.google/workbook/error-budget-policy/) · [Further reading on postmortems](https://www.devmaxx.dev/articles/postmortems)

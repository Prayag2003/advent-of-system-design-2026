# Advent of System Design 2026

Concise, interview-ready notes for each Advent of System Design problem. Each day turns the prompt into requirements, sizing, design choices, trade-offs, and diagrams you can use to explain the system aloud. This repository is the canonical home for episode context, source recordings, editable video projects, exports, thumbnails, and reusable workflows.

## Contents

| Day | Problem | 1. README | 2. Q&A | 3. Solution |
| --- | --- | --- | --- | --- |
| 1 | URL Shortener | [Design notes](01_url_shortener/01_README.md) | [Interview questions](01_url_shortener/02_INTERVIEW_QA.md) | [Core prompt answers](01_url_shortener/03_solution.md) |
| 2 | Rate Limiter | [Design notes](02_rate_limiter/01_README.md) | [Interview questions](02_rate_limiter/02_INTERVIEW_QA.md) | [Challenge solution](02_rate_limiter/03_solution.md) |
| 3 | Caching: writes, eviction, hot keys, freshness, and layers | [Design notes](03_caching/01_README.md) | [Interview questions](03_caching/02_INTERVIEW_QA.md) | [Challenge solution](03_caching/03_solution.md) |
| 4 | Pastebin: object storage, CDN caching, and revocation | [Design notes](04_pastebin/01_README.md) | [Interview questions](04_pastebin/02_INTERVIEW_QA.md) | [Design decisions](04_pastebin/03_solution.md) |
| 5 | RSA and Diffie–Hellman key exchange | [Math notes](05_rsa/01_README.md) | [Practice](05_rsa/01_README.md#6-practice) | [Worked RSA example](05_rsa/01_README.md#4-worked-rsa-example) |
| 6 | Home feed: fan-out, celebrity accounts, feed sizing, and cursor pagination | [Design notes](06_news_feed/01_README.md) · [Covers](06_news_feed/01_README.md#covers) | [Interview questions](06_news_feed/02_INTERVIEW_QA.md) | [Core answers](06_news_feed/03_solution.md) |
| 7 | Chat app: WebSockets, receipts, offline sync, presence, and routing | [Design notes](07_chat_app/01_README.md) | [Interview questions](07_chat_app/02_INTERVIEW_QA.md) | [Core answers](07_chat_app/03_solution.md) |
| 8 | Notifications: Observer pattern, APNs and FCM, SQS visibility and ACK, deduplication, and delivery policy | [Design notes](08_push_notifications/01_README.md) · [Roadmap](08_push_notifications/roadmap/index.html) | [Interview questions](08_push_notifications/02_INTERVIEW_QA.md) | [Core answers](08_push_notifications/03_solution.md) |
| 9 | Online ticket sale: waiting room, atomic holds, Redis, and payment races | [Design notes](09_ticket_sales/01_README.md) · [Roadmap](09_ticket_sales/roadmap/index.html) · [Box-office slides](09_ticket_sales/slides/index.html) | [Interview questions](09_ticket_sales/02_INTERVIEW_QA.md) | [Core answers](09_ticket_sales/03_solution.md) |

The [URL shortener checkpoint recap](05_url_shortener_recap/01_README.md) goes with the Day 1 design.

### Repository guide

| File | Purpose |
| --- | --- |
| [Day write-up guide](docs/DAY_WRITEUP_GUIDE.md) | Reusable structure, diagram conventions, and checklist for adding future days |
| [Project instructions](AGENTS.md) | Canonical repository location and organization rules for future work |
| [Reusable lesson instructions](LESSON_AUTHOR_INSTRUCTIONS.md) | Paste-ready brief for write-ups and animated lessons modeled on Day 8 |

## How to use these notes

Start with each day's design notes for the problem, requirements, estimates, HLD, and end-to-end request journeys. Use its separate numbered Q&A file for interview practice: answer each question before reading the suggested answer. Treat estimates as order-of-magnitude checks; state assumptions and recalculate if the interviewer changes the inputs.

## Adding a day

Use the [day write-up guide](docs/DAY_WRITEUP_GUIDE.md) and link each new day's three writeups in the table. Store source recordings and exports under the relevant day's `media/` directory and editable projects under `video-projects/`. Git ignores these directories by default. The Day 7 and Day 9 static lessons have exceptions for the source and media they ship.

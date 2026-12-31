# Advent of System Design 2026

Concise, interview-ready notes for each Advent of System Design problem. Each day turns the prompt into requirements, sizing, design choices, trade-offs, and diagrams you can use to explain the system aloud. This repository is the canonical home for episode context, source recordings, editable video projects, exports, thumbnails, and reusable workflows.

## Contents

| Day | Problem | Design notes | Interview questions | Core answers |
| --- | --- | --- | --- | --- |
| 1 | URL Shortener | [Design notes](01_url_shortener/01_README.md) | [Interview questions](01_url_shortener/02_INTERVIEW_QA.md) | [Core prompt answers](01_url_shortener/03_solution.md) |
| 2 | Rate Limiter | [Design notes](02_rate_limiter/01_README.md) | [Interview questions](02_rate_limiter/02_INTERVIEW_QA.md) | [Challenge solution](02_rate_limiter/03_solution.md) |
| 3 | Caching: writes, eviction, hot keys, freshness, and layers | [Design notes](03_caching/01_README.md) | [Interview questions](03_caching/02_INTERVIEW_QA.md) | [Challenge solution](03_caching/03_solution.md) |
| 4 | Pastebin: object storage, CDN caching, and revocation | [Design notes](04_pastebin/01_README.md) | [Interview questions](04_pastebin/02_INTERVIEW_QA.md) | [Design decisions](04_pastebin/03_solution.md) |
| 5 | RSA and Diffie–Hellman key exchange | [Math notes](05_rsa/01_README.md) | [Practice](05_rsa/01_README.md#6-practice) | [Worked RSA example](05_rsa/01_README.md#4-worked-rsa-example) |
| 6 | Home feed: fan-out, celebrity accounts, feed sizing, and cursor pagination | [Design notes](06_news_feed/01_README.md) | [Interview questions](06_news_feed/02_INTERVIEW_QA.md) | [Core answers](06_news_feed/03_solution.md) |
| 7 | Chat app: WebSockets, receipts, offline sync, presence, and routing | [Design notes](07_chat_app/01_README.md) | [Interview questions](07_chat_app/02_INTERVIEW_QA.md) | [Core answers](07_chat_app/03_solution.md) |
| 8 | Notifications: Observer pattern, APNs and FCM, SQS visibility and ACK, deduplication, and delivery policy | [Design notes](08_push_notifications/01_README.md) | [Interview questions](08_push_notifications/02_INTERVIEW_QA.md) | [Core answers](08_push_notifications/03_solution.md) |
| 9 | Online ticket sale: waiting room, atomic holds, Redis, and payment races | [Design notes](09_ticket_sales/01_README.md) | [Interview questions](09_ticket_sales/02_INTERVIEW_QA.md) | [Core answers](09_ticket_sales/03_solution.md) |
| 10 | Search autocomplete: trie, prefix ranking, and language-aware suggestions | [Design notes](10_search_autocomplete/01_README.md) | [Interview questions](10_search_autocomplete/02_INTERVIEW_QA.md) | [Core answers](10_search_autocomplete/03_solution.md) |
| 11 | Snowflake IDs: local generation, bit allocation, and clock rollback | [Design notes](11_snowflake_ids/01_README.md) | [Interview questions](11_snowflake_ids/02_INTERVIEW_QA.md) | [Core answers](11_snowflake_ids/03_solution.md) |
| 12 | Video streaming: encoding, CDN delivery, adaptive bitrate, and resume playback | [Design notes](12_video_streaming/01_README.md) | [Interview questions](12_video_streaming/02_INTERVIEW_QA.md) | [Core answers](12_video_streaming/03_solution.md) |
| 13 | Ride sharing: geohash, H3, live driver locations, and atomic dispatch | [Design notes](13_ride_sharing/01_README.md) | [Interview questions](13_ride_sharing/02_INTERVIEW_QA.md) | [Core answers](13_ride_sharing/03_solution.md) |
| 14 | Web crawler: frontier scheduling, robots.txt, and deduplication | [Design notes](14_web_crawler/01_README.md) | [Interview questions](14_web_crawler/02_INTERVIEW_QA.md) | [Core answers](14_web_crawler/03_solution.md) |
| 15 | Payment service: idempotency, double-entry ledger, and reconciliation | [Design notes](15_payments/01_README.md) | [Interview questions](15_payments/02_INTERVIEW_QA.md) | [Core answers](15_payments/03_solution.md) |
| 16 | Metrics pipeline: durable ingestion, cardinality, and time-series rollups | [Design notes](16_metrics_pipeline/01_README.md) | [Interview questions](16_metrics_pipeline/02_INTERVIEW_QA.md) | [Core answers](16_metrics_pipeline/03_solution.md) |
| 17 | Database sharding · routing, consistent hashing, and live migration | [Design notes](17_database_sharding/01_README.md) | [Interview questions](17_database_sharding/02_INTERVIEW_QA.md) | [Core answers](17_database_sharding/03_solution.md) |
| 18 | Collaborative docs · operational transformation, offline merge, and presence | [Design notes](18_collaborative_docs/01_README.md) | [Interview questions](18_collaborative_docs/02_INTERVIEW_QA.md) | [Core answers](18_collaborative_docs/03_solution.md) |
| 19 | Redis leaderboards · rank, neighbours, time-based ties, and seasons | [Design notes](19_leaderboards/01_README.md) | [Interview questions](19_leaderboards/02_INTERVIEW_QA.md) | [Core answers](19_leaderboards/03_solution.md) |
| 20 | Multi-region failover · warm standby, DNS cache, and safe writer promotion | [Design notes](20_multi_region_failover/01_README.md) | [Interview questions](20_multi_region_failover/02_INTERVIEW_QA.md) | [Core answers](20_multi_region_failover/03_solution.md) |
| 21 | Job scheduler · leases, outbox, idempotency, and retries | [Design notes](21_job_scheduler/01_README.md) | [Interview questions](21_job_scheduler/02_INTERVIEW_QA.md) | [Core answers](21_job_scheduler/03_solution.md) |
| 22 | Dropbox-style file sync · chunking, resumable uploads, and offline conflicts | [Design notes](22_dropbox/01_README.md) | [Interview questions](22_dropbox/02_INTERVIEW_QA.md) | [Core answers](22_dropbox/03_solution.md) |
| 23 | Checkout saga · stock holds, payment retries, and compensating transactions | [Design notes](23_checkout_saga/01_README.md) | [Interview questions](23_checkout_saga/02_INTERVIEW_QA.md) | [Core answers](23_checkout_saga/03_solution.md) |
| 24 | Parcel tracking · late scans, event sourcing, and retry-safe notifications | [Design notes](24_parcel_tracking/01_README.md) | [Interview questions](24_parcel_tracking/02_INTERVIEW_QA.md) | [Core answers](24_parcel_tracking/03_solution.md) |
| 25 | Famous outages · blast radius, safe rollouts, and recovery | [Design notes](25_famous_outages/01_README.md) | [Interview questions](25_famous_outages/02_INTERVIEW_QA.md) | [Core answers](25_famous_outages/03_solution.md) |
| 26 | Hotel booking · the last room, atomic updates, and expiring holds | [Design notes](26_hotel_booking/01_README.md) | [Interview questions](26_hotel_booking/02_INTERVIEW_QA.md) | [Core answers](26_hotel_booking/03_solution.md) |
| 27 | Live chat · WebSockets, room subscriptions, fan-out, and sampling | [Design notes](27_live_chat/01_README.md) | [Interview questions](27_live_chat/02_INTERVIEW_QA.md) | [Core answers](27_live_chat/03_solution.md) |
| 28 | How GPUs run LLMs · attention, prefill, decode, KV cache, and vLLM | [Design notes](28_llm_gpu_serving/01_README.md) | [Interview questions](28_llm_gpu_serving/02_INTERVIEW_QA.md) | [Core answers](28_llm_gpu_serving/03_solution.md) |
| 29 | Stock exchange · price-time priority, matching engines, and LMAX | [Design notes](29_stock_exchange/01_README.md) | [Interview questions](29_stock_exchange/02_INTERVIEW_QA.md) | [Core answers](29_stock_exchange/03_solution.md) |
| 30 | Design review · availability, idempotency, hot shards, retries, and atomicity | [Design notes](30_design_review/01_README.md) | [Interview questions](30_design_review/02_INTERVIEW_QA.md) | [Core answers](30_design_review/03_solution.md) |
| 31 | New Year countdown · time zones, clock sync, CDN caching, and scheduled scaling | [Design notes](31_new_year_countdown/01_README.md) | [Interview questions](31_new_year_countdown/02_INTERVIEW_QA.md) | [Core answers](31_new_year_countdown/03_solution.md) |

### Repository guide

| File | Purpose |
| --- | --- |
| [Day write-up guide](.codex/instructions/DAY_WRITEUP_GUIDE.md) | Reusable structure, diagram conventions, and checklist for adding future days |
| [Project instructions](AGENTS.md) | Canonical repository location and organization rules for future work |
| [Daily authoring instructions](.codex/instructions/LESSON_AUTHOR_INSTRUCTIONS.md) | Paste-ready brief for the three daily write-ups |
| [Episode playbook](.codex/instructions/EPISODE_PLAYBOOK.md) | Roadmaps, slides, recordings, and publishing assets when requested |
| [Project skills](.codex/README.md) | Motion diagrams, narrated edits, AI-assisted video creation and cursor zooms |

## How to use these notes

Start with each day's design notes for the problem, requirements, estimates, HLD, and end-to-end request journeys. Use its separate numbered Q&A file for interview practice: answer each question before reading the suggested answer. Treat estimates as order-of-magnitude checks; state assumptions and recalculate if the interviewer changes the inputs.

## Adding a day

Follow the [daily authoring instructions](.codex/instructions/LESSON_AUTHOR_INSTRUCTIONS.md) to create the three write-ups. Add one row linking to the design notes, interview questions, and core answers. Link any requested episode assets from the day's design notes.

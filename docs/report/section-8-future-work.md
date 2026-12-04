# 8. Future work

*Draft for the final report (M6_<TeamName>_Final_Report.pdf), Section 8. Compiled by José Javier Otazu from the team's implementation reports, the traceability matrix and the deployment guide. In priority order: first what closes open requirements, then what improves the product.*

| # | Work | Why | Area |
|---|---|---|---|
| 1 | **Measure Claude on the benchmarks** (NFR-751, NFR-752, NFR-753) and enable AI in production once the key's account owner completes the NFR-716 checklist | The harness and set are ready. Reading quality and wording pass rate are the only unmeasured AI requirements. | AI (José, Diushen) |
| 2 | **Real-handwriting benchmark**: 30+ consented pages from several writers, in Spanish and English, from real shops | The synthetic set uses one font and cannot show bias across writers and languages | AI |
| 3 | **Meet NFR-703 in production**: cache each day's analysis until the next confirmation, or move `bodega-api` to a plan with more CPU | The analysis p95 passes locally (k6 p95 1.07 s) but the free instance has 0.1 CPU | Analysis, DevOps (Diushen, Luis) |
| 4 | **Usability study with 5 first-time users** (NFR-733) and a 5-minute uptime monitor over demo windows (NFR-721) | The last two blocked NFRs need people and a live window, not code | QA, DevOps |
| 5 | **Owner accounts instead of one access code** | Today one shop uses one shared code. Several shops or staff members need separate logins and data. | Backend, data (Gabriel, Luis) |
| 6 | **Zero-data-retention agreement** with the AI provider | Closes the one gap in NFR-716: policy-flagged inputs can be kept up to 2 years | AI, privacy |
| 7 | **Learn from corrections**: record which extracted values the owner changed, and use them to tune the prompt and confidence thresholds | The best real-world accuracy signal is already being produced by owners | AI, data |
| 8 | **Stock tracking**: let the owner enter stock counts so advice can say how much to order, not only how much sold | Guidance is planning advice from sales only; it cannot know what is on the shelf | Analysis |
| 9 | **Several workers safely**: move the access-code lockout counter and startup migration lock into the database | Needed before running more than one backend process | Backend, DevOps |
| 10 | **Physical device testing** on Android 10+ and iOS 16+ phones, and branded desktop browsers (NFR-761) | Only emulation and engine builds were tested | QA |
| 11 | **Offline capture**: queue photos on the phone when there is no signal and send them later | Small shops often have poor mobile data | Frontend |
| 12 | **Per-module coverage gate** (`--per-module`, `--per-file`) once every module reaches 70% branch coverage on its own | Today the 70% gate applies to the core modules together | QA |

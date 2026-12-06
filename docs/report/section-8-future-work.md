# 8. Future work

*Draft for the final report (M6_<TeamName>_Final_Report.pdf), Section 8. Compiled by José Javier Otazu from the team's implementation reports, the traceability matrix and the deployment guide. In priority order: first what closes open requirements, then what improves the product.*

| # | Work | Why | Area |
|---|---|---|---|
| 1 | **Raise the guidance pass rate above the 80% minimum** (NFR-753): tune the wording prompt for items with no trend yet and for long item lists | Claude's wording met the target exactly (16 of 20); every miss was a grounding rejection in those two cases | AI, guidance (Diushen, José) |
| 2 | **Real-handwriting benchmark**: 30+ consented pages from several writers, in Spanish and English, from real shops | The synthetic set uses one font and cannot show bias across writers and languages | AI |
| 3 | **Meet NFR-703 in production**: cache each day's analysis until the next confirmation, or move `bodega-api` to a plan with more CPU | The analysis p95 passes on a 16-CPU machine (k6 p95 1.07 s) but fails on a 4-CPU laptop (3.87–4.49 s), and the free instance has 0.1 CPU | Analysis, DevOps (Diushen, Luis) |
| 4 | **Timed usability session with 5 first-time users** (NFR-733; protocol in testing.md §5.5) and 5-minute availability checks over each scheduled demo window (NFR-721) | Both need people or a live window, not code. The untimed acceptance testing already passed | QA, DevOps |
| 5 | **Owner accounts instead of one access code** | Today one shop uses one shared code. Several shops or staff members need separate logins and data. | Backend, data (Gabriel, Luis) |
| 6 | **Zero-data-retention agreement** with the AI provider | Closes the one gap in NFR-716: policy-flagged inputs can be kept up to 2 years | AI, privacy |
| 7 | **Learn from corrections**: record which extracted values the owner changed, and use them to tune the prompt and confidence thresholds | The best real-world accuracy signal is already being produced by owners | AI, data |
| 8 | **Stock tracking**: let the owner enter stock counts so advice can say how much to order, not only how much sold | Guidance is planning advice from sales only; it cannot know what is on the shelf | Analysis |
| 9 | **Several workers safely**: move the access-code lockout counter and startup migration lock into the database | Needed before running more than one backend process | Backend, DevOps |
| 10 | **Physical device testing** on Android 10+ and iOS 16+ phones, plus Firefox, Safari and the previous major versions on desktop (NFR-761; checklist in testing.md §6) | Branded Chrome and Edge 158 pass automatically. Phones were tested only by emulation, plus one manual sign-in on a phone | QA |
| 11 | **Offline capture**: queue photos on the phone when there is no signal and send them later | Small shops often have poor mobile data | Frontend |
| 12 | **Per-module coverage gate** (`--per-module`, `--per-file`) once every module reaches 70% branch coverage on its own | Today the 70% gate applies to the core modules together | QA |

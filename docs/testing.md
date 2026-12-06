# Testing document

**Applies to:** the final system, `main` as of 2026-12-04. **Owners:** the whole team; each member tested their own area (see the implementation reports).

This document gives the test strategy and tools, how to run each kind of test, the latest results, the acceptance testing with people outside the team, and the final traceability matrix.

## 1. Strategy

Each layer catches a different kind of failure. Every layer below the line runs automatically on every pull request and must pass before anything merges to `main`.

| Layer | What it proves | Where |
|---|---|---|
| Unit tests | Rules in isolation: masking, confidence bands, analysis formulas, grounding, readability, error envelope, access code | `backend/tests/test_*.py`, `frontend/src/**/*.test.js(x)` |
| Integration tests | API plus a real PostgreSQL 16: transactions, rollback, migrations, retention, storage client, access control on every endpoint | `test_database.py`, `test_final_contract.py`, `test_access_control.py`, `test_storage.py`, `test_models.py`, … |
| Acceptance tests | The SRS acceptance criteria AC-01 to AC-23, written as API tests, with the AI stubbed as the SRS allows | `test_acceptance.py`, `test_resilience.py`, `test_insights_api.py` |
| End-to-end, HTTP | The full stack in Docker: SPA proxy, two backends (no AI, and mock AI), PostgreSQL, MinIO; capture → review → confirm → history → analysis → guidance, and the AI-outage path | `backend/tests/smoke_http.py` (CI job "HTTP Smoke Test") |
| Production images | The exact images that are deployed start, migrate, and serve | CI job "Production Images" |
| *(below: run on demand or after deploy)* | | |
| End-to-end, browser | The core journeys in real browser engines, layout and accessibility | `scripts/browser_engines.mjs`, `browser_a11y.mjs`, `docs/manual-tests.md` |
| Non-functional measurements | Timings with 50 trials and the 95th percentile (SRS §5), restarts, security scans | `scripts/prodcheck.py`, `nfr703_load.k6.js`, `browser_nfr.mjs`, `nfr725_restart_trial.py` |
| AI evaluation | Extraction precision, unreadable detection, grounding and displayable rate | `backend/benchmarks/`, [ai-feature.md](ai-feature.md) §6 |
| Post-deploy smoke | The live app after every deploy, and hourly | `scripts/deploy_smoke.py` ([deployment.md](deployment.md) §3) |
| Acceptance by users | People outside the team complete the main scenarios on the live app | §5 below |

**Testing rule for new features (Milestones 5–6):**
- every feature has unit tests;
- it gets an integration test if it touches the API or the database;
- it gets an end-to-end test if it changes a key journey.

§4 lists how each feature added since Milestone 4 meets the rule.

## 2. Tools

| Tool | Version | Used for |
|---|---|---|
| pytest, pytest-cov, coverage | 9.2.0, 7.1.0, 7.17.5 | backend unit, integration and acceptance tests; branch coverage |
| Vitest, Testing Library, @vitest/coverage-v8 | 5.0.5 (coverage) | frontend component tests; branch coverage |
| Docker Compose (`compose.test.yml`) | Docker 29 | disposable PostgreSQL 16 and MinIO for tests; the HTTP smoke stack |
| Playwright | 1.49.1 | browser journeys (Chromium, Firefox, WebKit), timings, accessibility with axe-core 4.10.1 |
| k6 | 0.54.0 | API load test for NFR-703 |
| Ruff, Pyright, ESLint | 0.17.4, 1.1.414 | lint and type checks |
| Gitleaks | 8.21.2 | secret scan of the Git history and the browser bundle |
| GitHub Actions | — | runs everything above on every pull request and push |

## 3. How to run each kind of test

Everything needs Docker Desktop and runs from the repository root.

| Kind | Command |
|---|---|
| **All automated tests, as CI runs them** | `.\scripts\test-all.ps1` (Windows) or `pwsh ./scripts/test-all.ps1` |
| Backend tests and branch coverage gate | `docker compose -f compose.test.yml run --build --rm backend-tests` |
| Frontend lint, tests, coverage gate and build | `docker compose -f compose.test.yml run --build --rm frontend-checks` |
| HTTP end-to-end smoke test | `docker compose -f compose.test.yml --profile smoke up -d --build --wait backend-smoke backend-smoke-ai frontend-smoke`, then `docker compose -f compose.test.yml --profile smoke run --rm --build http-smoke` |
| Production-topology checks and NFR-701/703 | `docker compose -f compose.prodcheck.yml up -d --build --wait`, then `python scripts/prodcheck.py` |
| NFR-703 load test | `scripts/nfr703_load.k6.js` with `grafana/k6:0.54.0` against the prodcheck stack (see the file header) |
| Browser timings (NFR-702/704/705) | `node scripts/browser_nfr.mjs` against the prodcheck stack |
| Browser engines and accessibility | `node scripts/browser_engines.mjs`, `node scripts/browser_a11y.mjs` |
| Restart trial (NFR-725) | `python scripts/nfr725_restart_trial.py` |
| AI benchmarks | `cd backend && python -m benchmarks.synthetic_set /tmp/bench && python -m benchmarks.extraction_benchmark /tmp/bench --provider claude` ([ai-feature.md](ai-feature.md) §6) |
| Live smoke test | `python scripts/deploy_smoke.py --api https://bodega-api-immu.onrender.com --web https://bodega-web-7r8o.onrender.com` |
| Availability during a demo window (NFR-721) | `python scripts/availability_check.py --api … --web … --minutes 60 --out docs/verification/availability-<date>.txt` |
| Branded Chrome and Edge (NFR-761) | `CHANNELS=chrome,msedge node scripts/browser_engines.mjs` with Playwright 1.65.2 on the host, against `compose.prodcheck.yml` (see the file header) |
| Manual browser checklist | [manual-tests.md](manual-tests.md), MT-01 to MT-07 |

## 4. Latest results

**Automated suite.** CI on 2026-12-04, PR #18, the commit that fixes `main`:

| Suite | Result | Branch coverage (gate: 70% on core modules) |
|---|---|---|
| Backend (pytest, real PostgreSQL) | **849 passed**, 2 skipped, 0 failed | **96.1%** (511/532 branches); statements 98.3% |
| Frontend (Vitest) | **165 passed** in 12 files | **92.2%** (642/696 branches); statements 95.6% |
| HTTP end-to-end smoke | pass | — |
| Lint, types, Mermaid, secret scan | pass: Ruff, Pyright, ESLint, 11 diagrams, Gitleaks 0 leaks | — |
| Production images | pass: both images start, migrate, and answer health, version and auth checks | — |

**Live system.**
- **Smoke test:** the post-deploy smoke test passes 12/12 on <https://bodega-web-7r8o.onrender.com>. It last ran on 2026-12-06 01:04 UTC, read-only, with both services on commit 0b2f4bf.
- **Last deploy:** 2026-12-05, run 47573766488, smoke test passed.
- **Failed deploys:** the deploy of 251a30f failed twice before it succeeded on the third attempt.
- **Hourly uptime check:** GitHub ran it 6 times against the live app between 2026-12-03 and 2026-12-05, not hourly. 5 runs passed. The run at 2026-12-05 02:30 UTC failed during the second failed deploy, and its log is not public.
- **Details:** [`verification/final-nfr-verification-2026-12-05.txt`](verification/final-nfr-verification-2026-12-05.txt).

**Non-functional measurements.** 50 trials each, 95th percentile; logs in [`verification/`](verification/):

| Requirement | Result | Limit |
|---|---|---|
| NFR-701 validation response | p95 0.051 s | ≤ 2.0 s |
| NFR-702 draft display after the AI answers | p95 0.087 s | ≤ 8.0 s |
| NFR-703 analysis refresh, 5,000 records, 10 sessions | 16-CPU host (2026-11-30): API p95 1.07 s (k6), refresh-to-display p95 1.42 s on 4G with 4× CPU throttle. 4-CPU laptop (2026-12-05): API p95 3.87 s and 4.49 s (k6), **fails**. Not measured on Render | ≤ 3.0 s |
| NFR-704 dashboard render, 5,000 records, 4G | p95 2.881 s | ≤ 3.0 s |
| NFR-705 progress indicator / guidance outcome | p95 0.474 s / 1.662 s | ≤ 1.0 s / 16 s |
| NFR-714 malicious and invalid inputs | 30/30 rejected server-side | 100% |
| NFR-717 masking | 50/50 cases | 100% |
| NFR-725 restarts during confirmation | 10/10, 0 lost, 0 partial | 10/10 |
| NFR-732 layout and accessibility | 0 axe WCAG 2.1 AA violations at 360–1920 px | 0 |

**Security.**
- Every endpoint refuses a missing or wrong access code (`test_access_control.py`).
- The lockout cannot be bypassed with a spoofed `X-Forwarded-For` (`test_security.py`).
- Gitleaks finds 0 secrets in the Git history and in the browser bundle.
- HTTPS redirect and HSTS are checked live on every deploy.

**AI evaluation.**
- **Harness:** the harness, privacy steps and failure paths pass with the mock provider. 10/10 contacts were masked and 53/53 sales lines left intact.
- **Real Claude, 2026-12-05:** 293/293 HIGH fields correct (NFR-751), 10/10 unreadable photos rejected (NFR-752), 16/20 guidance histories displayable with 0 ungrounded in two runs (NFR-753), and `live_ai_check.py` PASS. See [ai-feature.md](ai-feature.md) §6.

### Features added since Milestone 4 and their tests

| Feature | Unit | Integration | End-to-end |
|---|---|---|---|
| Synthetic demo dataset and reset (`seed`) | `test_demo_data.py` | `test_demo_data.py` (real database) | not a user journey |
| Optional database connection pool (`DB_POOL_SIZE`) | `test_database_pool.py` | `test_database_pool.py` | not a user journey |
| Batched analysis snapshots (NFR-703) | `test_analysis_math.py` | `test_insights_api.py` | HTTP smoke (analysis, guidance) |
| Dashboard builds exact-values tables on opening | `ResultsDashboard.test.jsx` | — (frontend only) | `browser_nfr.mjs` |
| Pending drafts and review page states | `DraftPages.test.jsx` | `test_final_contract.py` | HTTP smoke |
| Claude extraction adapter and benchmarks | `test_vision_adapter.py`, `test_benchmark_harness.py`, `test_guidance_benchmark.py` | `test_vision_output_to_guidance.py` | HTTP smoke (mock provider) |
| `GET /version` and the image deploy pipeline | `test_security.py` | Production Images job | `deploy_smoke.py` on the live app |

## 5. Acceptance testing with people outside the team

**Status: done with five participants outside the team; the timed NFR-733 criterion is still unverified.**

The Milestone 6 brief requires at least 3 people outside the team to complete the main scenarios on the live app. Five took part. NFR-733 is a separate, timed usability requirement; §5.5 explains why these sessions do not verify it.

### 5.1 Method

Five real participants who are not members of the Bodega development team tested the deployed web application. They were non-technical users, so their sessions are a useful check of whether the app is approachable for its intended audience. They used different computers and web browsers (§5.2).

- **Sign-in:** every participant signed in with the same authorized owner access code. The code is not recorded here.
- **Scenarios:** participants worked through the scenarios T1–T5 below. These cover sign-in, sales capture, human review and confirmation, manual entry, sales history, the results dashboard, and deleting the data.
- **Capture method:** three participants captured sales from text and two from a photograph.
- **Outcome:** every participant completed their capture, reviewed the draft, and confirmed it through the human-in-the-loop review. Participants could open their sales history and completed the remaining scenarios.
- **Errors:** no functional errors occurred. Participants reported some minor friction with sign-in and with how sales data processing felt (§5.6).
- **Timing:** completion times were not recorded.

**Session protocol** (about 15 minutes per person; also the protocol for the timed follow-up in §5.5):
1. Give the participant the live URL and the access code, and a phone or laptop. Do not explain the app beforehand.
2. Read each task aloud and do not help. Note the time, whether they succeeded against the acceptance criterion, and any problem they hit.
3. Before the first session, open **Analysis** once so the free-plan services are awake. Before each new participant, use the delete-all action (task 5) or a fresh data set.

**Scenarios** (unchanged from the test plan):

| # | Task (read to the participant) | Succeeds when (acceptance criterion) |
|---|---|---|
| T1 | "Sign in with this code." | Reaches the Capture page (AC for NFR-718) |
| T2 | "Record today's sales from this text: 5 lines given on a card. Check any highlighted value and save." | 5 rows confirmed; appears in History; done within 5 minutes† (NFR-733, AC-03, AC-05) |
| T3 | "Record yesterday's sales by typing them yourself: Bread 4 at 1.50, Milk 2 at 2.25." | Saved through **Enter manually** with the right date (AC-18) |
| T4 | "Find out how much bread you should stock for the next week." | Reads Bread's suggested stock on Analysis; uses the provided 14-day history (AC-07, FR-406) |
| T5 | "Delete all your sales data." | Types DELETE and sees the number of deleted records (AC-21) |

† **Correction (2026-12-05).** T2's 5-minute limit does not match NFR-733, which allows 3 minutes. The table is kept as it was used in the sessions. No times were recorded, so neither limit was applied to any result in §5.2–§5.3. Any timed session meant to verify NFR-733 uses **3 minutes** (§5.5).

### 5.2 Participants and results per task

Participants are identified as P1–P5 only. No names or other personal details are recorded.

| Participant | Device | Browser | T1 | T2* | T3 | T4 | T5 |
|---|---|---|---|---|---|---|---|
| P1 | Lenovo ThinkPad | Brave | Pass | Functional pass | Pass | Pass | Pass |
| P2 | Mac | Safari | Pass | Functional pass | Pass | Pass | Pass |
| P3 | Alienware | Chrome | Pass | Functional pass | Pass | Pass | Pass |
| P4 | HP | Chrome | Pass | Functional pass | Pass | Pass | Pass |
| P5 | Lenovo ThinkPad | Chrome | Pass | Functional pass | Pass | Pass | Pass |

\* **T2 was assessed as a functional capture, not against its full criterion.**
- **Text and photo capture:** T2 is written as a text task. Three participants did it with text and two captured sales from a photograph instead. The results do not record which participants used which method.
- **What all five achieved:** every participant completed their capture workflow, checked the draft and confirmed it.
- **What was not measured:** T2's criterion includes "done within 5 minutes", and completion times were not recorded. So T2 is reported as a functional pass, not as a pass against its full acceptance criterion.

### 5.3 Aggregate results

| Metric | Actual result |
|---|---|
| External participants | 5 |
| Minimum required external participants | 3 |
| Successful authentication (T1) | 5/5 (100%) |
| Text-based sales capture | 3/3 (100%) |
| Image-based sales capture | 2/2 (100%) |
| Combined sales capture success (T2, functional) | 5/5 (100%) |
| Successful human review and confirmation | 5/5 (100%) |
| Successful T3 completion | 5/5 (100%) |
| Successful T4 completion | 5/5 (100%) |
| Successful T5 completion | 5/5 (100%) |
| Functional errors encountered | 0 |
| Average user satisfaction | 4.4/5 (88% of the maximum score) |

**Functional results and formal criteria are reported separately.** The interactive results tracker used during the sessions reported:
- independent passes: 20/25;
- timed text capture success: 0/5 recorded;
- NFR-733: pending.

The tracker counted T2 as a formal pass only when a completion time was entered. No times were entered, so the five T2 outcomes stayed uncounted. They were not failures: all five captures succeeded functionally.

The results are therefore:
- **T1, T3, T4 and T5:** 20 of 20 outcomes succeeded against their acceptance criteria.
- **T2:** 5 of 5 captures succeeded functionally. The timed part of T2's criterion was not measured.

Not all 25 task criteria are formally verified: the five T2 time limits remain unmeasured.

### 5.4 User satisfaction

Each participant rated overall satisfaction and usability on a five-point scale. The results do not record which participant gave which rating.

| Rating | Number of participants | Percentage |
|---|---:|---:|
| 5/5 | 2 | 40% |
| 4/5 | 3 | 60% |
| 3/5 | 0 | 0% |
| 2/5 | 0 | 0% |
| 1/5 | 0 | 0% |

Average: (3 × 4 + 2 × 5) / 5 = **4.4/5**, 88% of the maximum score. Every participant rated the app at least 4 out of 5. This shows positive overall usability and satisfaction among these participants. With five people, the sample is too small to generalize.

### 5.5 NFR-733 evaluation

NFR-733 ([requirements.md](requirements.md)): "In a usability test with 5 participants who have not used the system before, at least 4 shall complete the task 'submit a 5-row text sales log, verify one highlighted value, and confirm the draft' without assistance in 3 minutes or less."

| NFR-733 condition | Evidence from these sessions |
|---|---|
| 5 participants who have not used the system before | 5 participants outside the team took part; whether each was a first-time user is not recorded |
| The 5-row text sales log task | 3 participants did text capture; 2 captured from a photograph |
| Completed without assistance | All five completed their capture; the tracker's independent-pass count did not include T2 (§5.3) |
| In 3 minutes or less, by at least 4 of 5 | Completion times were not recorded |

**Status: Partly delivered; the timed criterion is not verified.**
- **Demonstrated:** sales capture works for real users. All five captured, reviewed and confirmed their sales without functional errors.
- **Met:** the Milestone 6 requirement for at least 3 external participants.
- **Not verified:** the specific timed usability threshold.
- **No times can be recovered.** The tracker recorded none. Backend request durations measure only server processing, not a person reading, typing, checking and confirming, so they are not task times. Whether each participant was a first-time user, and whether anyone was helped, was not recorded per participant. None of this is reconstructed.

**Two different time limits.** NFR-733 sets 3 minutes; T2 in the scenario table allows 5 minutes (see the correction under the table). The follow-up must use 3 minutes to verify NFR-733.

**Protocol for the timed follow-up (closes NFR-733):**
1. **Participants:** 5 people who have never used Bodega. They must not be the five above or team members. Record only P6–P10 and "first-time user: yes".
2. **Setup:** wake the services by opening **Analysis** a minute before. Sign in on the test device yourself, so the task starts at Capture, and delete all data before each participant. Hand over a card with the same 5-line text sales log, with one value written ambiguously so that the AI is likely to highlight it. If no value is highlighted, record that, because the task then cannot be done as specified.
3. **Task, read aloud once:** "Record these sales from the text on the card, check any highlighted value, and confirm them." Do not demonstrate or explain anything.
4. **Timing:** a second team member uses a stopwatch. Start when the participant first touches the Capture page. Stop when "Sales saved." appears after confirmation.
5. **Assistance:** any hint, answer or pointing counts as assisted. Record "assisted: yes/no" and do not stop the clock.
6. **Record per participant:** time in seconds, completed yes/no, assisted yes/no, device and browser. Use no names.
7. **Pass rule:** at least 4 of 5 complete it unassisted in 180 s or less. Report the times as recorded, and save them in `docs/verification/`.

### 5.6 Participant feedback

**What worked:**
- Participants used the application successfully on different computers and browsers.
- Both text-based and image-based sales capture worked correctly.
- Sales drafts were generated, reviewed by the participants and confirmed.
- Participants could open their sales history.
- No functional errors occurred during the sessions.
- Overall satisfaction and usability ratings were positive.

**Areas for improvement** (reported across the sessions, not attributed to individual participants):
- **Sign-in with the owner access code.** Participants found the access code hard to remember and type, especially as non-technical users. They suggested replacing or supplementing it with conventional email-and-password sign-in. This is a future enhancement, not a defect: sign-in worked for all five participants, and the current access-code design meets the existing authentication requirements (NFR-718).
- **How sales data processing feels.** Both capture methods worked, but the experience did not always feel smooth. Participants suggested making processing more responsive. Possible directions are clearer loading feedback, clearer processing status indicators, and performance optimization. These are directions to investigate, not confirmed causes: no times were recorded, so no conclusion is drawn about processing speed against any requirement.

**What the team changed afterwards:** nothing in the application. Neither finding showed a functional defect, so both are recorded as future development recommendations.

### 5.7 Conclusion

The acceptance testing showed Bodega's tested core workflows working for real users on the deployed application.
- **Participation:** five external participants took part, above the minimum of three.
- **Results:** each completed their sales capture, reviewed and confirmed the draft, and completed the remaining scenarios, with no functional errors.
- **Satisfaction:** the average rating of 4.4 out of 5 shows positive overall usability.
- **Improvements identified:** easier sign-in and a smoother sales data processing experience. These are recommendations for future development; they do not show that the current implementation fails its functional requirements.

The functional acceptance testing succeeded. NFR-733's timed criterion remains unverified until a timed text-capture session is run (§5.5).

## 6. Final traceability matrix

Every requirement, including those added since Milestone 2 (FR-216, FR-405, FR-406, NFR-718), with the test that verifies it. The full wording and change history are in [requirements.md](requirements.md). Code-level evidence and measurement details are in [TRACEABILITY.md](TRACEABILITY.md).

**Not yet fully verified, and why:**

| Requirement | Reason | What closes it |
|---|---|---|
| NFR-716 | Published terms and the key owner's account checked (2026-12-05); inputs flagged by the provider's safety systems can be kept up to 2 years | A zero-data-retention agreement with the provider |
| NFR-703 | Passes on a 16-CPU host (p95 1.07 s) but fails on a 4-CPU laptop (p95 3.87–4.49 s, 2026-12-05). Not measured on Render, whose free API instance has 0.1 CPU. Measuring it there would mean writing 5,000 records into the live owner account, which needs authorization | An authorized measurement on Render or an identical isolated instance; a larger instance or per-day analysis caching if it fails (deployment.md §11) |
| NFR-721 | The hourly monitor (6 live runs, 5 passed) and a 60-minute ad-hoc window of 5-minute checks on 2026-12-06 (12/12, 100%, `verification/availability-2026-12-05-adhoc.txt`) are not scheduled windows. No scheduled demonstration or grading window has been measured | Run `availability_check.py` during each announced demo or grading window |
| NFR-723 | Fields and content tested. Render keeps logs 7 days on Hobby, 14 on Pro and 30 on Scale/Enterprise. The team's workspace plan is not recorded | The workspace owner confirms the plan, or the team approves a 30-day log stream |
| NFR-733 | Five external participants completed the capture workflow without functional errors, untimed; 3 used text and 2 used photos (§5) | A timed session: 5 first-time participants, the 5-row text task without help, at least 4 within 3 minutes (§5.5) |
| NFR-761 | Automated: branded Chrome 158 and Edge 158, plus the Chromium, Firefox and WebKit engines and mobile emulation. Manual: external participants on Safari, Chrome and Brave desktop, and sign-in on a physical phone (versions not recorded). Not tested: a second major version of each browser, branded Firefox, and the full workflow on a physical Android or iPhone | The checklist below |

**NFR-761 remaining manual checklist.** For each browser, record the exact version and run the acceptance scenarios T1–T5 (§5.1) on the live app. Every step must pass:
- [ ] Chrome on Android 10 or later, physical phone: T1–T5, including photo capture with the camera.
- [ ] Safari on iOS 16 or later, physical iPhone: T1–T5, including photo capture with the camera.
- [ ] Firefox desktop, current and previous major version.
- [ ] Safari desktop (macOS), current and previous major version.
- [ ] Chrome and Edge desktop, previous major version (157). Version 158 already passes the automated run.

**Matrix** (generated from [requirements.md](requirements.md) §3):

| ID | Status | Verified by |
|---|---|---|
| FR-101 | Delivered | test_acceptance AC-01/02, test_invalid_inputs |
| FR-102 | Delivered | test_acceptance AC-01/02, test_invalid_inputs |
| FR-103 | Delivered | test_invalid_inputs (30 cases), AC-02 |
| FR-104 | Delivered | AC-18, ManualEntry.test, HTTP smoke test |
| FR-201 | Delivered | AC-03, AC-14 (stubbed AI), test_vision_adapter; real Claude live check 2026-12-05 |
| FR-202 | Delivered | AC-03, AC-04, test_database, SalesReview.test |
| FR-203 | Delivered | AC-03, SalesReview.test |
| FR-204 | Delivered | AC-04, SalesReview.test |
| FR-205 | Delivered | AC-04 |
| FR-206 | Delivered | AC-14, AC-15 |
| FR-207 | Delivered | AC-14, AC-15 |
| FR-208 | Delivered | AC-14, AC-15 |
| FR-209 | Delivered | AC-15 |
| FR-210 | Delivered | AC-16 |
| FR-211 | Delivered | AC-17, test_resilience |
| FR-212 | Delivered | AC-19, test_masking |
| FR-213 | Delivered | test_privacy (EXIF/GPS removal) |
| FR-214 | Delivered | SalesCapture.test |
| FR-215 | Delivered | test_final_contract |
| FR-216 | Delivered | test_final_contract, App.test, HTTP smoke test |
| FR-301 | Delivered | AC-05, AC-06 |
| FR-302 | Delivered | AC-05, AC-06, NFR-725 restart trial |
| FR-303 | Delivered | AC-05, test_final_contract |
| FR-304 | Delivered | AC-21, DeleteAllData.test, SalesReview.test |
| FR-401 | Delivered | test_analysis_math, test_insights_api |
| FR-402 | Delivered | test_analysis_math |
| FR-403 | Delivered | test_analysis_math, test_insights_api |
| FR-404 | Delivered | test_insights_api |
| FR-405 | Delivered | test_analysis_math |
| FR-406 | Delivered | test_analysis_math, ResultsDashboard.test |
| FR-501 | Delivered | test_llm_provider (fake client), test_grounding; real Claude live check 2026-12-05 |
| FR-502 | Delivered | ResultsDashboard.test |
| FR-503 | Delivered | test_resilience, test_insights_api |
| FR-504 | Delivered | test_grounding |
| FR-505 | Delivered | test_resilience |
| FR-601 | Delivered | ResultsDashboard.test |
| FR-602 | Delivered | ResultsDashboard.test, AC-13 |
| NFR-701 | Delivered | prodcheck.py: p95 0.051 s |
| NFR-702 | Delivered | browser_nfr.mjs: p95 0.087 s |
| NFR-703 | Partly delivered | nfr703_load.k6.js: p95 1.07 s; nfr703_refresh_display.mjs: p95 1.42 s on the 4G profile (16-CPU host, 2026-11-30). 4-CPU laptop 2026-12-05: k6 p95 3.87 s and 4.49 s, fail. Not yet measured on Render |
| NFR-704 | Delivered | browser_nfr.mjs: p95 2.881 s |
| NFR-705 | Delivered | browser_nfr.mjs |
| NFR-711 | Delivered | deploy_smoke.py on every deploy (HTTPS redirect, HSTS) |
| NFR-712 | Delivered | Gitleaks in CI (history and bundle) |
| NFR-713 | Delivered | test_grounding, test_llm_provider |
| NFR-714 | Delivered | test_invalid_inputs: 30/30 |
| NFR-715 | Delivered | test_final_contract |
| NFR-716 | Partly delivered | privacy.md §3: published terms and account checklist checked; policy-flag exception remains |
| NFR-717 | Delivered | test_masking |
| NFR-718 | Delivered | test_security, test_access_control |
| NFR-721 | Partly delivered | scripts/availability_check.py (5-minute checks during a window); monitor.yml hourly between windows. Ad-hoc 60-minute check 2026-12-06; no scheduled window measured yet |
| NFR-722 | Delivered | test_resilience |
| NFR-723 | Partly delivered | fields and content tested (test_resilience, logging tests); Render keeps 30 days only on Scale/Enterprise workspaces, plan not verified |
| NFR-724 | Delivered | test_resilience: 20 + 20 timeouts |
| NFR-725 | Delivered | nfr725_restart_trial.py: 10/10 |
| NFR-731 | Delivered | test_readability, messages.test.js |
| NFR-732 | Delivered | browser_a11y.mjs |
| NFR-733 | Partly delivered | Acceptance testing (§5): 5/5 external participants completed capture, review and confirmation without functional errors, untimed (3 text, 2 photo). The timed criterion (at least 4 of 5 within 3 minutes on the text task) is not yet measured |
| NFR-734 | Delivered | test_readability |
| NFR-751 | Delivered | Claude benchmark 2026-12-05: 293 of 293 HIGH fields correct (ai-feature.md §6) |
| NFR-752 | Delivered | Claude benchmark 2026-12-05: 10 of 10 unreadable photos rejected |
| NFR-753 | Delivered | Claude benchmark 2026-12-05: 16 of 20 displayable (80%) in two runs, 0 ungrounded |
| NFR-761 | Partly delivered | browser_engines.mjs: branded Chrome 158 and Edge 158; Chromium, Firefox, WebKit, mobile emulation. Physical phone sign-in only (manual) |

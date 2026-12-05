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
| Manual browser checklist | [manual-tests.md](manual-tests.md), MT-01 to MT-07 |

## 4. Latest results

**Automated suite.** CI on 2026-12-04, PR #18, the commit that fixes `main`:

| Suite | Result | Branch coverage (gate: 70% on core modules) |
|---|---|---|
| Backend (pytest, real PostgreSQL) | **847 passed**, 2 skipped, 0 failed | **96.0%** (509/530 branches); statements 98.3% |
| Frontend (Vitest) | **165 passed** in 12 files | **92.2%** (642/696 branches); statements 95.6% |
| HTTP end-to-end smoke | pass | — |
| Lint, types, Mermaid, secret scan | pass: Ruff, Pyright, ESLint, 11 diagrams, Gitleaks 0 leaks | — |
| Production images | pass: both images start, migrate, and answer health, version and auth checks | — |

**Live system.** The post-deploy smoke test passes 12/12 on <https://bodega-web-7r8o.onrender.com>; the last pipeline deploy was on 2026-12-03, run 47209295753. The hourly uptime check has run green since 2026-12-03.

**Non-functional measurements.** 50 trials each, 95th percentile; logs in [`verification/`](verification/):

| Requirement | Result | Limit |
|---|---|---|
| NFR-701 validation response | p95 0.051 s | ≤ 2.0 s |
| NFR-702 draft display after the AI answers | p95 0.087 s | ≤ 8.0 s |
| NFR-703 analysis refresh, 5,000 records, 10 sessions | API p95 1.07 s (k6); refresh-to-display p95 1.42 s on 4G with 4× CPU throttle (local, 2026-11-30) | ≤ 3.0 s |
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
- **Not yet run:** the run against the real Claude models, which needs the production key. See [ai-feature.md](ai-feature.md) §6.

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

**Status: not yet done.** The Milestone 6 brief requires at least 3 people outside the team to complete the main scenarios on the live app. NFR-733 separately requires 5 first-time participants, of whom at least 4 must finish the text-capture task. The same sessions can cover both if 5 people take part.

**How to run a session (about 15 minutes per person):**
1. Give the participant the live URL and the access code, and a phone or laptop. Do not explain the app beforehand.
2. Read each task aloud and do not help. Note the time, whether they succeeded against the acceptance criterion, and any problem they hit.
3. Before the first session, open **Analysis** once so the free-plan services are awake. Before each new participant, use the delete-all action (task 5) or a fresh data set.

| # | Task (read to the participant) | Succeeds when (acceptance criterion) |
|---|---|---|
| T1 | "Sign in with this code." | Reaches the Capture page (AC for NFR-718) |
| T2 | "Record today's sales from this text: 5 lines given on a card. Check any highlighted value and save." | 5 rows confirmed; appears in History; done within 5 minutes (NFR-733, AC-03, AC-05) |
| T3 | "Record yesterday's sales by typing them yourself: Bread 4 at 1.50, Milk 2 at 2.25." | Saved through **Enter manually** with the right date (AC-18) |
| T4 | "Find out how much bread you should stock for the next week." | Reads Bread's suggested stock on Analysis; uses the provided 14-day history (AC-07, FR-406) |
| T5 | "Delete all your sales data." | Types DELETE and sees the number of deleted records (AC-21) |

**Results:** fill in one row per participant, and do not record names; use initials or P1–P5.

| Participant | Relationship to team | Device and browser | T1 | T2 (time) | T3 | T4 | T5 | Problems observed | What we changed afterwards |
|---|---|---|---|---|---|---|---|---|---|
| P1 | | | | | | | | | |
| P2 | | | | | | | | | |
| P3 | | | | | | | | | |
| P4 | | | | | | | | | |
| P5 | | | | | | | | | |

**Summary:** to be completed: how many succeeded per task, whether NFR-733 passes (4 of 5 on T2), and the changes made.

## 6. Final traceability matrix

Every requirement, including those added since Milestone 2 (FR-216, FR-405, FR-406, NFR-718), with the test that verifies it. The full wording and change history are in [requirements.md](requirements.md). Code-level evidence and measurement details are in [TRACEABILITY.md](TRACEABILITY.md).

**Not yet fully verified, and why:**

| Requirement | Reason | What closes it |
|---|---|---|
| FR-201, FR-501 | Verified with a stand-in AI only; the production key has not been added | Add `AI_API_KEY` on Render after the privacy checklist, then run the AI evaluation |
| NFR-751, NFR-752, NFR-753 | Need the real model run on the benchmark set | Same AI evaluation run ([ai-feature.md](ai-feature.md) §6) |
| NFR-716 | Published terms and the key owner's account checked (2026-12-05); inputs flagged by the provider's safety systems can be kept up to 2 years | A zero-data-retention agreement with the provider |
| NFR-703 | Passes locally with margin; not measured on the deployed system | Optional rerun against Render |
| NFR-721 | Uptime is monitored hourly; no demo window has been measured with 5-minute checks yet | Run `availability_check.py` during each demo or grading window |
| NFR-723 | Fields and content tested; 30-day log retention depends on the Render plan | Confirm Render's log retention for the plan, or ship logs elsewhere |
| NFR-733 | Needs 5 first-time participants | §5 sessions |
| NFR-761 | Engines tested (Chromium, Firefox, WebKit, mobile emulation); branded browsers and physical devices not tested | Run the core journey on a physical Android and iPhone |

**Matrix** (generated from [requirements.md](requirements.md) §3):

| ID | Status | Verified by |
|---|---|---|
| FR-101 | Delivered | test_acceptance AC-01/02, test_invalid_inputs |
| FR-102 | Delivered | test_acceptance AC-01/02, test_invalid_inputs |
| FR-103 | Delivered | test_invalid_inputs (30 cases), AC-02 |
| FR-104 | Delivered | AC-18, ManualEntry.test, HTTP smoke test |
| FR-201 | Delivered; real AI not yet evaluated | AC-03, AC-14 (stubbed AI), test_vision_adapter |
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
| FR-501 | Delivered; real AI not yet evaluated | test_llm_provider (fake client), test_grounding |
| FR-502 | Delivered | ResultsDashboard.test |
| FR-503 | Delivered | test_resilience, test_insights_api |
| FR-504 | Delivered | test_grounding |
| FR-505 | Delivered | test_resilience |
| FR-601 | Delivered | ResultsDashboard.test |
| FR-602 | Delivered | ResultsDashboard.test, AC-13 |
| NFR-701 | Delivered | prodcheck.py: p95 0.051 s |
| NFR-702 | Delivered | browser_nfr.mjs: p95 0.087 s |
| NFR-703 | Partly delivered | nfr703_load.k6.js: p95 1.07 s; nfr703_refresh_display.mjs: p95 1.42 s on the 4G profile (local, 2026-11-30). Not yet measured on Render |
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
| NFR-721 | Partly delivered | scripts/availability_check.py (5-minute checks during a window); monitor.yml hourly between windows. No window measured yet |
| NFR-722 | Delivered | test_resilience |
| NFR-723 | Partly delivered | fields and content tested (test_resilience, logging tests); 30-day retention depends on the Render plan and is not verified |
| NFR-724 | Delivered | test_resilience: 20 + 20 timeouts |
| NFR-725 | Delivered | nfr725_restart_trial.py: 10/10 |
| NFR-731 | Delivered | test_readability, messages.test.js |
| NFR-732 | Delivered | browser_a11y.mjs |
| NFR-733 | Not yet verified | needs 5 first-time participants |
| NFR-734 | Delivered | test_readability |
| NFR-751 | Not yet verified | needs the real AI run (ai-feature.md §6) |
| NFR-752 | Not yet verified | needs the real AI run |
| NFR-753 | Partly delivered | grounding enforced and tested; displayable rate needs the real AI |
| NFR-761 | Partly delivered | browser_engines.mjs: Chromium, Firefox, WebKit, mobile emulation |

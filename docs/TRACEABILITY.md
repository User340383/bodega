# Requirements traceability and verification status

**Sources**, all read in full:

| Milestone | Document |
|---|---|
| M1 | `Milestone_1_Project_Proposal_and_Opportunity_Study.docx` |
| M2 | `Milestone_2_final.docx`: SRS v2.0, baselined; 99.7% identical to the earlier SRS text. Its only requirement change: FR-211 drops the "retained input deleted within 24 hours" clause. |
| M3 | `Milestone_3_Formal_Analysis_and_Design-1.pdf` (Version 1.0, October 23, 2026). Its section 3 changes and adds requirements; those win over M2. |
| M4 | `WorkDivision.docx`: the Milestone 4 deliverables per member. With M3 it is the reference for the Milestone 4 review below. |

The original documents were read, never modified.

**Status**

| Status | Meaning |
|---|---|
| **V** | Implemented, and verified by a test or measurement run on this branch. |
| **V\*** | Implemented and verified only against a stand-in for an external service, as the SRS allows for acceptance tests. The real service was not exercised. |
| **P** | Implemented in part, or verified in part. The gap is named. |
| **B** | Blocked by something this environment cannot provide (credentials, deployment, people, real data). |

## Milestone 4 — WorkDivision deliverables (review of 2026-11-10)

References: `WorkDivision.docx` (the Milestone 4 deliverables, read in full with both tables and the
execution steps) and the final Milestone 3 (design). Milestones 1 and 2 are not references for this
section. Status letters are defined above. Decisions are in `docs/INTEGRATION_DECISIONS.md`.

### Luis Heyaime — DevOps, CI/CD, application shell

| WorkDivision deliverable | Implementation | Test evidence | Status and blockers |
|---|---|---|---|
| Scaffold `/frontend` and `/backend`; `docker-compose.yml` starts React, FastAPI and PostgreSQL with one command | `docker-compose.yml` (frontend, backend, postgres:16, minio), `backend/Dockerfile`, `frontend/Dockerfile` | `docker compose up -d --build --wait` on empty volumes: 4 services up, `/health` 200, SPA served, 401 without the access code | V |
| Manage `.env` secrets | `.env.example` lists every variable; secrets only in backend environment; startup checks | `test_security.py`; gitleaks in CI | V |
| Render deployment configuration | `render.yaml`; deploy job posts the Render hooks only after every check passes on `main` | Production images build; frontend image serves `/capture`, `config.js` and HSTS | **B** for the live deployment: needs the Render account, deploy-hook secrets and a database plan |
| GitHub Actions runs the automated suites on every pull request | `.github/workflows/ci.yml` on every PR to `main`: Backend Tests, HTTP Smoke Test, Frontend Tests, Lint and Build, Lint and Secret Scan, Production Images | PR #7 checks green before this review; all jobs' commands re-run locally (section 4) | V. The new HTTP Smoke Test job has not run on GitHub yet |
| Branch protection requiring peer reviews | Ruleset "Protect main branch" (active): pull request with 1 approving review, stale approvals dismissed, threads resolved, 3 required checks, no force push or deletion | Read with `gh api repos/User340383/bodega/rulesets/26400400` | V. Open: add the two newer jobs to the required checks (repository setting) |
| React application shell, navigation routing, global API client | `frontend/src/App.jsx`, `layout/AppLayout.jsx`, `auth/*`, `api/client.js`, pages for `/login`, `/capture`, `/review/:id`, `/drafts`, `/history`, `/analysis` | `App.test.jsx`, `api/client.test.js`; `scripts/browser_a11y.mjs` 17/17 (skip link fixed, D-37) | V |

### José Javier Otazu — AI ingestion, security QA, capture UI

| WorkDivision deliverable | Implementation | Test evidence | Status and blockers |
|---|---|---|---|
| `POST /api/v1/extract` | `main.extract`, `ingestion.InferenceService`, `vision.py` | `test_ingestion.py`, `test_acceptance.py`, smoke | V\* (mock model). **B** for real Claude: no `AI_API_KEY` |
| File validation, 10 MiB limit | Magic bytes (JPEG/PNG), 10,485,760 bytes, 40 megapixels, sale-date and text rules; 400 and nothing stored | `test_invalid_inputs.py` (30 cases), boundary test at the exact byte limit | V |
| Pillow EXIF metadata stripping | `privacy.sanitize_image`: orientation applied, pixels re-encoded as JPEG q85, long edge 2,048 px | `test_privacy.py`: EXIF/GPS absent from what is stored and sent | V |
| Regex contact masking | `privacy.mask_text` (M3 9.5 pattern, D-20, D-28), applied before storage, before the AI call and to AI output | `test_masking.py` (50+ cases), `test_integration_regressions.py` (prices of 7 digits stay intact) | V |
| 30-second timeout and retry for the VisionModel call | 30 s per attempt, one retry after 1 s for timeout/429/5xx/network/invalid schema, then `AI_UNAVAILABLE` | `test_ingestion.py`, `test_resilience.py` (20 forced timeouts) | V |
| Security QA: unit tests proving EXIF and PII are stripped before AI processing | `test_privacy.py`, `test_masking.py`, `test_ingestion.py` (model and storage receive only sanitized or masked input) | Part of the 669-test run | V |
| Capture UI: photo upload, loading state, manual-entry fallback form | `components/SalesCapture.jsx`, `ManualEntry.jsx`, `captureRules.js`, `pages/CapturePage.jsx` | `SalesCapture.test.jsx`, `ManualEntry.test.jsx` | V |

### Diushen Cabrera — analysis, guidance, integration tests, dashboard

| WorkDivision deliverable | Implementation | Test evidence | Status and blockers |
|---|---|---|---|
| `GET /api/v1/analysis` with pandas 7-day moving averages and trend classification | `analysis.BaselineAnalyzer` (M3 5.5: latest 7 logged days in 28, trend over 14, suggested stock) | `test_analysis_math.py`, `test_insights_api.py`, `test_integration_regressions.py`, smoke (4.0 per logged day, 28) | V. Restored on 2026-11-10 (D-26 withdrawn) |
| `POST /api/v1/guidance` with grounding checks; no unsupported claims returned | `guidance.GuidanceEngine`, `grounding.check_grounding` (M3 9.6 rules 1–7), Standard advice fallback, 409 with fewer than 7 logged days | `test_grounding.py` (one failing case per rule), `test_llm_provider.py`, `test_readability.py` | V\* (mock and fake client). **B** for real Claude wording |
| Integration tests using MockVisionModel and MockLLMService | `tests/mock_vision.py`, `test_vision_output_to_guidance.py` (draft → confirm → analysis → guidance) | Part of the 669-test run | V |
| Results dashboard: baseline estimates, trend directions (UP/DOWN/STABLE), plain-text restocking alerts | `components/ResultsDashboard.jsx`, `SalesTrendChart.jsx`, `pages/AnalysisPage.jsx` | `ResultsDashboard.test.jsx`; Edge render of 100 item cards at 5,000 records p95 1.328 s (NFR-704); 5/5 engines; axe 0 violations at 4 widths | V. Restored on 2026-11-10 |

### Gabriel Marte — data and state, database tests, draft review and history

| WorkDivision deliverable | Implementation | Test evidence | Status and blockers |
|---|---|---|---|
| PostgreSQL schema: OWNERS, SUBMISSIONS, SALES_RECORDS, BASELINE_ESTIMATES | `backend/migrations/001`–`008` applied by Alembic revisions 001–008 (007 reserved, 008 removes the withdrawn draft, D-36); `app/models.py` | `test_database.py`, `test_models.py` (models equal the migrated schema; a draft-007 database upgrades with its data unchanged); `alembic current` = `008 (head)` on a fresh database and on the upgraded local database | V |
| `POST /api/v1/confirm`: transactional save and status update | `repository.save_sales_records`: row lock, all rows and CONFIRMED in one transaction, idempotent repeat | `test_database.py`, `test_final_contract.py`, smoke (201 then 200 with the same IDs); invalid requests 400 with nothing changed (`test_integration_regressions.py`) | V. D-30 resolved: 400 (M3 4.2) |
| Database tests: transactions roll back on failure; duplicate confirmations are blocked | `test_database.py` (partial insert rolls back, concurrent and repeated confirmation), NFR-725 restart trial | Part of the 669-test run | V |
| Interactive Draft Review table with highlighted fields | `components/DraftReview.jsx`, `draftRules.js`, `pages/ReviewPage.jsx`, `DraftsPage.jsx` | `SalesReview.test.jsx`, `DraftPages.test.jsx` | V |
| Confirmed Sales History ledger | `components/SalesHistory.jsx`, `GET /api/v1/sales` | `SalesReview.test.jsx`, `test_final_contract.py`, `test_integration_regressions.py` (range and paging) | V |

### Immediate execution steps

| Step | Implementation | Evidence | Status |
|---|---|---|---|
| 1. One command starts frontend, backend and PostgreSQL | `docker compose up --build` | Run on empty volumes on 2026-11-10 | V |
| 2. Schema migrations and a small SQL seed script with synthetic sales (bread, milk) | Migrations run at backend start; `backend/seeds/synthetic_sales.sql` (new, D-34) | Run twice with `psql` (14 dates added, then 0); `/analysis` READY: Bread 4.0 UP 28, Milk 2.5 STABLE 18; regression test | V |
| 3. API contract stubs for `/extract`, `/confirm`, `/analysis`, `/guidance` | Superseded: all four endpoints have their real implementation | Smoke test calls each | V |

**Open items for Milestone 4 that cannot be closed locally:** live Claude extraction and wording
(authorized `AI_API_KEY`); R2 storage check (`S3_*` credentials); Render deployment and HTTPS;
the team decisions listed in `docs/INTEGRATION_DECISIONS.md`.

## 0. Milestone 1 — proposal commitments

| M1 commitment | Where it went | Status |
|---|---|---|
| Owner photographs a handwritten log, or pastes WhatsApp-style text | SRS IN-01, FR-101/102; capture Photo and Text tabs (pasted text only: SRS OUT-02 excludes a WhatsApp connection) | V |
| AI #1 extracts JSON (item, quantity, price) from images directly, with no separate OCR pipeline | `ClaudeVisionModel` with a strict tool schema | V\* (real Claude not run: no key) |
| Pandas baseline trends | `BaselineAnalyzer` (pandas with exact fractions) | V |
| AI #2 turns trends into plain-language restocking recommendations | `GuidanceEngine` and `ClaudeLLMService`, with grounding; Standard advice fallback | V\* |
| Stack: React, FastAPI, PostgreSQL, Docker, GitHub Actions | All present, with CI | V |
| React + **Tailwind CSS** | Tailwind 4.3.5; components styled with Tailwind utilities (D-17 resolved) | V |
| Data-visualization dashboard | Results dashboard with SVG chart and an exact-values table | V |
| "Full Mermaid.js files committed to the GitHub repository" | `docs/architecture/*.mmd`, `docs/requirements/SRS.md`; render-checked in CI | V |
| Target users: informal, cash-based merchants needing low-friction guidance | Single-owner access code; plain-language messages (NFR-731 tested) | V (the NFR-733 usability test is P: untimed acceptance testing done, timed test pending) |
| Example advice "...grown 20% over 3 weeks, so please consider restocking by Friday" | Superseded. M2 FR-501/504 and M3 9.6 forbid unsupported claims, and calendar or weekday claims are not in the grounded evidence. | — |
| Roles: Luis and José on backend; Diushen and Gabriel on frontend | Superseded by the M3 section 13 assignment (Gabriel data/lifecycle; José AI/ingestion; Diushen analysis; Luis architecture/DevOps) | — |
| 10-minute presentation with all four speaking | Not a software requirement | — |

**Contradictions found across the milestones, and how each is resolved**

| Topic | M1 | M2 (SRS) | M3 final | Code follows |
|---|---|---|---|---|
| Baseline formula | Trends over weeks | All-history average, 2 dates minimum | Latest 7 logged days in 28 days; trend over 14 | M3 |
| Guidance on failure | — | Withhold: "Guidance could not be verified" | Standard advice template | M3 |
| Raw-input retention | — | 24 h after confirm/discard (FR-215) | 30 days after upload | M3 (the SRS text needs updating) |
| Phone masking | — | "7+ digits" (FR-212) | Precise NANP pattern (decision) | M3, with a boundary fix (D-20) |
| Delete | — | Delete *all* data (FR-304, AC-21) | Delete any submission | Both (D-22) |
| Quantity type | — | Finite positive number | 2 decimals, ≤ 99,999.99 | M3 |
| Styling | Tailwind | (problem space only) | Tailwind | Tailwind (D-17) |
| NFR-734 vs the M3 template | — | ≤ 150 words in total | Fixed ~28-word template per item | Both: advice covers the top items that fit 150 words (D-23) |
| "Today" for sale dates | — | Owner's device date | Business date in `APP_TIMEZONE` | M3. The form uses the device date and the server the business date; they match for the single business. |

## 1. Functional requirements (M2 + M3 section 3: 37)

| ID | St. | Evidence (code → test) |
|---|---|---|
| FR-101, FR-102 | V | `main.extract`, `privacy` → `test_acceptance` AC-01/02 (exactly 10,485,760 bytes accepted, +1 rejected), `test_invalid_inputs` |
| FR-103 | V | → `test_invalid_inputs` (30 cases, no AI call), AC-02 |
| FR-104 | V | `POST /manual-entries`, Enter-manually tab → AC-18, `ManualEntry.test`, smoke |
| FR-201 | V | `ClaudeVisionModel` → stubbed AI in AC-03, AC-14; real Claude Sonnet 5.5 on 2026-12-05: `live_ai_check.py` PASS (text and photo) and the 50-item benchmark (`verification/ai-evaluation-2026-12-05.txt`) |
| FR-202–FR-204 | V | → AC-03, AC-04, `test_database` limits, `SalesReview.test` |
| FR-205 | V | → AC-04 (service error, unreadable response, no rows) |
| FR-206–FR-209 | V | → AC-14, AC-15 (boundaries 0.85 / 0.60 / 0.59), "Could not read — enter value" |
| FR-210 | V | → AC-16 (0.35 rejected, 0.40 accepted, "We could not read this photo" + retake + manual, M3 9.4) |
| FR-211 | V | → AC-17 (two timeouts → "We could not read this right now", text and date kept, manual entry), `test_resilience` |
| FR-212, FR-213 | V | → AC-19 exact output, `test_masking` (50+ cases), EXIF/GPS removal from what is sent and stored |
| FR-214 | V | → `SalesCapture.test` (exact M3 9.7 notice) |
| FR-215 | V | 30-day purge (M3) → `test_final_contract` |
| FR-216 | V | → `test_final_contract`, `App.test`, smoke |
| FR-301, FR-302 | V | → AC-05, AC-06, rollback/concurrency tests, NFR-725 restart trial |
| FR-303 | V | → AC-05, `test_final_contract` ledger |
| FR-304 | V | Delete all (AC-21: "5 records deleted"; other text or cancel deletes nothing) and per-submission delete → `test_acceptance`, `DeleteAllData.test`, `SalesReview.test` |
| FR-401–FR-406 | V | M3 formulas → `test_analysis_math`, `test_insights_api` |
| FR-501 | V | `ClaudeLLMService` → fake client in tests; real Claude Haiku 5.5 on 2026-12-05: `live_ai_check.py` PASS and the 20-history guidance benchmark (`verification/ai-evaluation-2026-12-05.txt`) |
| FR-502–FR-505 | V | → `test_grounding`, `test_insights_api`, `test_resilience`, `ResultsDashboard.test` |
| FR-601, FR-602 | V | → `ResultsDashboard.test`, AC-13 |

**35 V, 2 V\*.** Every functional requirement is implemented. The two V\* need an authorized AI key.

**SRS acceptance criteria.**
- In their SRS form (`test_acceptance.py`): AC-01–06, AC-13–19 and AC-21.
- In their M3 form: AC-07, 08, 12 (new averaging rule); AC-09, 10, 11, 22, 23 (Standard advice); AC-20 (30-day retention).

## 2. Non-functional requirements (26)

All timings follow the SRS 5 rule: at least 50 trials, the 95th percentile, and 10 concurrent sessions where load applies. Logs are in `docs/verification/`.

| ID | St. | Evidence / gap |
|---|---|---|
| NFR-701 | V | `prodcheck.py`: 50 invalid submissions over 10 concurrent sessions, production image: **p95 0.051 s** (≤ 2.0) |
| NFR-702 | V | `browser_nfr.mjs`: 50 trials of 50-row drafts in Edge on the 4G profile: **p95 0.087 s** after the AI response (≤ 8.0). The AI was the mock, which the SRS allows ("stubbed AI response"). |
| NFR-703 | **P** | 2026-11-30, production images, 5,000 records, 10 sessions: k6 API p95 **1.07 s** (also 1.22 s with the API limited to 1 CPU) and refresh-to-display p95 **1.42 s** on the SRS 4G profile with 4× CPU throttle (`verification/data-storage-2026-11-30.txt`), limit ≤ 3.0 s. Earlier fails (4.3–5.9 s on 2026-11-28/29) were fixed by batched snapshots and faster analysis. More uvicorn workers were investigated and not adopted (`deployment.md` §11). 2026-12-05, a 4-CPU laptop (i7-5600U), same scripts: k6 p95 **3.87 s and 4.49 s**, prodcheck p95 3.576 s, so it **fails on that host**. The result depends on the host (`verification/final-nfr-verification-2026-12-05.txt`). **Not yet measured on Render**, whose free instance has 0.1 CPU. The measurement needs 5,000 records in the live owner account, which has not been authorized. |
| NFR-704 | V | 2026-11-29: 50 dashboard opens, 5,000 records / 100 items; 10/5 Mbps, 100 ms, CPU 4×, cache off: **p95 2.881 s and 2.663 s** (≤ 3.0) with the exact-values tables built on opening (page 29,559 → 15,047 nodes). Thin margin on this host: before that change one run measured 3.153 s. Emulated network and phone, not a physical phone. |
| NFR-705 | V | 2026-11-28: indicators p95 0.193 s (extraction) and 0.474 s (guidance) (≤ 1.0); guidance outcome p95 1.662 s (≤ 16); 61 s / 15 s deadlines asserted |
| NFR-711 | V | HSTS on API and nginx (tested). Live: Render serves TLS (managed certificates) and answers plain HTTP with 301 to HTTPS on both services; `scripts/deploy_smoke.py` checks the redirect and HSTS after every deploy and hourly (`monitor.yml`). |
| NFR-712 | V | gitleaks: 0 leaks in all commits and branches, the working tree, and the built browser bundle; CI runs both |
| NFR-713 | V | `test_grounding`, `test_llm_provider` (payload inspected) |
| NFR-714 | V | `test_invalid_inputs`: 30 of 30 rejected server-side |
| NFR-715 | V | Purge tested; 30 days per M3 (the SRS text says 24 h) |
| NFR-716 | P | Anthropic's published API terms recorded and assessed on 2026-12-03 (`privacy.md` §3): no training by default, deletion within 30 days, except inputs flagged for Usage Policy enforcement (up to 2 years). Account checklist completed by the key's owner on 2026-12-05 (Console organization, no training opt-in or feedback sharing, default 30-day retention). Stays P only for the policy-flag exception, which a zero-data-retention agreement would close. |
| NFR-717 | V | `test_masking`: 50-case set plus AC-19 and punctuation cases; numbers under 7 digits unchanged |
| NFR-718 | V | `test_security`, including the spoofed X-Forwarded-For regression |
| NFR-721 | **P** | Deployed on Render since 2026-12-03; `monitor.yml` runs the live smoke test hourly. `scripts/availability_check.py` measures a window with the SRS 5-minute checks. Recovered on 2026-12-06: GitHub ran the hourly monitor only 6 times against the live app (2026-12-03 to 12-05), and 5 passed; the 2026-12-05 02:30 UTC failure fell inside a failed deploy attempt. One ad-hoc 60-minute window was measured with 5-minute checks (`verification/availability-2026-12-05-adhoc.txt`). **No scheduled demonstration or grading window measured yet.** |
| NFR-722 | V | `test_resilience`: AC-05/07/12/18/21 functions with no provider |
| NFR-723 | P | Fields tested on AI, storage, database and HTTP failures, with 0 sensitive values. **30-day log retention depends on the Render workspace plan:** Render's docs give 7 days on Hobby, 14 on Pro and 30 on Scale/Enterprise. The team's plan is not recorded, so retention is not verified. |
| NFR-724 | V | `test_resilience`: 20 + 20 forced timeouts, 0 orphan rows |
| NFR-725 | V | `scripts/nfr725_restart_trial.py`: **10 of 10 SIGKILLs mid-confirmation, 0 lost and 0 partial** |
| NFR-731 | V | `test_readability` and `messages.test.js`: every owner message ≤ 30 words, grade ≤ 8, with an action and no codes |
| NFR-732 | V | Edge at 360/768/1280/1920: no overflow, text ≥ 16 px, targets ≥ 44 px, 0 axe WCAG 2.1 AA violations |
| NFR-733 | P | Acceptance testing with 5 participants outside the team (`docs/testing.md` §5): all completed capture (3 text, 2 photo), review and confirmation with no functional errors; average satisfaction 4.4/5. **Not verified:** completion times were not recorded, so "at least 4 of 5 finish the 5-row text task without assistance in 3 minutes or less" needs a timed session |
| NFR-734 | V | Displayed advice ≤ 150 words and grade ≤ 8 for any number of items: the items with the highest suggested stock that fit; AI wording over the limits is withheld. Tested in `test_readability`. |
| NFR-751 | V | Claude Sonnet 5.5 on the SRS-sized synthetic set, 2026-12-05: **293 of 293 HIGH fields correct (100%, target ≥ 95%)**; text messages 157 of 157; slowest photo 11.3 s (`verification/ai-evaluation-2026-12-05.txt`). Harness tested in `test_benchmark_harness.py`. |
| NFR-752 | V | Same run: **10 of 10 unreadable photos rejected with no rows** (target ≥ 9 of 10). |
| NFR-753 | V | Claude Haiku 5.5, M2's 20 benchmark histories, 2026-12-05: **16 of 20 displayable (80%, target ≥ 80%) in two runs, 0 ungrounded displayed**. A first run at 75% failed on provider output (no tool call, or thinking used up the token cap); since then the adapter forces the `write_guidance` call on Haiku (`llm.py` `tool_choice_for`). The remaining misses are grounding rejections shown as Standard advice. Thin margin: see `ai-feature.md` §6.4. |
| NFR-761 | P | Core workflow (sign-in, manual entry, capture → review → confirm, history, dashboard, delete-all) plus layout passes in **Chromium 131, Firefox 132, WebKit 18.2** and Android/iPhone emulation (`docs/verification/NFR-761-browser-engines.txt`). Edge (Chromium) on Windows runs the NFR-70x timings. 2026-12-05 (`verification/NFR-761-branded-browsers-2026-12-05.txt`): branded **Google Chrome 158 and Microsoft Edge 158** pass the same workflow (9/9 each) and axe (17/17 each). Manual: external participants passed the acceptance scenarios on Safari (Mac), Chrome and Brave desktop, versions not recorded; sign-in worked on a physical phone, whose model, OS and browser were not recorded. **Not tested:** previous major versions, branded Firefox, a recorded desktop Safari version, and the full workflow on a physical Android 10+ phone or iOS 16+ iPhone. |

**20 V, 6 P, 0 B** (NFR-703 moved from V to P on 2026-11-28; NFR-716 moved from B to P on 2026-12-03; on 2026-12-04 NFR-711 moved from P to V and NFR-721 from B to P after the deployment; on 2026-12-05 NFR-751 and NFR-752 moved from B to V and NFR-753 from P to V after the Claude evaluation; NFR-733 moved from B to P after the acceptance testing with 5 external participants, untimed; the final NFR verification later on 2026-12-05 changed no status, see `verification/final-nfr-verification-2026-12-05.txt`).

## 3. Milestone 3 design conformance

| Area | Status | Notes |
|---|---|---|
| REST contract (4.2) | V | Amounts are JSON numbers (D-07 resolved). D-08 and D-09 are recorded supersets. `delete-all` is additive (D-22). |
| Frontend (4.3) | V | Tailwind with `md` breakpoints (D-17 resolved) |
| Classes and interfaces (5) | V | SQLAlchemy models and Alembic (D-18 resolved); controllers are FastAPI route modules |
| Lifecycle (5.6) | V | 36 pairs tested |
| Sequences SD-01–04 (6) | V | Mocked AI |
| Data design (7) | V | ERD shape since 006; models checked against the migrated schema |
| Deployment and DevOps (8) | V | Live on Render since 2026-12-03 from the CI-built images; continuous delivery with a post-deploy smoke test and automatic rollback; `main` ruleset with 1 review and 5 required checks (`deployment.md`). |
| AI pipeline, privacy, grounding (9) | V\* | |
| Appendix A sources in `docs/architecture/` | V | Recovered from the PDF and render-checked |

## 4. Verification run on this branch

Run on 2026-11-11 on `3eeadc1` plus the uncommitted 2026-11-11 changes (migrations 007/008, skip
link, check scripts; committed afterwards as recorded in `git log`), in isolated Compose projects
with temporary databases and synthetic data only, except the local-database upgrade, which used
the developer's own local database after a backup:

| Check | Command | Result |
|---|---|---|
| Backend pytest, disposable PostgreSQL 16 | `docker compose -f compose.test.yml run --rm --build backend-tests` | **669 passed, 1 skipped**, 0 failed (the skip is the Dockerfile guard, a CI step). Rerun after the D-30 correction (400 for `/confirm` and `/manual-entries`) |
| Frontend ESLint, Vitest, Vite build | `docker compose -f compose.test.yml run --rm --build --no-deps frontend-checks` | lint clean; **132 passed** (9 files); build OK |
| Ruff 0.17.4 | `ruff check backend` (python:3.12-slim) | 0 findings |
| Migrations, fresh database | backend start on empty PostgreSQL (prodcheck, smoke, tests) | `alembic current` = `008 (head)`; no draft-007 columns |
| Migrations, existing local database (was `007`) | `pg_dump` backup, restore into a throwaway PostgreSQL, `python -m app.database` twice; then `docker compose up -d --build --wait` on the real volume and two backend restarts | `007 → 008`; 2 submissions and 1 sales record; `md5` of all `submissions` and `sales_records` columns identical before, after and after each restart |
| HTTP smoke (PostgreSQL, MinIO, SPA proxy, two backends) | `compose.test.yml --profile smoke` + `http-smoke` | PASS (invalid confirm and manual entry: 400) |
| Production check | `docker compose -f compose.prodcheck.yml up -d --build --wait`; `python scripts/prodcheck.py` | **13/13**; NFR-701 p95 0.031 s; NFR-703 p95 2.289 s at 5,000 records (limit 3.0 s). Rerun after the D-30 correction; its OpenAPI check now requires 400 and no 422 |
| Browser timings, Edge, 4G, 4× CPU, 50 trials | `node scripts/browser_nfr.mjs` | all pass: NFR-704 p95 1.328 s (≤ 3), NFR-702 0.071 s (≤ 8), NFR-705 indicators 0.096 / 0.371 s (≤ 1), guidance outcome 0.413 s (≤ 16); 0 page errors |
| Accessibility and layout, Edge + axe-core 4.10.1 | `node scripts/browser_a11y.mjs` | **17/17** (login + 4 pages × 360/768/1280/1920 px): 0 WCAG 2.0/2.1 A/AA violations, no overflow, text ≥ 16 px, targets ≥ 44 px. First run found the focused skip link at 107 × 24 px; fixed (D-37) |
| Cross-engine workflow | `scripts/browser_engines.mjs` in `mcr.microsoft.com/playwright:v1.49.1-noble` | **5/5** (Chromium, Firefox, WebKit, Pixel 7 and iPhone 14 emulation) |
| NFR-725 restart trial | `python scripts/nfr725_restart_trial.py` | **10/10**, 0 lost confirmed records |
| Production images | `docker build` backend and frontend; run the frontend image | both build; `/capture`, `config.js` and HSTS served |
| Secret scan | gitleaks 8.21.2 over the history and the working tree | no leaks |
| Live Claude (`scripts/live_ai_check.py`) | 2026-12-05 | **PASS:** text and photo extraction (Sonnet 5.5), guidance wording grounded (Haiku 5.5); `verification/ai-evaluation-2026-12-05.txt` |
| Live R2 (`scripts/live_storage_check.py`) | — | **Not run:** no `S3_ENDPOINT_URL`, `S3_BUCKET`, `S3_ACCESS_KEY_ID`, `S3_SECRET_ACCESS_KEY` |
| Render deployment, HTTPS | — | **Not run:** no Render account access here. GitHub holds `RENDER_DEPLOY_HOOK_BACKEND/FRONTEND`, usable only by the CI deploy job on `main` |

Not re-run: the Mermaid render (CI runs it on every pull request).

Evidence files:

| File | Contents |
|---|---|
| `docs/verification/NFR-725-restart-trial.txt` | The 10 forced-restart trials |
| `docs/verification/NFR-70x-browser-timings.txt` | 4G browser timings, 50 trials |
| `docs/verification/NFR-761-browser-engines.txt` | Workflow in 3 engines and 2 device emulations |
| `docs/verification/NFR-732-accessibility.txt` | axe and layout results per page and width |
| `docs/verification/final-validation-2026-11-28.txt` | Final validation: NFR-703 before/after and experiments, NFR-702/704/705 timings against `main`, NFR-732 17/17, NFR-761 5/5 |
| `docs/verification/final-nfr-verification-2026-12-05.txt` | Final check of the six partly delivered NFRs: NFR-703 on a 4-CPU host, monitor and deploy history, Render log retention, NFR-733 timing, NFR-761 evidence by kind |
| `docs/verification/NFR-761-branded-browsers-2026-12-05.txt` | Branded Chrome 158 and Edge 158 workflow and axe runs; engine and emulation rerun |
| `docs/verification/availability-2026-12-05-adhoc.txt` | NFR-721: one ad-hoc 60-minute window with 5-minute checks, not a scheduled window |
| `docs/verification/coverage-acceptance-2026-11-29.txt` | Milestone 5-6: branch coverage per core module with gates, NFR-703/704/705/732/761 reruns, the new end-to-end steps, and the core modules below 70% with their owners |

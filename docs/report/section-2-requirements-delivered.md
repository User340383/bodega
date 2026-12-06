# 2. Requirements delivered

*Draft for the final report, Section 2. Generated from [docs/requirements.md](../requirements.md), which has the full wording and the changes since Milestone 2; evidence in [docs/TRACEABILITY.md](../TRACEABILITY.md).*

**Totals:**
- **Functional (37):** 37 delivered, 0 dropped.
- **Non-functional (26):** 20 delivered, 6 partly delivered, 0 not yet measured, 0 dropped. The core functionality is complete; the six partial items lack a measurement, or are limited by an external provider or plan (Section 4.6).
- **Withdrawn in Milestone 2 v2.0:** NFR-741 and NFR-742, implementation choices rather than qualities.

FR-201 and FR-501 pass their acceptance tests with the AI stubbed, as the SRS allows, and were also checked with real Claude on 2026-12-05. Their real-model quality is NFR-751 to NFR-753.

| ID | Name | Status | Verified by | Reason if not delivered |
|---|---|---|---|---|
| FR-101 | Accept a sales-log photo | Delivered | test_acceptance AC-01/02, test_invalid_inputs | — |
| FR-102 | Accept sales text | Delivered | test_acceptance AC-01/02, test_invalid_inputs | — |
| FR-103 | Reject invalid submissions | Delivered | test_invalid_inputs (30 cases), AC-02 | — |
| FR-104 | Manual entry without AI | Delivered | AC-18, ManualEntry.test, HTTP smoke test | — |
| FR-201 | AI extraction to draft rows | Delivered | AC-03, AC-14 (stubbed AI), test_vision_adapter, live Claude check 2026-12-05 | |
| FR-202 | Show and validate draft rows | Delivered | AC-03, AC-04, test_database, SalesReview.test | — |
| FR-203 | Correct a draft | Delivered | AC-03, SalesReview.test | — |
| FR-204 | Block invalid confirmation | Delivered | AC-04, SalesReview.test | — |
| FR-205 | Extraction failure message | Delivered | AC-04 | — |
| FR-206 | Confidence and legibility scores | Delivered | AC-14, AC-15 | — |
| FR-207 | Prefill high-confidence fields | Delivered | AC-14, AC-15 | — |
| FR-208 | Flag medium or unscored fields | Delivered | AC-14, AC-15 | — |
| FR-209 | Blank low-confidence fields | Delivered | AC-15 | — |
| FR-210 | Unreadable image handling | Delivered | AC-16 | — |
| FR-211 | AI timeout and single retry | Delivered | AC-17, test_resilience | — |
| FR-212 | Mask phones and emails | Delivered | AC-19, test_masking | — |
| FR-213 | Remove image metadata | Delivered | test_privacy (EXIF/GPS removal) | — |
| FR-214 | Privacy notice on input form | Delivered | SalesCapture.test | — |
| FR-215 | Raw input retention | Delivered | test_final_contract | — |
| FR-216 | Pending drafts | Delivered | test_final_contract, App.test, HTTP smoke test | — |
| FR-301 | Save confirmed records | Delivered | AC-05, AC-06 | — |
| FR-302 | Confirmation is one transaction | Delivered | AC-05, AC-06, NFR-725 restart trial | — |
| FR-303 | Sales history view | Delivered | AC-05, test_final_contract | — |
| FR-304 | Delete stored data | Delivered | AC-21, DeleteAllData.test, SalesReview.test | — |
| FR-401 | Daily quantity per item | Delivered | test_analysis_math, test_insights_api | — |
| FR-402 | Average sold per logged day | Delivered | test_analysis_math | — |
| FR-403 | Insufficient history | Delivered | test_analysis_math, test_insights_api | — |
| FR-404 | Analysis from confirmed history only | Delivered | test_insights_api | — |
| FR-405 | Trend per item | Delivered | test_analysis_math | — |
| FR-406 | Suggested stock | Delivered | test_analysis_math, ResultsDashboard.test | — |
| FR-501 | AI restocking wording | Delivered | test_llm_provider (fake client), test_grounding, live Claude check 2026-12-05 | |
| FR-502 | Guidance with stock-check notice | Delivered | ResultsDashboard.test | — |
| FR-503 | Guidance fallback | Delivered | test_resilience, test_insights_api | — |
| FR-504 | Grounding check | Delivered | test_grounding | — |
| FR-505 | Guidance timeout | Delivered | test_resilience | — |
| FR-601 | Results dashboard | Delivered | ResultsDashboard.test | — |
| FR-602 | No-data message | Delivered | ResultsDashboard.test, AC-13 | — |
| NFR-701 | Validation response time | Delivered | prodcheck.py: p95 0.051 s | — |
| NFR-702 | Draft display time | Delivered | browser_nfr.mjs: p95 0.087 s | — |
| NFR-703 | Analysis refresh time | Partly delivered | nfr703_load.k6.js: p95 1.07 s; nfr703_refresh_display.mjs: p95 1.42 s on the 4G profile (16-CPU host, 2026-11-30). 4-CPU laptop 2026-12-05: k6 p95 3.87 s and 4.49 s, fail. Not yet measured on Render | Passes on a 16-CPU host, fails on a 4-CPU laptop; not measured on Render (0.1 CPU). |
| NFR-704 | Dashboard render time | Delivered | browser_nfr.mjs: p95 2.881 s | — |
| NFR-705 | Progress indicator and outcome time | Delivered | browser_nfr.mjs | — |
| NFR-711 | TLS and HTTPS only | Delivered | deploy_smoke.py on every deploy (HTTPS redirect, HSTS) | — |
| NFR-712 | No secrets in code or bundle | Delivered | Gitleaks in CI (history and bundle) | — |
| NFR-713 | Minimal data in guidance requests | Delivered | test_grounding, test_llm_provider | — |
| NFR-714 | Server-side input validation | Delivered | test_invalid_inputs: 30/30 | — |
| NFR-715 | Raw input retention limit | Delivered | test_final_contract | — |
| NFR-716 | AI provider data terms | Partly delivered | privacy.md §3: published terms and account checklist checked | Terms and account meet it, except that inputs flagged by the provider's safety systems can be kept up to 2 years. |
| NFR-717 | Masking accuracy | Delivered | test_masking | — |
| NFR-718 | Access code and lockout | Delivered | test_security, test_access_control | — |
| NFR-721 | Availability during demo windows | Partly delivered | scripts/availability_check.py (5-minute checks during a window); monitor.yml hourly between windows. Ad-hoc 60-minute check 2026-12-06; no scheduled window measured yet | No scheduled demo or grading window measured with 5-minute checks yet. |
| NFR-722 | Non-AI functions work without AI | Delivered | test_resilience | — |
| NFR-723 | Error logging | Partly delivered | fields and content tested (test_resilience, logging tests); Render keeps 30 days only on Scale/Enterprise workspaces, plan not verified | Render keeps logs 30 days only on its Scale and Enterprise plans; the team's plan is not confirmed. |
| NFR-724 | Graceful AI timeouts | Delivered | test_resilience: 20 + 20 timeouts | — |
| NFR-725 | No data loss on restart | Delivered | nfr725_restart_trial.py: 10/10 | — |
| NFR-731 | Plain-language messages | Delivered | test_readability, messages.test.js | — |
| NFR-732 | Responsive and accessible layout | Delivered | browser_a11y.mjs | — |
| NFR-733 | Usability with first-time users | Partly delivered | acceptance testing with 5 external participants ([testing.md](../testing.md) §5): capture, review and confirmation completed without functional errors, untimed; the timed criterion is not yet measured | Completion times were not recorded; a timed session with 5 first-time users is needed. |
| NFR-734 | Guidance length and readability | Delivered | test_readability | — |
| NFR-751 | Extraction precision | Delivered | Claude benchmark 2026-12-05: 293 of 293 HIGH fields correct (ai-feature.md §6) | |
| NFR-752 | Unreadable image detection | Delivered | Claude benchmark: 10 of 10 unreadable photos rejected | |
| NFR-753 | Guidance grounding and usefulness | Delivered | Claude benchmark: 16 of 20 displayable (80%) in two runs, 0 ungrounded | |
| NFR-761 | Browser and device support | Partly delivered | browser_engines.mjs: branded Chrome 158 and Edge 158; Chromium, Firefox, WebKit, mobile emulation. Physical phone sign-in only (manual) | Previous major versions, branded Firefox, desktop Safari versions and the full workflow on physical Android and iOS phones are not tested. |

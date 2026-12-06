# Requirements specification

**Baseline:** Milestone 2 Software Requirements Specification, version 2.0 (baselined). **Updated:** to the final system, 2026-12-04.

This document lists every requirement of Bodega in its current form: the Milestone 2 wording, how it changed since then and why, whether it was delivered, and the test that verifies it. The full Milestone 2 document (user stories, acceptance criteria AC-01 to AC-23, use cases and the measurement rules of Section 5) remains the baseline. Its diagrams are in [requirements/SRS.md](requirements/SRS.md). Detailed evidence for each requirement is in [TRACEABILITY.md](TRACEABILITY.md), and the reasons for later team decisions (D-nn) are in [INTEGRATION_DECISIONS.md](INTEGRATION_DECISIONS.md).

## 1. Summary of changes

| Change | Requirements | Source |
|---|---|---|
| **Added** | FR-216 (pending drafts), FR-405 (trend), FR-406 (suggested stock), NFR-718 (access code) | Milestone 3 §3 |
| **Changed** | FR-401, FR-402, FR-403, FR-601: the 7-logged-day average in a 28-day window replaces the all-history average | Milestone 3 §3 |
| **Changed** | FR-503, FR-504, FR-505: failed or unverified AI wording is replaced by labeled *Standard advice*; advice is never withheld | Milestone 3 §3 |
| **Changed** | FR-215, NFR-715: raw input is kept 30 days after upload, not 24 hours after confirmation | Milestone 3 §3 and 7.4 |
| **Changed** | FR-212, NFR-717: precise phone pattern, because “7 or more digits” erased prices | Milestone 3 §9.5, D-20, D-28 |
| **Changed** | FR-210, FR-211: owner-facing messages use the Milestone 3 §9.4 wording | D-33 |
| **Changed** | FR-304: per-submission delete added, delete-all kept | Milestone 3 §3, D-22 |
| **Clarified** | FR-101–FR-104, FR-202, FR-205, FR-208, FR-301: limits and behaviors made precise | Milestone 3 §3 |
| **Withdrawn** | NFR-741, NFR-742 (implementation architecture and tooling, not user-visible quality) | Milestone 2 v2.0 §5.7 |

No functional requirement was dropped. Identifiers are never reused.

## 2. Delivery summary

| Group | Total | Delivered | Partly delivered | Not yet verified |
|---|---|---|---|---|
| Functional | 37 | 37 | 0 | 0 |
| Non-functional | 26 | 20 | 6 | 0 |

Every functional requirement is implemented and tested. FR-201 and FR-501 pass their acceptance tests with a stand-in AI, as the SRS allows, and were also checked with real Claude on 2026-12-05. Their real-model quality is NFR-751 to NFR-753, all met on the benchmark set (see [ai-feature.md](ai-feature.md) §6). The reasons for each requirement not fully delivered are in [testing.md](testing.md) §6.

## 3. Requirements

Wording is Milestone 2's unless the requirement was added later. Where a change column entry exists, it overrides the wording.

### Sales input and validation

| ID | Requirement | Change since Milestone 2 | Status | Verified by |
|---|---|---|---|---|
| FR-101 | The system shall accept one JPEG or PNG sales-log image whose decoded content matches its format and whose file size is at most 10,485,760 bytes, together with a valid sales date, for extraction. [IN-01] | **Clarified.** Milestone 3 §3: typed text 1–5,000 characters; no language detection; English interface. | Delivered | test_acceptance AC-01/02, test_invalid_inputs |
| FR-102 | The system shall accept entered or pasted sales text containing at least one non-whitespace character, together with a valid sales date, for extraction. [IN-01] | **Clarified.** Milestone 3 §3: text limited to 1–5,000 characters. | Delivered | test_acceptance AC-01/02, test_invalid_inputs |
| FR-103 | The system shall reject a submission with no input, both input types, an unsupported or undecodable image, an oversized image, or a missing, invalid, or future sales date; it shall identify the failed validation and make no extraction request. [IN-01] | **Clarified.** Milestone 3 §3: same limits as FR-101/102. | Delivered | test_invalid_inputs (30 cases), AC-02 |
| FR-104 | The system shall allow the owner to create a draft by entering item, quantity, and unit price rows manually for a valid sales date, without any AI request; manual drafts shall follow the same validation and confirmation rules as extracted drafts (FR-202–FR-204). [IN-01, IN-07] | **Clarified.** Milestone 3 §3: standalone manual entry uses POST /api/v1/manual-entries and saves directly as confirmed (D-04). | Delivered | AC-18, ManualEntry.test, HTTP smoke test |

### AI extraction, confidence and privacy

| ID | Requirement | Change since Milestone 2 | Status | Verified by |
|---|---|---|---|---|
| FR-201 | The system shall send each valid submitted image or text to the external AI service through the backend service and convert a successful response into draft rows containing item, quantity, and unit price fields. [IN-02] | — | Delivered | AC-03, AC-14 (stubbed AI), test_vision_adapter; real Claude live check 2026-12-05 |
| FR-202 | The system shall display returned draft rows and flag missing or invalid fields; a valid row requires a nonblank item, a finite quantity greater than zero, and a finite unit price greater than or equal to zero. [IN-02] | **Clarified.** Milestone 3 §3: quantity > 0 with at most 2 decimals, ≤ 99,999.99; price ≥ 0, ≤ 9,999,999.99; names 1–100 characters (D-03). Integer-only quantity rejected: bodegas sell by weight. | Delivered | AC-03, AC-04, test_database, SalesReview.test |
| FR-203 | The system shall allow the owner to correct item, quantity, and unit price values or remove rows in the current draft before confirmation. [IN-02] | — | Delivered | AC-03, SalesReview.test |
| FR-204 | The system shall prevent confirmation of an empty draft or any draft containing an invalid row and identify the rows or fields that require correction. [IN-02] | — | Delivered | AC-04, SalesReview.test |
| FR-205 | The system shall display an extraction failure or no-records message when the AI call fails, returns an unreadable response, or returns no sales rows, and leave stored sales records unchanged. [IN-02] | **Clarified.** Milestone 3 §3: a readable response with zero lines becomes REJECTED, “No sales lines found”, with manual entry offered. | Delivered | AC-04 |
| FR-206 | The system shall obtain a confidence score between 0.00 and 1.00 for each extracted item, quantity, and unit price field, and a legibility score between 0.00 and 1.00 for each extraction submission, and shall evaluate them against the thresholds in Section 3.1 before displaying the draft. [IN-07] | — | Delivered | AC-14, AC-15 |
| FR-207 | The system shall prefill a field whose confidence score is greater than or equal to 0.85 without a low-confidence warning, while still requiring confirmation of the whole draft. [IN-07] | — | Delivered | AC-14, AC-15 |
| FR-208 | The system shall prefill a field whose confidence score is at least 0.60 and below 0.85, or for which no confidence score was returned, highlight it as “Please verify,” and block confirmation until the owner has either edited the value or explicitly marked it as verified. [IN-07] | **Clarified.** Milestone 3 §3: MEDIUM and UNSCORED fields must each be ticked or edited before Confirm is enabled. | Delivered | AC-14, AC-15 |
| FR-209 | The system shall leave a field whose confidence score is below 0.60 blank, label it “Could not read — enter value,” and treat the row as invalid until the owner enters a valid value or removes the row. [IN-07] | — | Delivered | AC-15 |
| FR-210 | The system shall create no draft rows when a submission’s legibility score is below 0.40, and shall display an “Image could not be read” message with retake guidance (flat page, good lighting, whole page in frame) and an option to enter the rows manually (FR-104). [IN-07] | **Changed.** Message text replaced by M3 9.4: “We could not read this photo. Use good light, lay the page flat, and fit the whole page in the frame.” (D-33). | Delivered | AC-16 |
| FR-211 | The system shall cancel an extraction request that has not returned a response within 30 seconds, retry it automatically once, and, if the retry also fails or times out, display “AI reading is temporarily unavailable,” retain the submitted input and sales date for a later retry, offer manual entry (FR-104), and create no sales records. The retained input shall be deleted no later than 24 hours after the failed extraction request if it has not been successfully retried. [IN-07] | **Changed.** Message text replaced by M3 9.4: “We could not read this right now. You can type the sales below.” (D-33). Timeout, single retry and kept input unchanged. | Delivered | AC-17, test_resilience |
| FR-212 | The system shall replace phone numbers (sequences of 7 or more digits, ignoring spaces, dashes, and parentheses) and email addresses in submitted text with the placeholder “[removed]” before sending the text to the external AI service. [IN-08] | **Changed.** The “7 or more digits” rule erased valid prices. Phones are masked with M3 9.5’s pattern: unbroken runs of 10+ digits and common phone layouts; decimals and prices stay intact (D-20, D-28). | Delivered | AC-19, test_masking |
| FR-213 | The system shall remove embedded image metadata, including location (GPS), device, and timestamp data, from uploaded images before sending them to the external AI service. [IN-08] | — | Delivered | test_privacy (EXIF/GPS removal) |
| FR-214 | The system shall display, on the sales-input form, a notice advising the owner not to include customer names, phone numbers, or other personal information in submitted images or text. [IN-08] | — | Delivered | SalesCapture.test |
| FR-215 | The system shall delete raw input (uploaded images and submitted text) no later than 24 hours after the associated draft is confirmed or discarded, retaining only confirmed structured records. [IN-08] | **Changed.** Milestone 3 §3: draft payload cleared on confirmation; images and masked text deleted 30 days after upload (not 24 hours after confirmation); unconfirmed submissions purged after 30 days. | Delivered | test_final_contract |
| FR-216 | Unconfirmed submissions (NEEDS_VERIFICATION, AI_UNAVAILABLE, REJECTED) are listed on a “Pending drafts” page; the owner can reopen, confirm, or discard them. The masked AI draft is stored in SUBMISSIONS.draftPayload. | **Added.** Milestone 3 §3: recovery of unconfirmed work beyond one browser session. | Delivered | test_final_contract, App.test, HTTP smoke test |

### Storage and history

| ID | Requirement | Change since Milestone 2 | Status | Verified by |
|---|---|---|---|---|
| FR-301 | The system shall save all rows of a valid owner-confirmed draft in persistent storage with a unique record identifier, submission identifier, sales date, item, quantity, and unit price; unconfirmed rows shall remain excluded from saved history. [IN-03] | **Clarified.** Milestone 3 §3: same quantity rule as FR-202; sale date stored on the submission, not on each record (D-11). | Delivered | AC-05, AC-06 |
| FR-302 | The system shall treat confirmation as one transaction: a failed save shall persist none of its rows and report failure; repeated confirmation of the same submission identifier shall not create duplicate rows. [IN-03] | — | Delivered | AC-05, AC-06, NFR-725 restart trial |
| FR-303 | The system shall retrieve confirmed sales records for the active business and display their sales dates, item names, quantities, and unit prices when the owner opens the sales-history view. [IN-03, IN-06] | — | Delivered | AC-05, test_final_contract |
| FR-304 | The system shall allow the owner to delete all stored sales records and raw input for the active business after the owner types the word DELETE to confirm, and shall report the number of records deleted; canceling the confirmation shall delete nothing. [IN-03, IN-08] | **Changed.** Milestone 3 §3 adds deleting any single submission; the delete-all action with typed DELETE is kept as well (D-22). | Delivered | AC-21, DeleteAllData.test, SalesReview.test |

### Analysis

| ID | Requirement | Change since Milestone 2 | Status | Verified by |
|---|---|---|---|---|
| FR-401 | The system shall calculate each item’s daily recorded quantity as the sum of confirmed quantities for that item and sales date, using the item-matching rule in Section 3.1. [IN-04] | **Changed.** Milestone 3 §3: average per item = mean over the latest 7 logged days in a 28-day window; unsold logged days count as 0. | Delivered | test_analysis_math, test_insights_api |
| FR-402 | The system shall calculate an item’s baseline quantity estimate as its total confirmed quantity divided by its number of distinct recorded sales dates when that count is at least two; it shall retain full precision for calculation and display the estimate rounded to two decimal places. [IN-04] | **Changed.** Milestone 3 §3: replaced by the 7-logged-day average of FR-401 (the all-history average is dropped). | Delivered | test_analysis_math |
| FR-403 | The system shall show “Insufficient history” instead of a numeric estimate for an item with fewer than two distinct recorded sales dates. [IN-04] | **Changed.** Milestone 3 §3: estimates need at least 7 logged days in the window, not 2 item dates. | Delivered | test_analysis_math, test_insights_api |
| FR-404 | The system shall exclude unconfirmed drafts from analysis and recalculate the displayed analysis from confirmed history when the owner opens or refreshes the analysis view. [IN-04] | — | Delivered | test_insights_api |
| FR-405 | Trend per item: compare the latest 7 logged days with the 7 logged days before them. More than 10% higher = UP, more than 10% lower = DOWN, otherwise STABLE; fewer than 14 logged days = INSUFFICIENT_DATA. | **Added.** Milestone 3 §3: an explicit trend direction for each item. | Delivered | test_analysis_math |
| FR-406 | Suggested stock = ceil(average × 7), labeled “Suggested stock for your next 7 selling days”, always shown with the FR-502 stock-check notice. | **Added.** Milestone 3 §3: turns the average into an actionable quantity. | Delivered | test_analysis_math, ResultsDashboard.test |

### Guidance

| ID | Requirement | Change since Milestone 2 | Status | Verified by |
|---|---|---|---|---|
| FR-501 | The system shall request English plain-language restocking guidance from the external AI service using only the calculated item totals, recorded dates, and baseline estimates for items with sufficient history as its sales evidence. [IN-05] | — | Delivered | test_llm_provider (fake client), test_grounding; real Claude live check 2026-12-05 |
| FR-502 | The system shall present returned guidance alongside the calculated figures and a notice that it describes recorded sales, does not verify current stock, and requires the owner to check stock before deciding what to buy. [IN-05, IN-06] | — | Delivered | ResultsDashboard.test |
| FR-503 | The system shall show that guidance is unavailable when generation fails or returns empty text, while retaining the saved history and calculated analysis; when no item has sufficient history, it shall show “Insufficient history” without requesting guidance. [IN-05] | **Changed.** Milestone 3 §3: when AI wording fails, the owner gets template wording from the same numbers, labeled “Standard advice”; advice is never withheld. Needs 7 logged days. | Delivered | test_resilience, test_insights_api |
| FR-504 | The system shall check returned guidance before display and withhold it, showing only the calculated figures and the message “Guidance could not be verified,” if the text names an item that was not in the request or states a quantity that does not match a calculated total or estimate (compared at two decimal places). [IN-05, IN-07] | **Changed.** Milestone 3 §3: wording that fails the grounding check is replaced by Standard advice instead of “Guidance could not be verified”. | Delivered | test_grounding |
| FR-505 | The system shall cancel a guidance request that has not returned a response within 15 seconds, show that guidance is unavailable, keep the calculated figures visible, and allow the owner to request guidance again. [IN-05, IN-07] | **Changed.** Milestone 3 §3: on a 15-second timeout (no retry) Standard advice is shown. | Delivered | test_resilience |

### Results dashboard

| ID | Requirement | Change since Milestone 2 | Status | Verified by |
|---|---|---|---|---|
| FR-601 | The system shall display daily recorded quantities by item in a chart or table, together with the recorded date range, the number of distinct recorded dates per item, and each available baseline estimate labeled “Next recorded sales day estimate.” [IN-06] | **Changed.** Milestone 3 §3: shows the 7-logged-day average, trend and suggested stock with the daily values. | Delivered | ResultsDashboard.test |
| FR-602 | The system shall display a no-sales-data message and a path to the input form when the active business has no confirmed sales records, without displaying fabricated trend values or recommendations. [IN-06] | — | Delivered | ResultsDashboard.test, AC-13 |

### Performance

| ID | Requirement | Change since Milestone 2 | Status | Verified by |
|---|---|---|---|---|
| NFR-701 | The system shall return a validation result for a submitted image or text (FR-101–FR-103) within 2.0 seconds of upload completion at the 95th percentile under normal load, excluding external AI service latency. | — | Delivered | prodcheck.py: p95 0.051 s |
| NFR-702 | The system shall display draft rows (FR-201, FR-206–FR-209) within 8.0 seconds of receiving a successful AI response, at the 95th percentile, for a single-page sales log or text submission of up to 50 rows. | — | Delivered | browser_nfr.mjs: p95 0.087 s |
| NFR-703 | The system shall recalculate and display the baseline analysis (FR-401–FR-404) within 3.0 seconds of a refresh request at the 95th percentile for a business with 5,000 confirmed sales records. | — | Partly delivered | nfr703_load.k6.js: p95 1.07 s; nfr703_refresh_display.mjs: p95 1.42 s on the 4G profile (16-CPU host, 2026-11-30). 4-CPU laptop 2026-12-05: k6 p95 3.87 s and 4.49 s, fail. Not yet measured on Render |
| NFR-704 | The system shall render the results dashboard (FR-601) within 3.0 seconds of the view being opened, at the 95th percentile, on the reference 4G profile for a business with 5,000 confirmed records. | — | Delivered | browser_nfr.mjs: p95 2.881 s |
| NFR-705 | The system shall show a progress indicator within 1.0 second of any request to the external AI service and shall display an outcome (draft rows, failure message, or unavailable message) no later than 65 seconds after an extraction submission and no later than 16 seconds after a guidance request. | — | Delivered | browser_nfr.mjs |

### Security and privacy

| ID | Requirement | Change since Milestone 2 | Status | Verified by |
|---|---|---|---|---|
| NFR-711 | The system shall encrypt all traffic between the owner’s browser, the backend service, and the external AI service using TLS 1.2 or higher; 100% of plain-HTTP requests shall be refused or redirected to HTTPS, and no sales data or credentials shall be sent in plaintext. | — | Delivered | deploy_smoke.py on every deploy (HTTPS redirect, HSTS) |
| NFR-712 | The system shall keep AI service credentials and storage secrets out of all code delivered to the browser and out of the version-control repository, verified by an automated secret scan reporting 0 findings. | — | Delivered | Gitleaks in CI (history and bundle) |
| NFR-713 | The system shall send only the calculated item totals, recorded dates, and baseline estimates described in FR-501 in a guidance request; 0 raw images, raw text, or records of ineligible items shall appear in any inspected guidance payload. | — | Delivered | test_grounding, test_llm_provider |
| NFR-714 | The system shall validate all owner-submitted text and files on the server side, independent of interface checks; 100% of a 30-case set of invalid and malicious inputs (oversized files, renamed non-image files, script-injection text, malformed dates) sent directly to the backend service, bypassing the interface, shall be rejected. | — | Delivered | test_invalid_inputs: 30/30 |
| NFR-715 | The system shall retain raw input for no more than 24 hours after its draft is confirmed or discarded (FR-215); an audit of storage shall find 0 raw images or texts older than 24 hours. | **Changed.** Follows the 30-day retention of FR-215 (M3 7.4) instead of 24 hours. | Delivered | test_final_contract |
| NFR-716 | The system shall use only an external AI service whose published terms state that submitted data is not used to train models and is not retained for more than 30 days. | — | Partly delivered | privacy.md §3: published terms and account checklist checked; policy-flag exception remains |
| NFR-717 | The system shall mask 100% of phone numbers and email addresses in a 50-case test set before transmission (FR-212) and shall leave 100% of numbers with fewer than 7 digits unchanged. | **Changed.** Follows FR-212’s phone pattern: numbers that are not phone numbers, including prices, stay unchanged. | Delivered | test_masking |
| NFR-718 | Every API call except /health requires the owner access code (Authorization: Bearer). Wrong codes return 401; 10 failures per IP in 15 minutes return 429. | **Added.** Milestone 3 §3: the deployment is public, so sales data must not be readable by anyone with the URL. | Delivered | test_security, test_access_control |

### Reliability

| ID | Requirement | Change since Milestone 2 | Status | Verified by |
|---|---|---|---|---|
| NFR-721 | The system shall be available at least 99.0% of the time during scheduled demonstration and grading windows. Availability is measured by an automated health check every 5 minutes and calculated as successful checks divided by total checks across all scheduled windows in the evaluation period. Maintenance announced to the team at least 24 hours in advance and lasting no more than 30 minutes is excluded. | — | Partly delivered | scripts/availability_check.py (5-minute checks during a window); monitor.yml hourly between windows. Ad-hoc 60-minute check 2026-12-06; no scheduled window measured yet |
| NFR-722 | The system shall keep 100% of non-AI functions (sales history, analysis, results dashboard, manual entry, and data deletion) usable while the external AI service is unavailable, verified by passing AC-05, AC-07, AC-12, AC-18, and AC-21 with the AI service disabled. | — | Delivered | test_resilience |
| NFR-723 | The system shall log every backend error, including failed AI requests and failed storage transactions, with these fields: UTC timestamp, request identifier, component, operation, error category, and duration in milliseconds. Log entries shall contain 0 credentials, raw images, sales text, or masked personal values, and shall be retained for 30 days. | — | Partly delivered | fields and content tested (test_resilience, logging tests); Render keeps 30 days only on Scale/Enterprise workspaces, plan not verified |
| NFR-724 | The system shall degrade gracefully on external AI timeouts: in 20 forced-timeout trials each for extraction and for guidance, 100% of trials shall end in the fallback behavior of FR-211 or FR-505 within the limits of NFR-705, with 0 partial, duplicate, or orphaned records created. | — | Delivered | test_resilience: 20 + 20 timeouts |
| NFR-725 | The system shall lose 0 confirmed records and persist 0 partial drafts across 10 forced backend restarts performed during confirmation (FR-302). | — | Delivered | nfr725_restart_trial.py: 10/10 |

### Usability

| ID | Requirement | Change since Milestone 2 | Status | Verified by |
|---|---|---|---|---|
| NFR-731 | Every validation, extraction-failure, timeout, and no-history message (FR-103, FR-205, FR-210, FR-211, FR-503, FR-505, FR-602) shall (a) state what failed, (b) state one action the owner can take, (c) contain no more than 30 words, (d) score at or below grade 8 on the Flesch-Kincaid readability scale, and (e) contain no error codes, stack traces, or AI provider names. | — | Delivered | test_readability, messages.test.js |
| NFR-732 | The interface shall be fully usable at viewport widths from 360 to 1920 CSS pixels with no horizontal scrolling, body text of at least 16 CSS pixels, and touch targets of at least 44 × 44 CSS pixels. | — | Delivered | browser_a11y.mjs |
| NFR-733 | In a usability test with 5 participants who have not used the system before, at least 4 shall complete the task “submit a 5-row text sales log, verify one highlighted value, and confirm the draft” without assistance in 3 minutes or less. | — | Partly delivered | acceptance testing with 5 external participants ([testing.md](testing.md) §5): capture, review and confirmation completed without functional errors, untimed; the timed criterion is not yet measured |
| NFR-734 | Displayed restocking guidance (FR-502) shall contain no more than 150 words and score at or below grade 8 on the Flesch-Kincaid readability scale; guidance exceeding these limits shall be withheld under the same rule as FR-504. | — | Delivered | test_readability |

### AI quality

| ID | Requirement | Change since Milestone 2 | Status | Verified by |
|---|---|---|---|---|
| NFR-751 | At least 95% of fields prefilled without a warning (confidence ≥ 0.85, FR-207) shall match the recorded correct value, so that values shown without a warning can be relied on. | — | Delivered | Claude benchmark 2026-12-05: 293 of 293 HIGH fields correct (ai-feature.md §6) |
| NFR-752 | At least 9 of 10 deliberately unreadable test images (severely blurred, underexposed, or containing no sales log) shall result in the unreadable or no-records outcome (FR-210 or FR-205) rather than draft rows, with 0 records saved. | — | Delivered | Claude benchmark 2026-12-05: 10 of 10 unreadable photos rejected |
| NFR-753 | Across 20 benchmark sales histories with eligible items, 0 displayed guidance texts shall name an item or state a quantity not present in the request (FR-504), and at least 80% of guidance requests shall produce guidance that passes the check and is displayed. | — | Delivered | Claude benchmark 2026-12-05: 16 of 20 displayable (80%) in two runs, 0 ungrounded |

### Compatibility

| ID | Requirement | Change since Milestone 2 | Status | Verified by |
|---|---|---|---|---|
| NFR-761 | The system shall support the two most recent major versions of Chrome, Safari, Firefox, and Edge on desktop, and Chrome on Android 10 or later and Safari on iOS 16 or later, with 100% of acceptance criteria passing on each. | — | Partly delivered | browser_engines.mjs: branded Chrome 158 and Edge 158; Chromium, Firefox, WebKit, mobile emulation. Physical phone sign-in only (manual) |

## 4. Withdrawn requirements

| ID | Requirement | Reason |
|---|---|---|
| NFR-741 | Isolate AI integrations behind a backend interface | Withdrawn in Milestone 2 v2.0: implementation architecture, not a measurable quality. The design implements it (`VisionModel`, `LLMService`; [design.md](design.md) §3). |
| NFR-742 | Build and deploy through specific tooling | Withdrawn in Milestone 2 v2.0: technology choice. The design implements it ([deployment.md](deployment.md)). |

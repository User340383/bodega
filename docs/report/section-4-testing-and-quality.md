# 4. Testing and quality

*Draft for the final report, Section 4. Full details, commands and the traceability matrix are in [docs/testing.md](../testing.md).*

## 4.1 Test suite and coverage

| Suite | Tests | Branch coverage (core modules; gate 70%) |
|---|---|---|
| Backend: unit, integration (real PostgreSQL 16), SRS acceptance criteria | 849 passed, 2 skipped | 96.1% |
| Frontend: component and page tests (Vitest) | 165 passed | 92.2% |
| End-to-end HTTP smoke test (full stack in Docker, with and without AI) | pass | — |
| Post-deploy smoke test on the live app (12 checks, every deploy and hourly) | 12/12 | — |

All of it runs on every pull request. `main` only accepts a change after five required checks pass and one teammate approves.

## 4.2 Performance

Measured on the production images with 5,000 records, 10 concurrent sessions where load applies, 50 trials and the 95th percentile, as SRS §5 requires.

| Requirement | p95 | Limit |
|---|---|---|
| NFR-701 validation | 0.051 s | 2.0 s |
| NFR-702 draft display | 0.087 s | 8.0 s |
| NFR-703 analysis refresh | 1.07 s (API), 1.42 s (display, 4G) on a 16-CPU host; 3.87–4.49 s (API) on a 4-CPU laptop | 3.0 s |
| NFR-704 dashboard render on 4G | 2.881 s | 3.0 s |
| NFR-705 progress indicator | 0.474 s | 1.0 s |

NFR-703 failed at first (4.3–5.9 s). Faster analysis code and batched snapshot writes brought it to 1.07 s on a 16-CPU machine. On 2026-12-05 the same test on a 4-CPU laptop still failed, at 3.87 s and 4.49 s, so the result depends on the hardware. It has not been measured on Render, whose free instance has 0.1 CPU. That would need 5,000 test records in the live owner account, which was not authorized.

## 4.3 Security

- **Access:** every API endpoint refuses a missing or wrong access code, and after 10 failures in 15 minutes the client gets 429. The lockout cannot be bypassed with spoofed proxy headers (tested).
- **Invalid input:** 30 of 30 invalid or malicious inputs are rejected on the server.
- **Personal data:** phone numbers and emails are masked in 50 of 50 cases, and image metadata is removed before anything reaches the AI.
- **Secrets:** Gitleaks finds 0 in the Git history and in the browser bundle, checked on every CI run.
- **Transport:** HTTPS only, with the redirect and HSTS checked live after every deploy.

## 4.4 AI evaluation

See Section 5. The harness, privacy steps and failure paths pass, and 20 of 20 forced timeouts end in manual entry with no orphan data. With real Claude on 2026-12-05, all three AI targets were met: 293 of 293 HIGH fields correct (NFR-751), 10 of 10 unreadable photos rejected (NFR-752), and 16 of 20 guidance histories displayable with 0 ungrounded (NFR-753). The first guidance run reached only 75% because some replies skipped the tool or ran out of tokens; forcing the tool call on Haiku fixed that.

## 4.5 Acceptance testing

Five people from outside the team tested the deployed app, above the Milestone 6 minimum of three. They were non-technical users, identified here only as P1–P5. They used these computers and browsers: P1 a Lenovo ThinkPad with Brave, P2 a Mac with Safari, P3 an Alienware with Chrome, P4 an HP with Chrome, and P5 a Lenovo ThinkPad with Chrome. All signed in with the shop's access code and worked through five tasks, following the session protocol in docs/testing.md §5.1:

| Task | What the participant did | Result |
|---|---|---|
| T1 | Sign in with the access code | 5/5 |
| T2 | Capture a sales log, check the highlighted values and confirm (3 from text, 2 from a photo) | 5/5 functional (untimed) |
| T3 | Type yesterday's sales by hand | 5/5 |
| T4 | Find the suggested bread stock for next week on Analysis | 5/5 |
| T5 | Delete all sales data | 5/5 |

- **Errors:** none. Every participant captured sales, reviewed and confirmed the draft, and completed the other tasks.
- **Satisfaction:** 4.4 out of 5 on average (three ratings of 4, two of 5).
- **Problems observed:** the access code is hard to remember and type, and processing a sales log did not always feel smooth. Participants suggested email-and-password sign-in, and clearer loading and processing status.
- **What the team changed afterwards:** nothing in the application. Neither finding was a functional defect, and both are recorded as future work.
- **What these sessions do not show:** completion times were not recorded, and two participants used a photo instead of the text task. So NFR-733's timed criterion (at least 4 of 5 first-time users finish the 5-row text task unaided within 3 minutes) is not verified. Its plan said 5 minutes for T2 against NFR-733's 3, and the follow-up uses 3. The protocol is in docs/testing.md §5.5.

Separately, signing in to the live app was checked manually on a physical phone and worked without errors. The phone's model and browser version were not recorded.

## 4.6 What remains to verify

Every functional requirement is delivered and tested. Six non-functional requirements remain partly delivered. None is a missing feature: each lacks a measurement, or is limited by an external provider or plan.

| Requirement | What is missing | Kind |
|---|---|---|
| NFR-703 analysis refresh ≤ 3.0 s | A measurement on Render. It passes on a 16-CPU host and fails on a 4-CPU laptop | Production measurement |
| NFR-721 availability ≥ 99% in demo windows | 5-minute checks during the scheduled windows. Hourly monitoring is not enough | Production measurement |
| NFR-733 usability | A timed session with 5 first-time users | Manual measurement |
| NFR-761 browsers and devices | Physical Android and iPhone runs, Firefox, Safari, and the previous major versions. Chrome and Edge 158 pass | Manual verification |
| NFR-723 30-day log retention | Render keeps 30 days only on Scale/Enterprise workspaces; the team's plan is unconfirmed | External plan |
| NFR-716 provider terms | The provider may keep inputs that its safety systems flag for up to 2 years | External provider policy |

Details: docs/testing.md §6 and docs/verification/final-nfr-verification-2026-12-05.txt.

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
| NFR-703 analysis refresh | 1.07 s (API), 1.42 s (display, 4G) | 3.0 s |
| NFR-704 dashboard render on 4G | 2.881 s | 3.0 s |
| NFR-705 progress indicator | 0.474 s | 1.0 s |

NFR-703 failed at first (4.3–5.9 s). Faster analysis code and batched snapshot writes fixed it. It has not yet been re-measured on Render.

## 4.3 Security

- **Access:** every API endpoint refuses a missing or wrong access code, and after 10 failures in 15 minutes the client gets 429. The lockout cannot be bypassed with spoofed proxy headers (tested).
- **Invalid input:** 30 of 30 invalid or malicious inputs are rejected on the server.
- **Personal data:** phone numbers and emails are masked in 50 of 50 cases, and image metadata is removed before anything reaches the AI.
- **Secrets:** Gitleaks finds 0 in the Git history and in the browser bundle, checked on every CI run.
- **Transport:** HTTPS only, with the redirect and HSTS checked live after every deploy.

## 4.4 AI evaluation

See Section 5. The harness, privacy steps and failure paths pass, and 20 of 20 forced timeouts end in manual entry with no orphan data. With real Claude on 2026-12-05, all three AI targets were met: 293 of 293 HIGH fields correct (NFR-751), 10 of 10 unreadable photos rejected (NFR-752), and 16 of 20 guidance histories displayable with 0 ungrounded (NFR-753). The first guidance run reached only 75% because some replies skipped the tool or ran out of tokens; forcing the tool call on Haiku fixed that.

## 4.5 Acceptance testing

Full results are in `docs/testing.md` §5.

- **Who took part:** five non-technical people outside the team (P1–P5), above the minimum of three. They used different laptops and browsers: Brave on a Lenovo ThinkPad, Safari on a Mac, and Chrome on an Alienware, an HP and a Lenovo ThinkPad.
- **Tasks and acceptance criteria:**

| # | Task | Succeeds when |
|---|---|---|
| T1 | Sign in with the access code | Reaches the Capture page |
| T2 | Record today's sales from a 5-line text (or a photo), check highlighted values and save | Rows confirmed and shown in History, within 5 minutes |
| T3 | Type yesterday's sales by hand | Saved through **Enter manually** with the right date |
| T4 | Find how much bread to stock next week | Reads Bread's suggested stock on Analysis |
| T5 | Delete all sales data | Types DELETE and sees the number deleted |

- **Results:**
  - T1, T3, T4 and T5: 20 of 20 succeeded against their acceptance criteria.
  - T2: 5 of 5 captures succeeded (3 from text, 2 from a photo) and were reviewed and confirmed. Times were not recorded, so T2's 5-minute limit, and NFR-733's 3-minute test, are not verified.
  - No functional errors. Average satisfaction 4.4 out of 5 (two 5s, three 4s).
- **Problems observed:**
  - The access code was hard to remember and type; participants suggested email-and-password sign-in.
  - Processing did not always feel smooth; participants asked for clearer loading and status feedback.
- **What the team changed afterwards:** nothing in the application. Neither finding was a defect, so both are listed as future work (Section 8).

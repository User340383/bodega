# 6. Team process across the semester

*Draft for the final report, Section 6. Pull request and review data are from GitHub (PRs #1–#20). Each member should check their own row, and the bracketed Milestone 1–3 items, before the report is exported.*

## 6.1 How we planned, divided and reviewed work

- **Planning.** Each milestone was split by area, following the Milestone 3 assignment:
  - data and lifecycle: Gabriel;
  - AI ingestion and capture: José;
  - analysis, guidance and dashboard: Diushen;
  - architecture, application shell and DevOps: Luis.

  Milestone 4 deliverables were fixed per member in `WorkDivision.docx`.
- **Integration.** Work arrived on feature branches. When branches conflicted, the decision was recorded with its reason and the members it affected in `docs/INTEGRATION_DECISIONS.md` (D-01 to D-38), so no member's work was silently replaced.
- **Review.**
  - Since Milestone 4, `main` has been protected: every change needs a pull request, one approving review from another member, resolved conversations, and five passing CI checks.
  - Stale approvals are dismissed when new commits are pushed.
  - Every merged pull request since #1 except #10 has a recorded review.
- **Tracking.** Requirement status is tracked in `docs/TRACEABILITY.md` and the per-member implementation reports in `docs/`.

## 6.2 Contribution table

| Member | Main contributions (Milestones 1 to 6) | Code and tests written | Example pull requests | Reviews given |
|---|---|---|---|---|
| Luis Heyaime | [M1–M3 items]; architecture, application shell, Docker, CI/CD pipeline, Render deployment, deployment and design documents | React shell, routing, API client and sign-in; access-code security and rate limit; Dockerfiles and Compose; GitHub Actions (tests, image build, deploy, rollback, monitor); live smoke test; dependency fix for the Dec 4 outage | #5, #6, #11, #13, #14, #15, #16, #18, #19 | #1, #3, #4, #7, #8, #17 |
| José Javier Otazu | [M1–M3 items]; AI ingestion, privacy controls, AI evaluation, AI feature document | Capture UI; image sanitizing and contact masking; Claude extraction adapter and confidence bands; extraction benchmark and synthetic set; provider terms (NFR-716) | #4, #17 | #11, #15, #16, #20 |
| Diushen Cabrera | [M1–M3 items]; analysis, grounded guidance, results dashboard, final testing and coverage gates | Baseline analyzer, trend and suggested stock; guidance engine, grounding and Standard advice; results dashboard and chart; branch-coverage gates; NFR-753 benchmark; acceptance testing with 5 external participants | #3, #8, #9, #10, #20 | #5, #6, #12, #13, #14, #19 |
| Gabriel Marte | [M1–M3 items]; data model and submission lifecycle, draft review, sales history, data-layer performance | PostgreSQL schema and migrations; transactional confirmation; draft review and history UI; retention and storage reliability; batched snapshots (NFR-703); k6 load test | #1, #7, #12 | #9 |

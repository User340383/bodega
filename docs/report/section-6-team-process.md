# 6. Team process across the semester

*Draft for the final report, Section 6. Pull request and review data are from GitHub (PRs #1–#20). Milestone 3 contributions are from that document's section 13 (Team contributions). Each member should check their own row before the report is exported.*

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

| Member | Main contributions (Milestones 3 to 6) | Code and tests written | Example pull requests | Reviews given |
|---|---|---|---|---|
| Luis Heyaime | M3: architecture overview (container diagram, REST interface contract, frontend routes) and deployment and DevOps design (deployment diagram, environments, secrets, CI/CD). M4–M6: architecture, application shell, Docker, CI/CD pipeline, Render deployment, deployment and design documents | React shell, routing, API client and sign-in; access-code security and rate limit; Dockerfiles and Compose; GitHub Actions (tests, image build, deploy, rollback, monitor); live smoke test; dependency fix for the Dec 4 outage | #5, #6, #11, #13, #14, #15, #16, #18, #19 | #1, #3, #4, #7, #8, #17 |
| José Javier Otazu | M3: AI feature design (AI pipeline diagram, model and prompts, failure matrix, privacy controls, notices) and sequence diagrams SD-01, SD-02 and SD-04. M4–M6: AI ingestion, privacy controls, AI evaluation, AI feature document | Capture UI; image sanitizing and contact masking; Claude extraction adapter and confidence bands; extraction benchmark and synthetic set; provider terms (NFR-716) | #4, #17 | #11, #15, #16, #20 |
| Diushen Cabrera | M3: title page, executive summary, changes since Milestone 2, class diagrams and method contracts, analysis rules, SD-03, grounding check, design decisions. M4–M6: analysis, grounded guidance, results dashboard, final testing and coverage gates | Baseline analyzer, trend and suggested stock; guidance engine, grounding and Standard advice; results dashboard and chart; branch-coverage gates; NFR-753 benchmark; acceptance testing with 5 external participants | #3, #8, #9, #10, #20 | #5, #6, #12, #13, #14, #19 |
| Gabriel Marte | M3: state diagram, data design (ERD, constraints, retention), traceability matrix, risks, consistency resolution log. M4–M6: data model and submission lifecycle, draft review, sales history, data-layer performance | PostgreSQL schema and migrations; transactional confirmation; draft review and history UI; retention and storage reliability; batched snapshots (NFR-703); k6 load test | #1, #7, #12 | #9 |

Milestones 1 (proposal) and 2 (requirements) were completed by the whole team, but who wrote which part was not recorded, so the table starts at Milestone 3.

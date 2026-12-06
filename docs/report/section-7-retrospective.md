# 7. Retrospective

*Draft for the final report, Section 7. These points are drawn from the project's records: decisions log, CI history, verification files. The team should edit them into its own words and add its own experience, especially on teamwork.*

## What went well

- **Failing safely was designed in from Milestone 3.** Every AI failure path ends in manual entry or labeled Standard advice, and forced-failure tests prove it, so the app stayed fully usable without an AI key.
- **Automation caught real problems early.** Required CI checks, branch-coverage gates and the HTTP smoke test blocked regressions before they reached `main`. The security review found the spoofable rate limit (D-12) before deployment.
- **The deployment is reproducible.** Production runs the exact images CI tested, every deploy is smoke-tested live, and a failed deploy rolls back by itself. The manual rollback was exercised on the live system.

## What did not go well

- **Integration was expensive.** Parallel branches built against different milestone documents. Gabriel's early branch conflicted in 8 files and could not be merged (D-01), and two migrations shared one number (D-02). Integrating them took days of rework.
- **Requirements drifted between milestones.** M1, M2 and M3 disagreed on the baseline formula, retention and failure behavior. Code briefly followed the wrong document (D-26 to D-32 were later withdrawn).
- **External dependencies arrived late:**
  - the AI key and provider-terms check;
  - the Render account setup;
  - the first-time users for NFR-733.

  These blocked verification work that the code itself was ready for. The AI and the deployment were verified in the last week (2026-12-04 and 2026-12-05), and the acceptance sessions did not record times, so NFR-733 stays partly delivered.
- **An unpinned dependency broke `main`.** On 2026-12-04 a new `opentelemetry-api` release, which FastAPI does not pin, made every request fail in fresh builds. Production was unaffected, because it runs already-built images.

## Biggest lessons

- **Technical:**
  - Pin the whole dependency tree, not only direct dependencies.
  - Treat the deployed image as the unit of release.
  - Write the measurement (benchmark, load test, smoke test) at the same time as the feature, not at the end.
- **Teamwork:**
  - Agree on one governing document per milestone before coding.
  - Merge small pull requests often rather than long-lived branches.
  - Record decisions with their reasons, so a reviewer can follow why code differs from the design.

## What we would do differently

- [Team to add, for example:] Set up the cloud account, AI key and test participants in the first week of implementation.
- Integrate continuously from day one instead of at milestone ends.
- Lock dependencies with a generated constraints file.

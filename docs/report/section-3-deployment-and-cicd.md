# 3. Deployment and CI/CD

*Draft for the final report (M6_<TeamName>_Final_Report.pdf), Section 3. Author: Luis Heyaime. Full details are in [docs/deployment.md](../deployment.md).*

## 3.1 Cloud platform and services

Bodega runs entirely on public cloud services and is reachable over HTTPS at **<https://bodega-web-7r8o.onrender.com>** (API: <https://bodega-api-immu.onrender.com>).

| Service | Provider | Role |
|---|---|---|
| Web service `bodega-web` | Render (Docker image, nginx) | serves the React single-page app |
| Web service `bodega-api` | Render (Docker image, uvicorn) | FastAPI backend; runs database migrations at startup; health check `/health` |
| `bodega-db` | Render PostgreSQL 16 | all sales data; not reachable from outside Render |
| `sales-images` bucket | Cloudflare R2 | sanitized photos, private, 300-second signed URLs |
| Claude API | Anthropic | photo and text extraction, restocking wording |
| GitHub Actions and GitHub Container Registry | GitHub | CI, image registry, deploy, rollback and hourly monitoring |

Render provides managed TLS certificates and redirects HTTP to HTTPS. Both services also send HSTS. Secrets (access code, AI key, storage keys, database URL, deploy hooks) live only in Render's environment settings and GitHub Secrets. Gitleaks scans the full Git history and the built browser bundle on every run.

## 3.2 Deployed system

*Insert the rendered diagram from docs/deployment.md section 2 (source `docs/architecture/06-deployment.mmd`).*

## 3.3 Pipeline from commit to production

1. **Pull request.** A pull request to `main` runs five required checks:
   - Backend Tests, with a 70% branch-coverage gate and `alembic upgrade head`;
   - Frontend Tests, Lint and Build, with a 70% branch-coverage gate;
   - HTTP Smoke Test, the full stack in Docker Compose;
   - Lint and Secret Scan: Ruff, Pyright, Mermaid rendering, Gitleaks;
   - Production Images.

   The `main` ruleset also requires one approving review and resolved conversations.
2. **Production Images.** This job builds the backend and frontend Docker images once, with the commit SHA baked in. It starts them against a fresh PostgreSQL and checks health, version, authentication, SPA routes and headers. After a merge it pushes them to GHCR as `bodega-backend:<sha>` and `bodega-frontend:<sha>`.
3. **Deploy to Render.** After all five checks pass on `main`, this job calls each Render deploy hook with that exact image. Render pulls the image CI tested and builds nothing. Render switches traffic only once the new instance passes `/health`.
4. **Post-deployment smoke test.** `scripts/deploy_smoke.py` waits until both live services report the new commit. It then checks:
   - the health check;
   - the SPA and its routes;
   - the API URL in `config.js`;
   - the HTTPS redirect and HSTS;
   - the 401 without the access code;
   - CORS.
5. **Failure handling.** If the smoke test fails, the job redeploys the previous commit's images, smoke-tests them, and marks the run failed. A manual *Roll back production* workflow redeploys any earlier commit. An hourly workflow runs the same smoke test, and a failure sends an email alert.

## 3.4 Successful deployment

![Bodega CI run #46 on main: all five checks and Deploy to Render passed](deploy-success.png)

*Figure 3.1. GitHub Actions run #46 of "Bodega CI", triggered by the merge of pull request #20 into `main` (commit `b0bc37d`). The five required checks passed, then **Deploy to Render** deployed those images to <https://bodega-web-7r8o.onrender.com> in 46 seconds and its live smoke test passed. Total run time 4 min 9 s.*

## 3.5 Notes

- **Free plan limits.** The web services sleep after 15 minutes idle, so the first request takes up to about a minute.
- **Database plan.** The database runs on the paid basic-256mb plan, so it stays available until final grades are posted.
- **NFR-703.** Adding uvicorn worker processes was investigated and rejected. It cannot help on a fractional-CPU instance, and it would weaken the per-process rate limit (docs/deployment.md §11).

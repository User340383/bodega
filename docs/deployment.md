# Deployment guide

**Owner:** Luis Heyaime. **Applies to:** the final system (Milestone 6).

This guide explains how Bodega runs in the cloud, how a change reaches production, which settings it needs, and how to deploy, roll back and monitor it.

## 1. Live system

| Part | Public URL | Platform |
|---|---|---|
| Web app (start here) | <https://bodega-web-7r8o.onrender.com> | Render web service `bodega-web`, CI-built Docker image (nginx) |
| API | <https://bodega-api-immu.onrender.com> (`/health`, `/version`, `/docs`) | Render web service `bodega-api`, CI-built Docker image (uvicorn) |
| Database | private, reachable only by the API | Render PostgreSQL 16 (`bodega-db`) |
| Photo storage | private bucket, signed URLs only | Cloudflare R2 (S3 API) |
| AI | outbound only | Anthropic Claude API |

Every part runs in the cloud. The owner signs in with the access code. Demo login details are given to the instructor separately, never in the repository.

## 2. Deployed system

The deployed system, from a push to the running app. The source is [`architecture/06-deployment.mmd`](architecture/06-deployment.mmd), and CI checks that it renders.

<!-- mermaid-source: architecture/06-deployment.mmd -->
```mermaid
flowchart TB
  DEV["Developer laptop<br/>docker compose: frontend, backend,<br/>postgres:16, minio (local S3)<br/>AI_PROVIDER=mock by default"]
  subgraph GITHUB["GitHub"]
    GH["Repository<br/>main protected: PR, 1 review,<br/>5 required checks"]
    subgraph CI["GitHub Actions ci.yml"]
      S1["Backend Tests<br/>pytest + branch coverage gate,<br/>alembic upgrade head"]
      S2["Frontend Tests, Lint and Build<br/>ESLint, Vitest + coverage gate, vite build"]
      S3["HTTP Smoke Test<br/>full stack in Compose"]
      S4["Lint and Secret Scan<br/>Ruff, Pyright, Mermaid, Gitleaks"]
      S5["Production Images<br/>build, start and test both images,<br/>push :sha to GHCR (main only)"]
      S6["Deploy to Render (main only)<br/>deploy hooks with imgURL=:sha,<br/>wait for /version, live smoke test,<br/>roll back on failure"]
    end
    GHCR[("GitHub Container Registry<br/>bodega-backend:sha<br/>bodega-frontend:sha")]
    GSEC[/"GitHub secrets and variables:<br/>RENDER_DEPLOY_HOOK_BACKEND, RENDER_DEPLOY_HOOK_FRONTEND,<br/>SMOKE_ACCESS_CODE, PRODUCTION_API_URL, PRODUCTION_WEB_URL"/]
    MON["monitor.yml (hourly)<br/>rollback.yml (manual)"]
  end
  subgraph RENDER["Render - production (HTTPS, managed TLS)"]
    FE["Web Service bodega-web<br/>image-backed, nginx serves SPA<br/>config.js from API_BASE_URL"]
    BE["Web Service bodega-api<br/>image-backed, uvicorn on PORT<br/>alembic upgrade head at start,<br/>health check /health"]
    DB[("Render PostgreSQL 16<br/>bodega-db")]
    RSEC[/"Render environment secrets<br/>DATABASE_URL, AI_API_KEY, APP_ACCESS_CODE,<br/>S3_ACCESS_KEY_ID, S3_SECRET_ACCESS_KEY"/]
  end
  R2[("Cloudflare R2 bucket<br/>private, signed URLs")]
  AI["Anthropic Claude API"]
  USER["Business Owner browser"]
  DEV -->|"git push / pull request"| GH
  GH --> S1 & S2 & S3 & S4 & S5
  S1 & S2 & S3 & S4 & S5 --> S6
  S5 -->|"docker push"| GHCR
  GSEC -.-> S6
  S6 -->|"HTTPS deploy hook"| RENDER
  GHCR -->|"image pull, same digest CI tested"| FE
  GHCR -->|"image pull, same digest CI tested"| BE
  S6 -->|"HTTPS smoke test"| FE
  MON -->|"HTTPS smoke test"| BE
  RSEC -.-> BE
  USER -->|"HTTPS"| FE
  USER -->|"HTTPS REST"| BE
  BE -->|"SQL over TLS"| DB
  BE -->|"HTTPS S3 API"| R2
  BE -->|"HTTPS"| AI
```

The two web services are defined in [`render.yaml`](../render.yaml), a Render Blueprint, along with the database.

- **Frontend (`bodega-web`):** nginx serves the built React app with an SPA fallback and security headers. At start, `config.js` is written from `API_BASE_URL`, so one image works in every environment.
- **Backend (`bodega-api`):** FastAPI under uvicorn. `alembic upgrade head` runs at startup, before `/health` answers. Render only sends traffic to a new instance once `/health` returns 200.
- **Database:** Render PostgreSQL 16. The backend gets `DATABASE_URL` from Render (`fromDatabase`), and the database accepts no outside connections (`ipAllowList: []`).

## 3. From commit to production

Every pull request to `main` and every push runs [`.github/workflows/ci.yml`](../.github/workflows/ci.yml). The five checks below are **required** by the `main` ruleset, along with one approving review and resolved conversations. A pull request cannot merge until all of them pass.

| Job (required check) | What it does |
|---|---|
| Backend Tests | pytest against a disposable PostgreSQL 16 with mock AI. Branch coverage is measured and `tests/coverage_gate.py` fails the job below 70% on core modules. Also runs `alembic upgrade head` on a clean database. |
| Frontend Tests, Lint and Build | ESLint, Vitest with the 70% branch-coverage threshold, and the Vite production build. |
| HTTP Smoke Test | Starts PostgreSQL, MinIO, two backends (no AI, and mock AI) and the SPA proxy, then drives the API through capture, review, confirm, history, analysis and guidance. |
| Lint and Secret Scan | Ruff, Pyright, every Mermaid diagram renders, the NFR-718 proxy-header guard, and Gitleaks over the full Git history. |
| Production Images | Builds the production backend and frontend images with the commit SHA baked in (`APP_VERSION`). Starts the backend image against a fresh PostgreSQL and checks `/health`, `/version` and the 401. Starts the nginx image and checks the SPA routes, `config.js`, HSTS and `/version.txt`. Secret-scans the browser bundle. **On `main` only**, pushes the images to GHCR. |

After a merge, the push to `main` runs the same jobs. When all five pass, **Deploy to Render** runs [`scripts/render_deploy.sh`](../scripts/render_deploy.sh):

1. **Record the rollback target.** It reads the commit live now from `GET /version`.
2. **Deploy the tested images.** It calls each Render deploy hook with `imgURL=ghcr.io/user340383/bodega-{backend,frontend}:<sha>`. These are the same images the Production Images job built and tested; Render pulls them and builds nothing. Before calling a hook it confirms the image exists in the registry.
3. **Wait for the new version.** [`scripts/deploy_smoke.py`](../scripts/deploy_smoke.py) polls the API's `/version` and the frontend's `/version.txt` for up to 15 minutes, until both report the new commit. Until then Render keeps the old instances serving.
4. **Smoke-test the live app.** Once both report the new commit, it checks these, and fails if any fails:
   - the API `/health` returns `{"status":"ok"}`;
   - both services run the same commit;
   - the SPA shell and a client route load;
   - `config.js` points at the API;
   - HTTP redirects to HTTPS on both services, and both send HSTS;
   - requests without the access code get 401;
   - CORS allows only the frontend;
   - with `SMOKE_ACCESS_CODE` set, an authenticated read reaches the database.
5. **Roll back on failure.** If step 2, 3 or 4 fails, it redeploys the commit recorded in step 1, smoke-tests that version, and marks the run failed.

The deploy job runs in the GitHub `production` environment, and deploys never overlap (`concurrency: deploy-production`). A run's summary shows the deployed commit and images. The `production` environment page lists every deployment.

## 4. Environment variables (names only)

Values are never stored in the repository. Variables marked *secret* live only in Render's environment settings or in GitHub Secrets.

**Backend (`bodega-api`, Render):**

| Name | Kind | Purpose |
|---|---|---|
| `DATABASE_URL` | secret, from the Render database | PostgreSQL connection string |
| `APP_ACCESS_CODE` | secret | owner access code (at least 12 characters) |
| `AI_PROVIDER` | setting | `claude` (set in `render.yaml`). Real AI runs only when `AI_API_KEY` is also set; without the key, or with this empty, extraction falls back to manual entry and guidance to Standard advice (D-38) |
| `AI_API_KEY` | secret | Anthropic API key |
| `AI_EXTRACTION_MODEL`, `AI_GUIDANCE_MODEL` | setting | Claude model IDs |
| `S3_ENDPOINT_URL`, `S3_ACCESS_KEY_ID`, `S3_SECRET_ACCESS_KEY` | secret | Cloudflare R2 bucket access |
| `S3_BUCKET` | setting | bucket name (`sales-images`) |
| `OWNER_ID`, `OWNER_DISPLAY_NAME`, `APP_TIMEZONE` | setting | the single owner and business timezone |
| `TRUSTED_PROXY_HOPS` | setting | `1`: Render's proxy hop, for the rate limit (D-12) |
| `FRONTEND_URL` | setting | the only allowed CORS origin |
| `PORT` | set by Render | listening port |
| `APP_VERSION` | baked into the image by CI | commit reported by `/version` |

**Frontend (`bodega-web`, Render):** `API_BASE_URL` (the API's public URL) and `PORT` (set by Render).

**GitHub (Settings → Secrets and variables → Actions):**

| Name | Kind | Used by |
|---|---|---|
| `RENDER_DEPLOY_HOOK_BACKEND`, `RENDER_DEPLOY_HOOK_FRONTEND` | secret | deploy and rollback |
| `SMOKE_ACCESS_CODE` | secret, optional | the authenticated smoke check |
| `PRODUCTION_API_URL`, `PRODUCTION_WEB_URL` | variable | deploy, rollback, monitor |
| `GITHUB_TOKEN` | automatic | pushing images to GHCR |

**How secrets stay safe:**
- `.env` files are git-ignored, and `.env.example` lists names only.
- Gitleaks scans the full Git history and the built browser bundle on every run (NFR-712).
- GitHub masks secrets in logs.
- The backend logs only allow-listed fields (NFR-723).

## 5. HTTPS

Render terminates TLS with managed certificates for every `onrender.com` host, and redirects plain HTTP to HTTPS with a 301. Both services also send `Strict-Transport-Security: max-age=31536000` (NFR-711). The post-deploy smoke test checks the redirect and the header on every deploy.

## 6. How to deploy

- **Normal path:** open a pull request to `main`, get one approving review and five green checks, then merge. The deploy is automatic, and no manual step is needed.
- **Redeploy a commit:** run the *Roll back production* workflow (next section) with that commit's SHA. Any green commit on `main` since the image pipeline started has its images in GHCR.
- **Never** edit production by hand in Render, and never turn on Render auto-deploy. Image-backed services only change through a deploy hook.

## 7. How to roll back

| Situation | What happens or what to do |
|---|---|
| A new instance fails its health check | Render never switches traffic to it, and the old version keeps serving (zero-downtime deploy). The deploy job then times out and rolls back. |
| The live smoke test fails after a deploy | **Automatic.** The deploy job redeploys the previous commit, smoke-tests it, and marks the run failed. |
| A problem is found later | GitHub → **Actions → Roll back production → Run workflow**, then paste the full SHA of the last good commit (Actions history, or the `production` environment page). It deploys that commit's images and runs the smoke test. |
| GitHub Actions is down | Render dashboard → service → **Events**, find the last good deploy, then **Rollback**. Do the API first, then the web app. |

**Database changes:** migrations only move forward. A rollback never runs a down-migration, so a migration must stay compatible with the previous release's code (additive changes only, as D-02 and D-36 require).

## 8. Monitoring

| What | Where |
|---|---|
| Uptime | [`.github/workflows/monitor.yml`](../.github/workflows/monitor.yml) runs the smoke test every hour. A failed run shows red under Actions and GitHub emails the workflow's owner. It can also be run by hand (**Run workflow**). |
| Health | Render checks `/health` (database reachable, migrations done) continuously and restarts an unhealthy instance. |
| Logs | Render → service → **Logs**. The backend writes structured JSON lines, each with an `X-Request-ID` that the API also returns to the browser (NFR-723). |
| Metrics | Render → service → **Metrics** (CPU, memory, requests, response times). |
| Deploy history | GitHub → `production` environment; Render → service → **Events**. |

The monitor runs hourly, not more often, because every check wakes the free-plan services, which share 750 free instance hours a month. GitHub does not guarantee scheduled runs. From 2026-12-03 to 2026-12-05 it ran the monitor only 6 times, so the monitor is an alert, not an availability measurement. NFR-721 is measured with `scripts/availability_check.py` during each scheduled window.

## 9. One-time setup: switch Render to the CI images

*Done on 2026-12-03. The first image deploy through the pipeline (the "Roll back production" workflow, run [47031360021](https://github.com/User340383/bodega/actions/runs/47031360021)) passed 12/12 live checks. These steps stay here for rebuilding the setup in a new Render account.*

The original services `bodega-backend` and `bodega-frontend` let Render build images from the Dockerfiles. Milestone 6 requires production to run the images CI builds. Render cannot change an existing service from a Git build to an image, so the Blueprint now defines two image-backed services, `bodega-api` and `bodega-web`, which reuse the same database. A repository admin with access to the Render account does this once:

1. **Merge the pull request** that adds the image pipeline. The push to `main` publishes `ghcr.io/user340383/bodega-backend` and `bodega-frontend` (tags `<sha>` and `latest`). The deploy job skips with a warning, because `PRODUCTION_API_URL` is not set yet.
2. **Make both packages public.** GitHub → profile → **Packages** → each package → **Package settings → Change visibility → Public**. Render then pulls them without credentials. The images contain no secrets, and the bundle and history are scanned.
3. **Create the services.** Render → **Blueprints** → the Bodega Blueprint → **Sync**, or **New → Blueprint** on this repository. Render creates `bodega-api` and `bodega-web` and keeps `bodega-db`. Enter the secret values when asked, copying them from the old services' **Environment** pages:
   - `APP_ACCESS_CODE`, `AI_API_KEY` and the `S3_*` values;
   - `FRONTEND_URL` = the new `bodega-web` URL;
   - `API_BASE_URL` = the new `bodega-api` URL.

   If a URL is not known yet, save the service, then set it and redeploy.
4. **Copy the new deploy hooks.** In each new service, open **Settings → Deploy Hook** and copy the URL. Save them in GitHub as the secrets `RENDER_DEPLOY_HOOK_BACKEND` and `RENDER_DEPLOY_HOOK_FRONTEND`, replacing the old values.
5. **Set the GitHub variables** `PRODUCTION_API_URL` and `PRODUCTION_WEB_URL` to the new public URLs, with no trailing slash. Optionally add the secret `SMOKE_ACCESS_CODE` (the access code) for the authenticated smoke check.
6. **Deploy once:** GitHub → **Actions → Roll back production → Run workflow** with the current `main` SHA, or merge any pull request. The run must end with "Deployed … and the smoke test passed".
7. **Clean up.** Update section 1 and the README with the new URLs. After the new services pass, suspend or delete the old `bodega-backend` and `bodega-frontend` services in Render, so only the CI images serve users.

## 10. Keeping the app up until final grades

- **Database plan.** `bodega-db` was moved from the free plan (which expires 30 days after creation) to *basic-256mb* on 2026-12-02, and `render.yaml` matches. The data is kept; it no longer expires.
- **Cold starts.** Free web services sleep after 15 minutes without traffic. The first request then takes about 30 to 60 seconds while the service wakes, and the API measured 27 s on 2026-11-30. The app still works, just slowly at first. The Starter plan for `bodega-api` removes the delay. Open the app a minute before any demo or grading session.
- **Instance hours.** The free services share 750 hours a month. Hourly monitoring plus normal use stays within that.

## 11. Performance note: backend worker processes (NFR-703)

NFR-703 asks for the analysis p95 to be at most 3.0 s with 5,000 records and 10 concurrent sessions. On the production images locally, the k6 load test measured **p95 1.07 s** (1.22 s with the API limited to 1 CPU) and the browser refresh-to-display **1.42 s** on the SRS 4G profile (`verification/data-storage-2026-11-30.txt`), and the record seeding was corrected on 2026-11-30 so all 5,000 records fall inside the analysis window. Running more uvicorn workers (`--workers N`) was investigated and **not adopted**:

- **The work is CPU-bound.** `GET /analysis` is a synchronous endpoint doing pandas and Python work in one process. Concurrent requests share that process's CPU under the GIL. Extra worker processes only help when the instance has spare cores. Render's free instance has 0.1 CPU and Starter 0.5 CPU, so a second worker adds memory and no speed. Only plans with 2 or more CPUs (Pro) could gain anything.
- **Several workers would break guarantees.**
  - The NFR-718 lockout counter lives in each process's memory, so N workers would allow 10 × N wrong codes.
  - Every worker runs `alembic upgrade head` and the retention sweep at startup, concurrently.
  - Both would first need to move into the database.
- **Decision:** one worker per instance. On the free plan the live p95 is limited by the 0.1-CPU allocation, not by the process count. The levers that would work are a larger instance, or caching each day's analysis until the next confirmation. Both are listed as future work.

## 12. Checking the production topology locally

`compose.prodcheck.yml` runs the production images on two origins (nginx bundle plus API with CORS), bound to `127.0.0.1`:

```sh
docker compose -f compose.prodcheck.yml up -d --build --wait
python scripts/prodcheck.py
python scripts/deploy_smoke.py --api http://127.0.0.1:8091 --web http://127.0.0.1:8090
docker compose -f compose.prodcheck.yml down
```

## 13. Turning on the AI provider

`render.yaml` sets `AI_PROVIDER=claude` (D-38). The live app still uses manual entry and Standard advice until the `AI_API_KEY` secret exists, so the secret is the on/off switch. Turning it on:

1. **Privacy check first (NFR-716).** The owner of the Anthropic account that issues the key ticks the account checklist in [privacy.md §3](privacy.md#3-provider-terms-nfr-716): Commercial Terms, no training opt-in or Development Partner Program, no custom retention. Without that, do not add the key.
2. **Create a key** in the Anthropic Console for that account. Optionally set a monthly spend limit for the workspace. Normal use costs cents a day.
3. **Add the secret.** Render → `bodega-api` → **Environment** → add `AI_API_KEY`. Check that `AI_PROVIDER` is `claude`, `AI_EXTRACTION_MODEL` is `claude-sonnet-5-5` and `AI_GUIDANCE_MODEL` is `claude-haiku-5-5`. Save; Render restarts the service with the same image.
4. **Check it.** Sign in to the live app, choose **Text** and paste `Bread 3 1.50`. The draft should show Bread, 3 and 1.50 without the "Demo mode" notice. On **Analysis**, advice from the AI shows no **Standard advice** label.
5. **Record the evaluation** (see [ai-feature.md §6](ai-feature.md#6-evaluation)) with the same key set as `AI_API_KEY` in a local shell:
   ```sh
   python scripts/live_ai_check.py                  # from the repository root
   cd backend
   python -m benchmarks.synthetic_set /tmp/bench
   python -m benchmarks.extraction_benchmark /tmp/bench --provider claude
   python -m benchmarks.guidance_benchmark --provider claude
   ```

**To turn it off:** delete `AI_API_KEY` (or set `AI_PROVIDER` to empty) and save. Captures then go straight to manual entry and advice to Standard advice; no redeploy of the images is needed. A provider outage needs no action: each capture falls back to manual entry on its own after at most two 30-second attempts.

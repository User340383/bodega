#!/usr/bin/env bash
# Deploys one commit's CI-built images to Render, smoke-tests the live app, and rolls back on failure.
#
#   bash scripts/render_deploy.sh <40-character git sha>
#
# Used by the "Deploy to Render" job in ci.yml (every green push to main) and by rollback.yml (manual).
# Render's image-backed services pull ghcr.io/<owner>/bodega-backend:<sha> and bodega-frontend:<sha>,
# the exact images the Production Images job built and tested. Nothing is rebuilt.
#
# Environment (names only; values are GitHub secrets and variables, never in the repository):
#   RENDER_DEPLOY_HOOK_BACKEND, RENDER_DEPLOY_HOOK_FRONTEND   secrets: Render deploy hook URLs
#   PRODUCTION_API_URL, PRODUCTION_WEB_URL                     variables: public service URLs
#   IMAGE_PREFIX                                               e.g. ghcr.io/user340383
#   SMOKE_ACCESS_CODE                                          optional secret: one authenticated read
set -euo pipefail

target="${1:-}"
if ! [[ "$target" =~ ^[0-9a-f]{40}$ ]]; then
  echo "::error::usage: render_deploy.sh <40-character git sha>"
  exit 2
fi

for name in RENDER_DEPLOY_HOOK_BACKEND RENDER_DEPLOY_HOOK_FRONTEND PRODUCTION_API_URL PRODUCTION_WEB_URL IMAGE_PREFIX; do
  if [ -z "${!name:-}" ]; then
    echo "::warning::$name is not configured; skipping the deploy. See docs/deployment.md, 'One-time setup'."
    exit 0
  fi
done

api="${PRODUCTION_API_URL%/}"
web="${PRODUCTION_WEB_URL%/}"

image() { echo "${IMAGE_PREFIX}/bodega-$1:$2"; }

deploy() {
  local sha="$1" service hook img encoded
  for service in backend frontend; do
    img="$(image "$service" "$sha")"
    # Fail before touching Render if CI never pushed this image (for example a rollback to an old commit).
    if ! docker manifest inspect "$img" > /dev/null 2>&1; then
      echo "::error::image $img does not exist in the registry"
      return 1
    fi
    if [ "$service" = backend ]; then hook="$RENDER_DEPLOY_HOOK_BACKEND"; else hook="$RENDER_DEPLOY_HOOK_FRONTEND"; fi
    encoded="$(jq -rn --arg v "$img" '$v|@uri')" || return 1
    # The hook URL already carries ?key=...; imgURL picks the exact image for an image-backed service.
    # `|| return 1` because set -e does not apply inside a function called from an `if`.
    curl -fsS -X POST "${hook}&imgURL=${encoded}" > /dev/null || { echo "::error::Render deploy hook failed for $service"; return 1; }
    echo "Render deploy triggered: $service <- $img"
  done
}

smoke() {
  python3 scripts/deploy_smoke.py --api "$api" --web "$web" --version "$1" --timeout "${SMOKE_TIMEOUT:-900}"
}

# The commit live now is the rollback target if the new one fails.
previous="$(curl -fsS -m 120 "$api/version" 2>/dev/null | jq -r '.version // empty' 2>/dev/null || true)"
echo "Live before deploy: ${previous:-unknown}"
echo "Deploying: $target"

if [ "$previous" = "$target" ]; then
  echo "This commit is already live; running the smoke test only."
  smoke "$target"
  exit $?
fi

if deploy "$target" && smoke "$target"; then
  echo "Deployed $target and the smoke test passed."
  {
    echo "### Deployed \`${target:0:12}\`"
    echo "- Frontend: $web"
    echo "- Backend: $api"
    echo "- Images: \`$(image backend "$target")\`, \`$(image frontend "$target")\`"
  } >> "${GITHUB_STEP_SUMMARY:-/dev/null}"
  exit 0
fi

echo "::error::Deploy of $target failed (missing image, deploy hook error, or failed smoke test)."
if [[ "$previous" =~ ^[0-9a-f]{40}$ ]]; then
  echo "Rolling back to $previous"
  if deploy "$previous" && smoke "$previous"; then
    echo "::error::Rolled back to $previous; production is healthy on the previous version."
    echo "### Deploy of \`${target:0:12}\` failed; rolled back to \`${previous:0:12}\`" >> "${GITHUB_STEP_SUMMARY:-/dev/null}"
  else
    echo "::error::Rollback to $previous also failed. Check the Render dashboard now."
  fi
else
  echo "::error::No previous version recorded, so no automatic rollback. Use Render's 'Rollback' on the last good deploy."
fi
exit 1

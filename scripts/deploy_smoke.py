"""Post-deployment smoke test of the live Render services (Milestone 6: smoke test after every deployment).

    python scripts/deploy_smoke.py --api https://<backend>.onrender.com --web https://<frontend>.onrender.com \
        [--version <git sha>] [--timeout 900]

Standard library only. With --version it first waits, up to --timeout seconds, until GET /version on
the API and /version.txt on the frontend both report that commit. This makes sure the new images are the
ones answering, since Render keeps the old instance serving until the new one passes its health check.
Without --version (the hourly monitor) it only waits for the free-plan services to wake up.

Then it checks that the app starts and its health check responds, plus the production settings a broken
deploy would lose: HTTPS redirect, HSTS, the SPA shell and routes, config.js pointing at the API, CORS,
and the access code. Set SMOKE_ACCESS_CODE to also make one read-only authenticated call.
Prints one line per check and exits 1 if any fails.
"""
import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request

RETRY_SECONDS = 10


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def fetch(url, method="GET", headers=None, follow=True, timeout=60):
    opener = urllib.request.build_opener() if follow else urllib.request.build_opener(NoRedirect)
    req = urllib.request.Request(url, method=method, headers={"User-Agent": "bodega-deploy-smoke", **(headers or {})})
    try:
        with opener.open(req, timeout=timeout) as response:
            return response.status, {k.lower(): v for k, v in response.headers.items()}, response.read()
    except urllib.error.HTTPError as error:
        return error.code, {k.lower(): v for k, v in error.headers.items()}, error.read()
    except (urllib.error.URLError, TimeoutError, ConnectionError) as error:
        return 0, {}, str(error).encode()


def live_versions(api, web):
    status, _, body = fetch(f"{api}/version", timeout=90)
    try:
        api_version = json.loads(body)["version"] if status == 200 else None
    except (ValueError, KeyError, TypeError):
        api_version = None
    status, _, body = fetch(f"{web}/version.txt", timeout=90)
    web_version = body.decode(errors="replace").strip() if status == 200 else None
    if web_version is not None and (not web_version or "<" in web_version):  # an image built before /version.txt
        web_version = None
    return api_version, web_version


def wait_until(predicate, timeout, describe):
    deadline = time.monotonic() + timeout
    while True:
        state = predicate()
        if state is True:
            return True
        if time.monotonic() >= deadline:
            print(f"TIMEOUT after {timeout} s waiting for {describe}; last seen: {state}")
            return False
        print(f"waiting for {describe}; now: {state}")
        time.sleep(RETRY_SECONDS)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--api", required=True, help="public backend URL")
    parser.add_argument("--web", required=True, help="public frontend URL")
    parser.add_argument("--version", help="Git commit that must be live before the checks run")
    parser.add_argument("--timeout", type=int, default=900, help="seconds to wait for the deploy (default 900)")
    args = parser.parse_args()
    api, web = args.api.rstrip("/"), args.web.rstrip("/")

    if args.version:
        def deployed():
            versions = live_versions(api, web)
            return True if versions == (args.version, args.version) else f"api={versions[0]} web={versions[1]}"
        if not wait_until(deployed, args.timeout, f"both services to report {args.version[:12]}"):
            return 1
    else:
        def awake():
            status = fetch(f"{api}/health", timeout=90)[0]
            return True if status == 200 else f"/health {status}"
        wait_until(awake, min(args.timeout, 300), "the API to wake up")

    results = []

    def check(name, ok, detail=""):
        results.append(ok)
        print(f"{'PASS' if ok else 'FAIL'}  {name}{f'  ({detail})' if detail else ''}")

    status, headers, body = fetch(f"{api}/health")
    check("API /health answers 200 {\"status\": \"ok\"}", status == 200 and body.strip() == b'{"status":"ok"}',
          f"{status} {body[:80]!r}")
    check("API sends HSTS", "max-age=" in headers.get("strict-transport-security", ""))
    api_version, web_version = live_versions(api, web)
    check("API and frontend run the same commit", api_version is not None and api_version == web_version,
          f"api={api_version} web={web_version}")

    status, headers, body = fetch(f"{web}/")
    check("Frontend serves the SPA shell", status == 200 and b'<div id="root">' in body, str(status))
    check("Frontend sends HSTS and nosniff", "max-age=" in headers.get("strict-transport-security", "")
          and headers.get("x-content-type-options") == "nosniff")
    status, _, body = fetch(f"{web}/analysis")
    check("Frontend serves client-side routes", status == 200 and b'<div id="root">' in body, str(status))
    status, _, body = fetch(f"{web}/config.js")
    check("config.js points the bundle at the API", status == 200 and f"apiBaseUrl: '{api}'".encode() in body,
          body.decode(errors="replace").strip()[:120])

    for name, base in (("API", api), ("Frontend", web)):
        if base.startswith("https://"):
            status, headers, _ = fetch("http://" + base[len("https://"):] + "/", follow=False)
            check(f"{name} redirects HTTP to HTTPS", status in (301, 302, 307, 308)
                  and headers.get("location", "").startswith("https://"), f"{status} {headers.get('location', '')}")

    status, _, body = fetch(f"{api}/api/v1/sales")
    try:
        code = json.loads(body)["error"]["code"]
    except (ValueError, KeyError, TypeError):
        code = None
    check("API refuses requests without the access code", status == 401 and code == "UNAUTHORIZED", str(status))
    preflight = {"Origin": web, "Access-Control-Request-Method": "POST",
                 "Access-Control-Request-Headers": "authorization,content-type"}
    _, headers, _ = fetch(f"{api}/api/v1/confirm", "OPTIONS", preflight)
    check("CORS allows the frontend origin", headers.get("access-control-allow-origin") == web,
          headers.get("access-control-allow-origin", "none"))
    _, headers, _ = fetch(f"{api}/api/v1/confirm", "OPTIONS", {**preflight, "Origin": "https://evil.example"})
    check("CORS refuses other origins", "access-control-allow-origin" not in headers)

    access_code = os.getenv("SMOKE_ACCESS_CODE", "").strip()
    if access_code:
        status, _, _ = fetch(f"{api}/api/v1/submissions", headers={"Authorization": f"Bearer {access_code}"})
        check("Authenticated read reaches the database (GET /api/v1/submissions)", status == 200, str(status))

    passed = sum(results)
    print(f"\n{passed}/{len(results)} checks passed against {web} and {api}")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())

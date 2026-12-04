"""NFR-721 availability measurement for one demonstration or grading window.

    python scripts/availability_check.py --api https://bodega-api-immu.onrender.com \
        --web https://bodega-web-7r8o.onrender.com --minutes 60 [--out docs/verification/availability-<date>.txt]

Standard library only. Every 5 minutes (the SRS 5 measurement rule) it checks that the API's /health
answers 200 {"status":"ok"} and the web app serves its shell, each within 30 seconds. A check succeeds
only if both pass. At the end it prints availability = successful checks / total checks; NFR-721
requires at least 99.0% across all scheduled windows. Start it a few minutes before the window so the
free-plan services are awake, and leave the terminal open.
"""
import argparse
import datetime as dt
import sys
import time
import urllib.error
import urllib.request

INTERVAL_SECONDS = 300
TIMEOUT_SECONDS = 30


def ok(url, expect):
    req = urllib.request.Request(url, headers={"User-Agent": "bodega-availability-check"})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT_SECONDS) as response:
            return response.status == 200 and expect in response.read()
    except (urllib.error.URLError, TimeoutError, ConnectionError):
        return False


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--api", required=True)
    parser.add_argument("--web", required=True)
    parser.add_argument("--minutes", type=int, required=True, help="length of the window")
    parser.add_argument("--out", help="also write the log to this file")
    args = parser.parse_args()
    api, web = args.api.rstrip("/"), args.web.rstrip("/")
    checks = max(1, args.minutes * 60 // INTERVAL_SECONDS)
    lines, passed = [], 0

    def log(text):
        print(text, flush=True)
        lines.append(text)

    log(f"NFR-721 availability window: {checks} checks every {INTERVAL_SECONDS // 60} min, {api} and {web}")
    for number in range(1, checks + 1):
        started = time.monotonic()
        stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
        success = ok(f"{api}/health", b'"ok"') and ok(f"{web}/", b'<div id="root">')
        passed += success
        log(f"{stamp}  check {number}/{checks}  {'OK' if success else 'FAILED'}")
        if number < checks:
            time.sleep(max(0.0, INTERVAL_SECONDS - (time.monotonic() - started)))
    availability = 100.0 * passed / checks
    log(f"Availability {availability:.1f}% ({passed}/{checks} checks); NFR-721 target 99.0%: "
        f"{'met' if availability >= 99.0 else 'NOT met'}")
    if args.out:
        with open(args.out, "w", encoding="utf-8") as handle:
            handle.write("\n".join(lines) + "\n")
    return 0 if availability >= 99.0 else 1


if __name__ == "__main__":
    sys.exit(main())

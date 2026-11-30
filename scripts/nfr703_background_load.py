"""NFR-703 background load: 9 owner sessions refresh GET /api/v1/analysis back to back for SECONDS
seconds against compose.prodcheck.yml, so that with scripts/nfr703_refresh_display.mjs the browser
is the 10th of the SRS's 10 concurrent sessions. Standard library only.

    python scripts/nfr703_background_load.py 600
"""
import json
import statistics
import sys
import threading
import time
import urllib.request
from datetime import datetime, timezone

SECONDS, SESSIONS = float(sys.argv[1]), 9
started = datetime.now(timezone.utc).isoformat(timespec='seconds')
stop = time.time() + SECONDS
times, errors = [], []


def session():
    while time.time() < stop:
        t = time.perf_counter()
        try:
            with urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8091/api/v1/analysis", headers={"Authorization": "Bearer prodcheck-access-code"}), timeout=60) as r:
                r.read()
                if r.status != 200:
                    errors.append(r.status)
        except Exception as e:
            errors.append(type(e).__name__)
        times.append(time.perf_counter() - t)


threads = [threading.Thread(target=session) for _ in range(SESSIONS)]
for t in threads:
    t.start()
for t in threads:
    t.join()
q = statistics.quantiles(times, n=20)[-1]
print(json.dumps({"sessions": SESSIONS, "startedUtc": started, "endedUtc": datetime.now(timezone.utc).isoformat(timespec='seconds'),
                  "backgroundRequests": len(times), "errors": len(errors), "p95": round(q, 3),
                  "median": round(statistics.median(times), 3)}))

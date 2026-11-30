"""NFR-703 supplement: per-stage timings of GET /api/v1/analysis inside the API container, on the
dataset scripts/prodcheck.py loaded (5,000 confirmed records, 100 items). Synthetic data only;
it rewrites that owner's snapshots for today, nothing else. Prints JSON: (median, p95) in ms.

    docker compose -f compose.prodcheck.yml up -d --build --wait
    python scripts/prodcheck.py
    docker compose -f compose.prodcheck.yml exec -T api python - 30 < scripts/db_operation_timings.py
"""
import json
import statistics
import sys
import time
from datetime import date, timedelta

from app import repository
from app.analysis import HISTORY_CALENDAR_DAYS, BaselineAnalyzer, build_analysis, snapshots
from app.main import NumberJSONResponse

N = int(sys.argv[1]) if len(sys.argv) > 1 else 30
as_of = date.today()
start = as_of - timedelta(days=HISTORY_CALENDAR_DAYS - 1)
records = repository.get_confirmed_sales_between(start, as_of)
result = build_analysis(records, as_of, start)
snaps = snapshots(result)


def med(fn):
    out = []
    for _ in range(N):
        started = time.perf_counter()
        fn()
        out.append((time.perf_counter() - started) * 1000)
    return round(statistics.median(out), 1), round(sorted(out)[int(0.95 * (len(out) - 1))], 1)


report = {"records": len(records), "snapshotRows": len(snaps), "trials": N,
          "fetch_ms": med(lambda: repository.get_confirmed_sales_between(start, as_of)),
          "build_analysis_ms": med(lambda: build_analysis(records, as_of, start)),
          "replace_baselines_ms": med(lambda: repository.replace_baselines(as_of, snaps)),
          "json_encode_ms": med(lambda: NumberJSONResponse(result)),
          "analyze_total_ms": med(lambda: BaselineAnalyzer().analyze(as_of, save_snapshots=True))}
print(json.dumps(report))

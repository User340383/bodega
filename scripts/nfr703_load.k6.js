// NFR-703 load test with k6 (COMP 425 Testing Expectations, Milestone 5 item 7: "One load test with
// k6 (or Locust) against your performance NFR").
//
// SRS v2.0 NFR-703: recalculate the baseline analysis within 3.0 s of a refresh request at the
// 95th percentile for a business with 5,000 confirmed sales records. SRS section 5 measurement
// conditions: "normal load" = up to 10 concurrent owner sessions, up to 5,000 confirmed records;
// percentile rule = at least 50 trials, p95 at or below the target. This script measures the server
// side (GET /api/v1/analysis); the "display" part is timed in a browser (docs/verification).
//
// setup() loads exactly 5,000 confirmed records through the real API (POST /api/v1/manual-entries,
// 28 dates x 100 items, synthetic) and refuses to run when the database holds any other records,
// so the dataset is exactly the one the requirement names. Use a fresh, disposable stack:
//
//   docker compose -f compose.prodcheck.yml down -v
//   docker compose -f compose.prodcheck.yml up -d --build --wait
//   docker run --rm -i --network bodega-prodcheck_default -e API_URL=http://api:8000 \
//     grafana/k6:0.54.0 run - < scripts/nfr703_load.k6.js
//
// Exit code 99 (thresholds failed) when p95 > 3.0 s or any request fails.
import http from 'k6/http'
import { check, fail } from 'k6'

const API = __ENV.API_URL || 'http://127.0.0.1:8091'
const AUTH = { headers: { Authorization: `Bearer ${__ENV.ACCESS_CODE || 'prodcheck-access-code'}`, 'Content-Type': 'application/json' } }
const RECORDS = 5000
const DAYS = 28
const ITEMS = 100
const PER_ENTRY = 100 // At most 100 rows per manual entry (M3 4.2).

export const options = {
  scenarios: {
    // 10 concurrent owner sessions share 50 refreshes: the SRS's normal load and minimum trials.
    refresh: { executor: 'shared-iterations', vus: 10, iterations: 50, maxDuration: '10m' },
  },
  thresholds: {
    // Only successful (2xx) responses are timed, so a fast error can never pass for a fast refresh.
    'http_req_duration{name:analysis,expected_response:true}': ['p(95)<=3000'],
    // ...and any failed request fails the run: 0% errors, every response checked.
    'http_req_failed{name:analysis}': ['rate==0'],
    'checks{name:analysis}': ['rate==1'],
    // The percentile rule needs at least 50 measured trials.
    'http_reqs{name:analysis}': ['count>=50'],
  },
  setupTimeout: '10m',
  summaryTrendStats: ['min', 'med', 'avg', 'p(95)', 'max', 'count'],
}

function uuid4() {
  const hex = [...Array(32)].map(() => Math.floor(Math.random() * 16).toString(16))
  hex[12] = '4'
  hex[16] = '89ab'[Math.floor(Math.random() * 4)]
  const s = hex.join('')
  return `${s.slice(0, 8)}-${s.slice(8, 12)}-${s.slice(12, 16)}-${s.slice(16, 20)}-${s.slice(20)}`
}

const isoDay = back => new Date(Date.now() - back * 86400000).toISOString().slice(0, 10)

export function setup() {
  const before = http.get(`${API}/api/v1/sales?start=${isoDay(365)}&end=${isoDay(0)}&limit=1`, AUTH)
  if (before.status !== 200) fail(`GET /sales returned ${before.status}; is the stack up and the access code right?`)
  if (before.json('total') !== 0) fail('The database already holds sales records. Use a fresh stack (down -v, then up).')
  const perDay = Math.ceil(RECORDS / DAYS)
  let made = 0
  for (let back = 1; back <= DAYS; back++) {
    const count = Math.min(perDay, RECORDS - made)
    for (let start = 0; start < count; start += PER_ENTRY) {
      const lines = []
      for (let line = start; line < Math.min(count, start + PER_ENTRY); line++) {
        lines.push({ itemName: `Item ${String(line % ITEMS).padStart(3, '0')}`, quantity: 1 + ((back + line) % 9), unitPrice: 1.25 })
      }
      const res = http.post(`${API}/api/v1/manual-entries`, JSON.stringify({ submissionId: uuid4(), saleDate: isoDay(back), lines }), AUTH)
      if (res.status !== 201) fail(`manual entry for ${isoDay(back)} returned ${res.status}: ${res.body}`)
    }
    made += count
  }
  const after = http.get(`${API}/api/v1/sales?start=${isoDay(365)}&end=${isoDay(0)}&limit=1`, AUTH)
  if (after.json('total') !== RECORDS) fail(`expected ${RECORDS} records, found ${after.json('total')}`)
  return { records: RECORDS }
}

export default function () {
  const res = http.get(`${API}/api/v1/analysis`, { ...AUTH, tags: { name: 'analysis' } })
  check(res, {
    'analysis 200': r => r.status === 200,
    // 5,000 records over 100 items: a complete analysis has one estimate per item.
    'analysis has all 100 items': r => r.status === 200 && r.json('estimates').length === ITEMS,
  }, { name: 'analysis' })
}

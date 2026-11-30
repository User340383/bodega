// NFR-703, the "display" half (SRS v2.0: "recalculate and display the baseline analysis within 3.0 s
// of a refresh request at the 95th percentile for a business with 5,000 confirmed sales records";
// percentile rule: at least 50 trials). Clicks "Refresh analysis" on /analysis 50 times and times
// click -> "Loading analysis" status removed -> next paint. THROTTLE=1 applies the SRS reference 4G
// profile (10/5 Mbps, 100 ms) and 4x CPU. Run it while scripts/nfr703_background_load.py keeps 9
// other sessions refreshing, for the SRS "normal load" of 10 concurrent sessions:
//
//   docker compose -f compose.prodcheck.yml up -d --build --wait && python scripts/prodcheck.py
//   python scripts/nfr703_background_load.py 600 &
//   docker run --rm --network bodega-prodcheck_default -e THROTTLE=0 -v "$PWD/scripts:/s:ro" -w /work //     mcr.microsoft.com/playwright:v1.49.1-noble sh -c "npm i -s playwright@1.49.1 && cp /s/nfr703_refresh_display.mjs . && node nfr703_refresh_display.mjs"
import net from 'node:net'
import { chromium } from 'playwright'
for (const [port, host, target] of [[8090, 'web', 8080], [8091, 'api', 8000]]) {
  net.createServer(c => { const u = net.connect(target, host); c.pipe(u).pipe(c); c.on('error', () => u.destroy()); u.on('error', () => c.destroy()) }).listen(port, '127.0.0.1')
}
const WEB = 'http://127.0.0.1:8090', TRIALS = 50, THROTTLE = process.env.THROTTLE === '1'
const browser = await chromium.launch()
const page = await browser.newPage({ viewport: { width: 412, height: 915 } })
const errors = []; page.on('pageerror', e => errors.push(String(e)))
// Every analysis response the page receives, so each trial can prove it displayed a fresh 200.
const analysisResponses = []
page.on('response', r => { if (new URL(r.url()).pathname === '/api/v1/analysis' && r.request().method() === 'GET') analysisResponses.push(r.status()) })
await page.goto(`${WEB}/login`); await page.fill('input[type=password]', 'prodcheck-access-code'); await page.press('input[type=password]', 'Enter')
await page.waitForURL(u => !u.pathname.startsWith('/login'))
if (THROTTLE) {
  const cdp = await page.context().newCDPSession(page)
  await cdp.send('Network.enable')
  await cdp.send('Network.emulateNetworkConditions', { offline: false, latency: 100, downloadThroughput: 10e6 / 8, uploadThroughput: 5e6 / 8 })
  await cdp.send('Network.setCacheDisabled', { cacheDisabled: true })
  await cdp.send('Emulation.setCPUThrottlingRate', { rate: 4 })
}
await page.goto(`${WEB}/analysis`)
await page.waitForSelector('button:has-text("Refresh analysis")')
await page.waitForFunction(() => !document.body.innerText.includes('Loading analysis'), null, { timeout: 60000 })
const items = await page.locator('.item-grid article').count()
if (items !== 100) throw new Error(`expected 100 item cards, found ${items}`)
const times = []
const startedUtc = new Date().toISOString()
for (let i = 0; i < TRIALS; i++) {
  const before = analysisResponses.length
  const seconds = await page.evaluate(() => new Promise((resolve, reject) => {
    const button = [...document.querySelectorAll('button')].find(b => b.textContent === 'Refresh analysis')
    const loadingShown = () => [...document.querySelectorAll('[role=status]')].some(e => e.textContent.includes('Loading analysis'))
    let seen = false
    const start = performance.now()
    const observer = new MutationObserver(() => {
      if (loadingShown()) { seen = true; return }
      if (seen) { observer.disconnect(); requestAnimationFrame(() => requestAnimationFrame(() => resolve(performance.now() - start))) }
    })
    observer.observe(document.body, { childList: true, subtree: true, characterData: true })
    setTimeout(() => reject(new Error('no refresh within 60 s')), 60000)
    button.click()
  })) / 1000
  // The timer stops when "Loading analysis" is removed, which React does in the same render that
  // swaps in the new response (the previous results stay visible, aria-busy, until then). A trial
  // counts only if that response was a 200 and the refreshed results, not an error, are shown.
  const fresh = analysisResponses.slice(before)
  const shown = await page.evaluate(() => ({
    busy: document.querySelector('.results-body')?.getAttribute('aria-busy'),
    stale: Boolean(document.querySelector('.results-body.is-stale')),
    alert: [...document.querySelectorAll('.results-dashboard > [role=alert]')].map(e => e.textContent),
    cards: document.querySelectorAll('.item-grid article').length,
  }))
  if (fresh.length !== 1 || fresh[0] !== 200 || shown.busy !== 'false' || shown.stale || shown.alert.length || shown.cards !== items) {
    throw new Error(`trial ${i + 1} did not display a fresh analysis: ${JSON.stringify({ fresh, ...shown })}`)
  }
  times.push(seconds)
}
const sorted = [...times].sort((a, b) => a - b)
const p95 = sorted[Math.ceil(0.95 * sorted.length) - 1], median = sorted[Math.floor(sorted.length / 2)]
console.log(JSON.stringify({ throttled: THROTTLE, startedUtc, endedUtc: new Date().toISOString(), trials: times.length, itemCards: items, analysisResponses200: analysisResponses.filter(x => x === 200).length, mean: +(times.reduce((a, b) => a + b, 0) / times.length).toFixed(3), min: +sorted[0].toFixed(3), p95: +p95.toFixed(3), median: +median.toFixed(3), max: +sorted.at(-1).toFixed(3), pass: p95 <= 3.0, pageErrors: errors }))
await browser.close()
process.exit(0)

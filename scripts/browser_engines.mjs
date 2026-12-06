// NFR-761: the core owner workflow in each browser engine, plus NFR-732 layout checks.
// Runs inside mcr.microsoft.com/playwright (Chromium, Firefox, WebKit) on the compose.prodcheck.yml
// network. A small TCP relay keeps the production origins (127.0.0.1:8090 SPA, :8091 API), so
// CORS and config.js behave exactly as in the production topology.
//
//   docker run --rm --network bodega-prodcheck_default -v "$PWD/scripts:/s:ro" -w /work \
//     mcr.microsoft.com/playwright:v1.49.1-noble sh -c "npm i -s playwright@1.49.1 && cp /s/browser_engines.mjs . && node browser_engines.mjs"
//
// Engines are the Playwright builds of Chromium, Firefox and WebKit (the Safari engine) on Linux;
// device rows emulate an Android Chrome and an iPhone Safari viewport and user agent. These are not
// the branded desktop browsers or physical phones that NFR-761 names.
//
// Branded desktop browsers: CHANNELS=chrome,msedge runs the same workflow in the Google Chrome and
// Microsoft Edge installed on the host (Playwright `channel`), against the stack's published ports.
// Run it on the host, not in the container (no browser download is needed). The Playwright release
// must support the installed browsers: 1.49.1 cannot launch Edge 158, 1.65.2 runs Chrome and Edge 158.
//
//   docker compose -f compose.prodcheck.yml up -d --build --wait
//   npm i playwright@1.65.2 && CHANNELS=chrome,msedge node scripts/browser_engines.mjs
import net from 'node:net'
import { chromium, devices, firefox, webkit } from 'playwright'

const CHANNELS = (process.env.CHANNELS || '').split(',').filter(Boolean)
const BRANDED = { chrome: 'Google Chrome (desktop, branded)', msedge: 'Microsoft Edge (desktop, branded)' }

// In the container the relay keeps the production origins; on the host the stack already serves them.
for (const [port, host, target] of CHANNELS.length ? [] : [[8090, 'web', 8080], [8091, 'api', 8000]]) {
  net.createServer(client => {
    const upstream = net.connect(target, host)
    client.pipe(upstream).pipe(client)
    client.on('error', () => upstream.destroy()); upstream.on('error', () => client.destroy())
  }).listen(port, '127.0.0.1')
}

const WEB = 'http://127.0.0.1:8090'
const CODE = 'prodcheck-access-code'
const RUNS = CHANNELS.length ? CHANNELS.map(channel => [BRANDED[channel] || channel, chromium,
  { viewport: { width: 1280, height: 900 } }, { channel }]) : [
  ['Chromium (desktop)', chromium, { viewport: { width: 1280, height: 900 } }],
  ['Firefox (desktop)', firefox, { viewport: { width: 1280, height: 900 } }],
  ['WebKit / Safari engine (desktop)', webkit, { viewport: { width: 1280, height: 900 } }],
  ['Android Chrome emulation (Pixel 7)', chromium, devices['Pixel 7']],
  ['iOS Safari emulation (iPhone 14)', webkit, devices['iPhone 14']],
]

async function layout(page) {
  return page.evaluate(() => {
    const visible = el => { const r = el.getBoundingClientRect(); return r.width > 0 && r.height > 0 && !el.closest('.sr-only, svg') }
    const small = [...document.querySelectorAll('button, a[href], input:not([type=hidden]), textarea, [role=tab]')]
      .filter(visible).filter(el => !el.classList.contains('skip-link'))
      .map(el => ({ el, r: (el.type === 'checkbox' && el.closest('label') ? el.closest('label') : el).getBoundingClientRect() }))
      .filter(({ r }) => r.width < 43.5 || r.height < 43.5)
      .map(({ el, r }) => `${el.tagName.toLowerCase()}[${el.type || ''}] "${(el.textContent || '').trim().slice(0, 20)}" ${Math.round(r.width)}x${Math.round(r.height)}`)
    const text = [...document.querySelectorAll('p, li, td, label, button, input, dd, dt')].filter(visible)
      .filter(el => parseFloat(getComputedStyle(el).fontSize) < 16).length
    return { overflow: document.documentElement.scrollWidth - window.innerWidth, smallTargets: small, smallText: text }
  })
}

// The last `count` business dates (APP_TIMEZONE of the prodcheck stack), oldest first, as YYYY-MM-DD.
function businessDays(count) {
  const today = new Intl.DateTimeFormat('en-CA', { timeZone: 'America/Santo_Domingo' }).format(new Date())
  const noon = Date.parse(`${today}T12:00:00Z`)
  return Array.from({ length: count }, (_, i) => new Date(noon - (count - 1 - i) * 86400000).toISOString().slice(0, 10))
}

const results = []
for (const [name, engine, options, launch = {}] of RUNS) {
  const steps = {}
  const errors = []
  const browser = await engine.launch(launch)
  // The owner's device shares the business timezone (APP_TIMEZONE); the container runs in UTC.
  const page = await (await browser.newContext({ ...options, timezoneId: 'America/Santo_Domingo' })).newPage()
  page.on('pageerror', error => errors.push(String(error)))
  const step = async (label, fn) => { try { await fn(); steps[label] = 'pass' } catch (error) { steps[label] = `FAIL: ${String(error).split('\n')[0].slice(0, 140)}` } }
  await step('sign in (NFR-718)', async () => {
    await page.goto(`${WEB}/login`)
    await page.fill('input[type=password]', CODE)
    await page.click('button:has-text("Sign in")')
    await page.waitForURL(/\/capture/)
  })
  await step('manual entry (UC3, FR-104)', async () => {
    await page.click('role=tab[name="Enter manually"]')
    const cells = page.locator('.manual-entry td input')
    await cells.nth(0).fill('Engine bread'); await cells.nth(1).fill('2.5'); await cells.nth(2).fill('1.20')
    await page.click('button:has-text("Save sales")')
    await page.waitForSelector('text=Sales saved.')
  })
  await step('text capture, verify and confirm (UC2, UC4)', async () => {
    await page.click('role=tab[name="Text"]')
    await page.fill('#sales-text', 'Engine milk 2 1.25')
    await page.click('button:has-text("Read text")')
    await page.waitForURL(/\/review\//)
    await page.waitForSelector('section[aria-labelledby="draft-heading"] tbody tr')
    for (const box of await page.locator('label.verification input[type=checkbox]').all()) await box.check()
    await page.click('button:has-text("Confirm sales")')
    await page.waitForSelector('text=Sales saved.')
  })
  await step('history shows confirmed sales (UC5)', async () => {
    await page.goto(`${WEB}/history`)
    await page.waitForSelector('text=Engine bread')
    await page.waitForSelector('text=Engine milk')
  })
  await step('seven days of sales give an estimate and advice (UC7, UC8, UC9; FR-401-406, FR-501)', async () => {
    // One item on each of the last 7 business days, so its latest 7 logged days are exactly these
    // whatever else the database holds: average 3.0, suggested stock ceil(3 x 7) = 21.
    await page.goto(`${WEB}/capture`)
    await page.click('role=tab[name="Enter manually"]')
    for (const day of businessDays(7)) {
      await page.fill('.manual-entry input[type=date]', day)
      const cells = page.locator('.manual-entry td input')
      await cells.nth(0).fill('Engine flour'); await cells.nth(1).fill('3'); await cells.nth(2).fill('1.00')
      await page.click('button:has-text("Save sales")')
      await page.waitForSelector('text=Sales saved.')
      await page.click('button:has-text("Enter more sales")')
    }
    await page.goto(`${WEB}/analysis`)
    const card = page.locator('article', { has: page.locator('h4', { hasText: /^Engine flour$/ }) })
    await card.waitFor()
    // Off-screen cards are painted only when they scroll into view (content-visibility, NFR-704),
    // so read the figures as the owner would see them: scroll to the card and wait until they are
    // painted (WebKit renders skipped content on the next frame). Never painted = still a failure.
    await card.scrollIntoViewIfNeeded()
    await page.waitForFunction(el => [...el.querySelectorAll('dd')].every(dd => dd.innerText.trim() !== ''),
      await card.elementHandle(), { timeout: 10000 })
    const figures = (await card.locator('dd').allInnerTexts()).map(text => text.trim())
    if (figures[0] !== '21' || figures[1] !== '3.0') throw new Error(`card shows ${JSON.stringify(figures)}`)
    await page.click('button:has-text("Get restocking advice")')
    await page.waitForSelector('.guidance-result .stock-notice', { timeout: 20000 })
    if (!(await page.locator('.guidance-source').innerText()).startsWith('Source:')) throw new Error('advice has no source label')
  })
  const sizes = {}
  await step('layout at this viewport (NFR-732)', async () => {
    for (const path of ['/capture', '/history', '/analysis', '/drafts']) {
      await page.goto(`${WEB}${path}`); await page.waitForLoadState('networkidle')
      const m = await layout(page)
      sizes[path] = m
      if (m.overflow > 0 || m.smallTargets.length || m.smallText) throw new Error(`${path} ${JSON.stringify(m)}`)
    }
  })
  await step('delete all data with typed DELETE (UC6, AC-21)', async () => {
    await page.goto(`${WEB}/history`)
    await page.click('button:has-text("Delete all data")')
    await page.fill('input[autocomplete=off] >> nth=-1', 'DELETE')
    await page.click('form.confirm-delete button.danger')
    await page.waitForSelector('text=/\\d+ records? deleted/')
  })
  await step('empty dashboard leads to Capture, still signed in (FR-602)', async () => {
    await page.goto(`${WEB}/analysis`)
    await page.waitForSelector('text=No sales are saved for these dates yet')
    await page.click('.results-empty a:has-text("Capture sales")')
    await page.waitForURL(/\/capture$/)
    await page.waitForSelector('role=heading[name="Capture sales"]')
  })
  await step('empty history leads to Capture without a page reload (FR-303)', async () => {
    await page.goto(`${WEB}/history`)
    await page.waitForSelector('text=No confirmed sales in these dates.')
    await page.evaluate(() => { window.__sameDocument = true })  // Lost on a full page load.
    await page.click('section[aria-labelledby="history-heading"] a:has-text("Capture sales")')
    await page.waitForURL(/\/capture$/)
    await page.waitForSelector('role=heading[name="Capture sales"]')
    if (!(await page.evaluate(() => window.__sameDocument === true))) throw new Error('Capture sales reloaded the page')
  })
  results.push({ browser: name, version: browser.version(), steps, layout: sizes, pageErrors: errors })
  await browser.close()
}
const failed = results.filter(r => r.pageErrors.length || Object.values(r.steps).some(v => v !== 'pass'))
console.log(JSON.stringify({ results, failed: failed.map(r => r.browser) }, null, 2))
process.exit(failed.length ? 1 : 0)

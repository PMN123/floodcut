// Optional full-stack check. Start the local demo first and make Playwright
// available to Node. No external tiles or changes to the store are needed.
const { chromium } = require('playwright')
const assert = require('node:assert/strict')

const url = new URL(process.argv[2] || 'http://127.0.0.1:5173/')
const loopback = (u) => ['127.0.0.1', 'localhost', '[::1]'].includes(u.hostname)
assert.ok(loopback(url) && url.protocol === 'http:', 'Use a local HTTP demo URL')

async function check(page) {
  const errors = []
  page.on('pageerror', (e) => errors.push(e.message))
  page.on('response', (r) => {
    if (r.status() >= 400) errors.push(r.url())
  })
  await page.route(/^https?:/, (route) => {
    const u = new URL(route.request().url())
    if (!loopback(u)) {
      errors.push('Unexpected external request to ' + u.hostname)
      return route.abort()
    }
    if (u.searchParams.has('onRoute')) errors.push('Callback leaked into query')
    return route.continue()
  })
  page.setDefaultTimeout(8000)
  const button = (name) => page.getByRole('button', { name, exact: typeof name === 'string' })
  const visible = (selector, hasText) => page.locator(selector).filter({ hasText }).first().waitFor()
  const region = (id) => page.getByLabel('Region', { exact: true }).selectOption(id)
  const noOverflow = async (width) => {
    await page.setViewportSize({ width, height: 850 })
    assert.ok(
      await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
      'Horizontal overflow at width ' + width,
    )
  }

  await page.goto(url.href)
  await visible('.route-summary', '19:03')
  await button(/Map evidence for River Rd/).waitFor()
  assert.equal(await page.locator('.card').count(), 9)
  const first = page.locator('.card').filter({ hasText: 'River Rd' }).first()
  await first.focus()
  await page.keyboard.press('Enter')
  await visible('dialog', '14 ft')
  await page.keyboard.press('Escape')
  await page.locator('dialog').waitFor({ state: 'detached' })
  assert.ok(await first.evaluate((el) => document.activeElement === el), 'Return focus to the initiating card')

  await button(/^\+6h/).click()
  await visible('.board-heading', '3 of 9')
  await button('Compare routes →').click()
  await visible('.route-summary', '10 min')
  await button(/^\+12h/).click()
  await visible('.route-summary', 'No ground route')
  await button(/Without closures/).click()
  await visible('.route-summary', 'Baseline')
  await button('Facilities').click()
  await visible('tr', '19:15')
  await button('Sources').click()
  await visible('.pane', 'Source registry')
  await button('Overview').click()
  await button('Reset').click()
  await button('Test +3 ft rise').click()
  await visible('.card', 'Flooded')
  await button('Export briefing').click()
  await visible('dialog .md', /3(?:\.0)? ft/)
  await button('Close briefing').click()
  await button('Reset').click()

  // The replay clock advances but its forecast cannot extend past hour 24.
  await button(/^\+24h/).click()
  await visible('.board-heading', '9 of 9')
  await button('Replay').click()
  await visible('.horizons', '12:15')
  await button('Pause').click()
  assert.equal(await button(/^\+24h/).count(), 0)
  await button('Reset').click()

  for (const width of [1024, 768, 390, 320]) await noOverflow(width)
  await region('monroe_in')
  await visible('.strip', '10 of 12')
  await visible('.strip', '547.67 ft')
  await noOverflow(320)
  await page.locator('.card').first().click()
  await visible('dialog', '2026-07-14 19:25 UTC')
  await page.keyboard.press('Escape')

  // Simulate a delayed empty store without touching real observations.
  let release
  const gate = new Promise((resolve) => {
    release = resolve
  })
  await page.route(/monroe_in\/live$/, async (route) => {
    const response = await route.fetch()
    const data = await response.json()
    const cards = data.cards.map((c) => ({ ...c, observed: null, status: 'unknown', observed_ts: null }))
    await gate
    await route.fulfill({ json: { ...data, cards, observations: {}, flooding: 0 } })
  })
  await button('Latest').click()
  await visible('.loading', /latest/)
  assert.doesNotMatch(await page.locator('body').innerText(), /547\.67/, 'Recorded levels under latest label')
  release()
  await visible('.strip', 'No recent reading')
  assert.doesNotMatch(await page.locator('.strip').innerText(), /0 of 12/)
  await button('14 Jul 2026').click()
  await visible('.strip', '10 of 12')
  await region('erwin_tn')
  await visible('.route-summary', '19:03')

  // A missing timeline must block the mismatched cards. Retrying should
  // recover at the requested horizon without restarting the whole app.
  await page.route(/\/timeline\?/, (route) => route.abort(), { times: 1 })
  await button(/^\+6h/).click()
  await button('Retry connection').click()
  await visible('.board-heading', '3 of 9')
  assert.deepEqual(errors, [])
}

async function run() {
  const browser = await chromium.launch({ args: ['--enable-unsafe-swiftshader'] })
  try {
    await check(await browser.newPage({ serviceWorkers: 'block' }))
    console.log(
      'Passed offline replay, routes, keyboard, export, recording, empty-store, layout and retry checks.',
    )
  } finally {
    await browser.close()
  }
}
run().catch((error) => {
  console.error(error)
  process.exitCode = 1
})

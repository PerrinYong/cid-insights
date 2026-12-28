// Exercise the built SPA with an isolated Tracker double. All external traffic is intercepted.
import assert from 'node:assert/strict'
import { chromium, devices } from '@playwright/test'
import { build, preview } from 'vite'
import { randomUUID } from 'node:crypto'
import { readFile } from 'node:fs/promises'
import { execFileSync } from 'node:child_process'

// Offline test identifiers never select a real Website. Do not serve this build externally.
const scriptFile = process.env.CID_TEST_TRACKER_FILE
const captured = scriptFile && await readFile(scriptFile, 'utf8')
process.env.CID_FORMAMI_STAGING_ID = randomUUID()
process.env.CID_FORMAMI_VERSION = execFileSync('git', ['rev-parse', '--short', 'HEAD'], { encoding: 'utf8' }).trim()
const config = { mode: 'formami-offline' }
await build({ ...config, logLevel: 'warn' })
const server = await preview({ ...config, preview: { host: '127.0.0.1', strictPort: true } })
const baseURL = server.resolvedUrls.local[0]
const browser = await chromium.launch()
const tracker = `
  const config = document.currentScript.dataset
  const sanitize = window[config.beforeSend]
  window.formami = {
    async track(transform) {
      const row = sanitize('event', transform({website: config.websiteId, url: location.href,
        title: document.title, referrer: document.referrer}))
      if (row) window.samples.push(row)
    }
  }`
try {
  const scenarios = captured ? ['auto', 'mobile'] : ['auto', 'mobile', 'dnt', 'gpc', 'denied', 'withdrawn', 'late', 'offline', '429', '503', 'timeout']
  for (const scenario of scenarios) {
    const context = await browser.newContext({ baseURL, serviceWorkers: 'block', ...(scenario === 'mobile' ? devices['Pixel 7'] : {}) })
    const page = await context.newPage()
    const errors = []
    page.on('pageerror', () => errors.push('page error'))
    await page.addInitScript(mode => {
      window.samples = []
      if (mode === 'dnt') Object.defineProperty(navigator, 'doNotTrack', { value: '1' })
      if (mode === 'gpc') Object.defineProperty(navigator, 'globalPrivacyControl', { value: true })
      if (['denied', 'withdrawn'].includes(mode)) {
        const key = 'cid-insights:staging:analytics:v1'
        if (!localStorage.getItem(key)) localStorage.setItem(key, mode)
      }
    }, scenario)
    let loads = 0
    let sends = 0
    let started
    const loading = new Promise(resolve => { started = resolve })
    let release
    const delayed = new Promise(resolve => { release = resolve })
    await context.route('**/*', async route => {
      const url = new URL(route.request().url())
      if (url.origin === new URL(baseURL).origin) return route.continue()
      if (captured && url.href === 'https://umami.seetheforest.net/api/send') {
        sends++
        const { payload, type } = route.request().postDataJSON()
        if (type !== 'event' || route.request().headers().authorization) errors.push('unexpected event or auth')
        await page.evaluate(row => window.samples.push(row), payload)
        return route.fulfill({ json: {}, headers: { 'Access-Control-Allow-Origin': '*' } })
      }
      if (url.href !== 'https://umami.seetheforest.net/script.js') {
        errors.push('unexpected network')
        return route.abort()
      }
      loads++
      started()
      if (scenario === 'offline') return route.abort('internetdisconnected')
      if (scenario === '429' || scenario === '503') return route.fulfill({ status: Number(scenario) })
      if (scenario === 'late') await delayed
      return route.fulfill({ contentType: 'application/javascript', body: scenario === 'timeout'
        ? 'window.formami={track:()=>new Promise(()=>{})}' : captured || tracker })
    })
    const zh = scenario === 'mobile'
    await page.goto(zh ? '/' : '/en/projects?utm_medium=email&ref=private#private', { waitUntil: 'domcontentloaded' })
    const privacy = page.locator('.privacy summary')
    await privacy.waitFor()
    if (['dnt', 'gpc', 'denied', 'withdrawn'].includes(scenario)) {
      await privacy.click()
      await page.locator('.nav-links a[href$="/reports"]').click()
      await page.waitForURL(/\/reports$/)
      await page.locator('main h1').waitFor()
      assert.equal(loads + sends, 0)
    }
    if (scenario === 'dnt' || scenario === 'gpc') {
      assert.equal(await page.locator('.privacy button').count(), 0)
    } else {
      if (scenario === 'denied' || scenario === 'withdrawn') {
        await page.getByRole('button', { name: 'Turn on analytics' }).click()
      }
      await Promise.race([loading, page.waitForTimeout(3000)])
      assert.ok(loads > 0)
      if (scenario === 'auto' || zh) {
        await page.waitForFunction(() => window.samples.length >= 2)
        assert.equal(await page.evaluate(() => localStorage.getItem('cid-insights:staging:analytics:v1')), null)
        assert.equal(await page.evaluate(() => window.samples.find(row => !row.name).url), zh ? '/' : '/en/projects')
      }
      if (!await page.locator('.privacy').evaluate(element => element.open)) await privacy.click()
      if (['offline', '429', '503'].includes(scenario)) {
        await page.waitForFunction(() => !document.querySelector('script[data-analytics-provider]'))
      }
      if (scenario === 'auto' || zh) {
        assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1), true)
        if (!zh) {
          const startedAt = Date.now()
          await page.getByRole('searchbox').fill('javascript')
          await page.getByRole('searchbox').press('Enter')
          await page.waitForURL(/q=javascript/)
          await page.locator('.en-edition article a').first().waitFor()
          const readyAt = Date.now()
          const download = page.waitForEvent('download')
          await page.getByRole('button', { name: 'Export results as CSV' }).click()
          await download
          console.log('Synthetic search and CSV (ms)', readyAt - startedAt, Date.now() - readyAt)
          await page.locator('.en-edition article a').first().click()
          await page.waitForFunction(() => window.samples.some(row => row.url === '/en/projects/detail'))
          await page.locator('.en-body h2:has-text("Who it serves")').waitFor()
          await page.keyboard.press('PageDown')
          await page.waitForFunction(() => window.samples.some(row =>
            row.data.page_key === 'en:project' && row.data.active_ms >= 10000))
        }
        const samples = await page.evaluate(() => window.samples)
        assert.equal(samples.filter(row => !row.name).length, zh ? 1 : 2)
        assert.ok(samples.some(row => row.name === 'page_summary'))
        if (!zh) assert.ok(samples.some(row => row.name === 'download_clicked'))
        assert.doesNotMatch(JSON.stringify(samples), /javascript|private|project-|\?|#|event_id|authorization/i)
        assert.ok(samples.every(row => !row.id && row.data.synthetic && row.data.run_id && row.website === process.env.CID_FORMAMI_STAGING_ID))
        assert.equal(loads, 1)
      }
      if (scenario !== 'late') {
        await page.locator('.nav-links a[href$="/reports"]').click()
        await page.waitForURL(/\/reports$/)
        await page.locator('main h1').waitFor()
        if (scenario === 'auto' || zh) {
          await page.locator('.nav-actions a[href$="/about"]').click()
          await page.waitForURL(/\/about$/)
          await page.locator('a[href="https://perrinyong.com/"]').evaluate(a => {
            a.addEventListener('click', event => event.preventDefault(), { once: true })
            a.click()
          })
          await page.waitForFunction(() => window.samples.some(row =>
            row.name === 'outbound_link_clicked' && row.data.link_category === 'author'))
        }
      }
      if (scenario === 'timeout') await page.waitForTimeout(2100)
      assert.ok(loads >= 1)
      const revoke = page.getByRole('button', { name: zh ? '关闭统计并刷新' : 'Turn off analytics and reload' })
      await revoke.waitFor()
      if (['offline', '429', '503'].includes(scenario)) {
        await page.waitForFunction(() => !document.querySelector('script[data-analytics-provider]'))
        assert.ok(loads >= 2)
      }
      const before = loads
      const sentBefore = sends
      await Promise.all([page.waitForEvent('load'), revoke.click().then(release)])
      await privacy.waitFor()
      assert.equal(await page.evaluate(() => localStorage.getItem('cid-insights:staging:analytics:v1')), 'withdrawn')
      await page.locator('.nav-links a[href$="/analytics"]').click()
      await page.waitForURL(/\/analytics$/)
      assert.equal(loads, before)
      assert.equal(sends, sentBefore)
      assert.equal(await page.evaluate(() => window.samples.length), 0)
    }
    assert.deepEqual(errors, [])
    await context.close()
    console.log('PASS', scenario)
  }
} finally {
  await browser.close()
  await server.close()
}

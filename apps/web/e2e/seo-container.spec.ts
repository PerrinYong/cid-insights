import { expect, test } from '@playwright/test'

const origin = 'http://127.0.0.1:43881'
test.skip(process.env.CID_WEB_BASE_URL !== origin, 'Requires the local SEO test containers')

test('first response remains readable without scripts and through a failed Vue data request', async ({ browser, page }) => {
  const reader = await browser.newPage({ javaScriptEnabled: false, viewport: page.viewportSize()! })
  try {
    await reader.goto(origin + '/')
    await expect(reader.locator('main h1')).toHaveText('项目总览')
    const project = reader.locator('main a[href^="/projects/"]').first()
    const name = await project.innerText()
    await project.click()
    await expect(reader.locator('main h1')).toHaveText(name)
    await expect(reader.locator('main p').first()).not.toBeEmpty()
    expect(await reader.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(1)
  } finally {
    await reader.close()
  }
  await page.route('**/documents/overview.json', route => route.fulfill({ status: 503 }))
  await page.goto('/')
  await expect(page.locator('main')).toHaveCount(1)
  await expect(page.getByRole('alert')).toBeVisible()
  await expect(page.locator('.cid-summary h1')).toHaveText('项目总览')
  await page.unroute('**/documents/overview.json')
  await page.getByRole('button', { name: '重新加载数据' }).click()
  await expect(page.locator('.hero h1')).toHaveText('项目总览')
  await expect(page.locator('.cid-summary')).toHaveCount(0)
})

test('raw HTML and Vue agree on the public release, headings and metadata', async ({ page, request }) => {
  test.setTimeout(120_000)
  const current = await (await request.get('/api/v1/web-releases/current')).json()
  const root = '/api/v1/web-releases/' + current.release_id + '/documents/'
  const documentJson = async (path: string) => (await request.get(root + path + '.json')).json()
  const project = (await documentJson('projects/pages/001')).projects[0]
  const report = (await documentJson('macro-reports/index')).reports.find((row: { report_type: string }) => row.report_type !== 'weekly')
  const signals = (await documentJson('analytics/signals/index')).signals
  const strong = signals.find((row: { evidence_grade: string }) => row.evidence_grade === 'strong')
  const watch = signals.find((row: { evidence_grade: string }) => row.evidence_grade === 'watch')
  const paths = [
    '/', '/projects', '/analytics', '/analytics/overview', '/analytics/monthly', '/analytics/trends',
    '/analytics/relationships', '/analytics/research/charts', '/reports', '/projects?page=2',
    '/analytics/research/charts?page=2', '/projects/' + project.project_id, '/reports/' + report.report_id,
    '/analytics/trends/' + strong.insight_id, '/analytics/trends/' + watch.insight_id,
    '/reports?type=monthly', '/projects?q=example', '/analytics/relationships/associations',
    '/analytics/research/metric-definitions',
  ]
  const requests: string[] = []
  page.on('request', req => {
    if (req.url().includes('/api/v1/web-releases/')) requests.push(req.url())
  })
  await page.addInitScript(() => {
    localStorage.setItem('cid-theme', 'dark')
    localStorage.setItem('cid-insights-current-release', '{"release_id":"web-release-old","data_version":"data-old"}')
  })
  for (const path of paths) {
    const response = await page.goto(path)
    expect(response?.status(), path).toBe(200)
    const raw = await response!.text()
    const initial = await page.evaluate(html => {
      const doc = new DOMParser().parseFromString(html, 'text/html')
      return {
        title: doc.title, h1: doc.querySelector('h1')?.textContent, release: doc.documentElement.dataset.cidRelease,
        canonical: doc.querySelector('link[rel=canonical]')?.getAttribute('href') || '',
        robots: doc.querySelector('meta[name=robots]')?.getAttribute('content'),
        description: doc.querySelector('meta[name=description]')?.getAttribute('content'),
      }
    }, raw)
    expect(initial.release, path).toBe(current.release_id)
    const excluded = path.includes(watch.insight_id) || /[?](q|type)=|associations|metric-definitions/.test(path)
    expect(initial.canonical, path).toBe(excluded ? '' : origin + path)
    expect(initial.robots?.startsWith('noindex'), path).toBe(excluded)
    await expect(page.locator('.cid-summary'), path).toHaveCount(0, { timeout: 12_000 })
    await expect(page.locator('#main-content h1'), path).toHaveText(initial.h1!, { timeout: 12_000 })
    await expect(page.locator('h1')).toHaveCount(1)
    await expect(page).toHaveTitle(initial.title)
    await expect(page.locator('meta[name=description]')).toHaveAttribute('content', initial.description!)
    await expect(page.locator('meta[name=robots]')).toHaveAttribute('content', initial.robots!)
    await expect(page.locator('meta[property="og:title"]')).toHaveAttribute('content', initial.title)
    await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark')
    const canonical = page.locator('link[rel=canonical]')
    if (excluded) await expect(canonical).toHaveCount(0)
    else await expect(canonical).toHaveAttribute('href', origin + path)
    expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth), path).toBeLessThanOrEqual(1)
  }
  expect(requests.length).toBeGreaterThan(0)
  expect(requests.every(url => url.includes('/' + current.release_id + '/'))).toBeTruthy()
})

test('cold navigation, pagination, old URLs and real error responses', async ({ page, request }) => {
  for (const path of ['/missing', '/projects/project-invalid', '/reports/macro-report-invalid',
    '/analytics/trends/insight-invalid', '/analytics/research/not-valid', '/projects?page=0',
    '/projects?page=999999', '/analytics/research/charts?page=999999']) {
    for (const method of ['GET', 'HEAD']) {
      const response = await request.fetch(path, { method })
      expect(response.status(), path).toBe(404)
      expect(response.headers()['x-robots-tag']).toBe('noindex')
      if (method === 'GET') expect(await response.text()).not.toContain('type="module"')
    }
  }
  for (const [path, expected] of [
    ['/discover/?q=test', '/projects?analysis=approved&q=test'],
    ['/insights/trends/?utm_source=x', '/analytics/trends?utm_source=x'],
    ['/data/research/charts?page=2', '/analytics/research/charts?page=2'],
  ] as const) {
    const response = await request.get(path, { maxRedirects: 0 })
    expect(response.status()).toBe(301)
    expect(response.headers().location).toBe(expected)
  }
  for (const path of ['/projects', '/analytics/research/charts']) {
    await page.goto(path)
    const next = page.locator('#main-content a[rel=next]')
    await expect(next).toHaveAttribute('href', path + '?page=2')
    await next.click()
    await expect(page).toHaveURL(origin + path + '?page=2')
    await expect(page.locator('#main-content a[rel=prev]')).toHaveAttribute('href', path)
    await page.goBack()
    await expect(page).toHaveURL(origin + path)
    await expect(next).toHaveAttribute('href', path + '?page=2')
  }
})

test('English deep links render the same head and content before and after Vue', async ({ request, page }) => {
  test.setTimeout(120_000)
  const release = (await (await request.get('/api/v1/web-releases/current')).json()).release_id
  const read = async (key: string) => (await request.get('/api/v1/web-releases/' + release + '/documents/' + key + '.json')).json()
  const project = (await read('projects/pages/001')).projects[0].project_id
  const report = (await read('macro-reports/index')).reports.find((r: {report_type: string}) => r.report_type !== 'weekly')
  const signal = (await read('analytics/signals/index')).signals[0].insight_id
  const matrix = (await read('analytics/matrices/index')).matrices[0].matrix_id
  for (const path of ['/', '/projects', '/projects?page=2', '/projects/' + project,
    '/analytics', '/analytics/overview', '/analytics/monthly', '/analytics/trends', '/analytics/trends/' + signal,
    '/analytics/relationships', '/analytics/relationships/' + matrix, '/analytics/relationships/associations',
    '/analytics/research/charts', '/analytics/research/chart-datasets/chart-dataset-snapshot-technology',
    '/analytics/research/metric-definitions', '/reports', '/reports/' + report.report_id]) {
    const response = await page.goto('/en' + path)
    expect(response?.status(), path).toBe(200)
    expect(response!.headers()['x-cid-release']).toBe(release)
    const raw = await response!.text()
    const initial = await page.evaluate(html => {
      const doc = new DOMParser().parseFromString(html, 'text/html')
      return { lang: doc.documentElement.lang, title: doc.title, body: doc.querySelector('main h1')?.textContent,
        canonical: doc.querySelector('link[rel=canonical]')?.getAttribute('href'),
        alternates: [...doc.querySelectorAll('link[hreflang]')].map(a => a.getAttribute('href')) }
    }, raw)
    expect(initial.lang).toBe('en')
    await expect(page.locator('.en-edition h1'), path).toHaveText(initial.body!, { timeout: 15000 })
    await expect(page).toHaveTitle(initial.title)
    await expect(page.locator('meta[property="og:locale"]')).toHaveAttribute('content', 'en_US')
    if (initial.canonical) {
      expect(initial.canonical).toBe(origin + '/en' + path)
      expect(initial.alternates).toEqual([origin + path, origin + '/en' + path])
      const chinese = await (await request.get(path)).text()
      expect(chinese).toContain('hreflang="en" href="' + origin + '/en' + path + '"')
      await expect(page.locator('link[rel=canonical]')).toHaveAttribute('href', initial.canonical)
    } else {
      expect(initial.alternates).toHaveLength(0)
      await expect(page.locator('meta[name=robots]')).toHaveAttribute('content', /noindex/)
    }
    expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth), path).toBeLessThanOrEqual(1)
  }
  const redirect = await request.get('/en?ref=test', { maxRedirects: 0 })
  expect(redirect.headers().location).toBe('/en/?ref=test')
  expect((await request.head('/en/')).status()).toBe(200)
  expect((await request.head('/en/projects/project-invalid')).status()).toBe(404)
  expect((await request.get('/en/admin/login')).status()).toBe(404)
})

test('project jumps and published order survive Vue takeover and back navigation', async ({ page, request }) => {
  const first = await (await request.get('/projects')).text()
  const jumps = [...first.matchAll(/href="\/projects\?page=(\d+)"/g)].map(match => Number(match[1]))
  if (Math.max(...jumps) > 10) expect(jumps).toContain(10)
  expect(await (await request.get('/projects?domain=education')).text()).not.toContain('按页跳转')
  for (const prefix of ['', '/en']) {
    const response = await page.goto(prefix + '/projects?page=2')
    const raw = await response!.text()
    const ids = [...raw.matchAll(/href="(?:\/en)?\/projects\/(project-[a-z0-9_-]+)"/g)].map(row => row[1])
    const links = page.locator(prefix ? '.en-edition article h3 a' : '.library tbody td:first-child > a')
    const actual = () => links.evaluateAll(nodes => nodes.map(node => node.getAttribute('href')!.split('/').pop()))
    expect(ids.length).toBeGreaterThan(0)
    await expect.poll(actual).toEqual(ids)
    await links.first().click()
    await expect(page).toHaveURL(origin + prefix + '/projects/' + ids[0])
    await page.goBack()
    await expect.poll(actual).toEqual(ids)
  }
})

test('the initial summary stays readable until the directory is complete', async ({ page }) => {
  let release!: () => void
  const hold = new Promise<void>(resolve => { release = resolve })
  await page.route('**/documents/projects/pages/001.json', async route => {
    await hold
    await route.continue()
  })
  try {
    await page.goto('/projects')
    await expect(page.locator('.library[aria-busy=true]')).toBeAttached()
    await expect(page.locator('.cid-summary h1')).toBeVisible()
    await expect(page.locator('.footer')).not.toBeVisible()
  } finally {
    release()
  }
  await expect(page.locator('.library tbody tr').first()).toBeVisible()
  await expect(page.locator('.cid-summary')).toHaveCount(0)
  const entry = await (await page.request.get('/analytics')).text()
  const overview = await (await page.request.get('/analytics/overview')).text()
  expect(entry).toContain('从问题出发')
  expect(overview).toContain('产品领域分布')
  expect(overview).not.toContain('从问题出发')
})

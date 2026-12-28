import { expect, test } from '@playwright/test'

const origin = ['http://127.0.0.1:43881', 'http://127.0.0.1:43882', 'http://127.0.0.1:43883']
  .find(url => url === process.env.CID_WEB_BASE_URL) ?? 'http://127.0.0.1:43881'
test.skip(process.env.CID_WEB_BASE_URL !== origin, 'Requires the local SEO test containers')

test('reviewed report topics, English project evidence and scoped trend references', async ({ page, request }) => {
  const current = await (await request.get('/api/v1/web-releases/current')).json()
  test.skip(current.data_version !== 'data-5967e3a000c356516a17', 'Reviewed edition fixture')
  const reports = [
    ['26e58c4aad9d7b863620', '创作者工具工作流'], ['d23b16cdc783704769aa', '独立开发项目效率需求变化'],
    ['1547e1091275e49470d6', '独立开发项目内容创作趋势'], ['5515b7e0871d6f5eac56', '2026年11月独立开发者月报'],
  ]
  const list = await (await page.goto('/reports'))!.text()
  for (const [, topic] of reports) {
    expect(list).toContain(topic)
    await expect(page.locator('.report-topic').filter({ hasText: topic })).toHaveCount(1)
  }
  for (const [id, topic] of reports) {
    const html = await (await page.goto('/reports/macro-report-' + id))!.text()
    const title = html.match(/<title>([^<]+)<\/title>/)![1]
    expect(title).toContain(topic)
    expect(html).toContain('property="og:title" content="' + title + '"')
    await expect(page.locator('.report-header .eyebrow')).toContainText(topic)
    await expect(page).toHaveTitle(title)
    await expect(page.locator('.report-header h1')).toHaveText(html.match(/<h1>([^<]+)<\/h1>/)![1])
  }
  const xml = await (await request.get('/sitemap.xml')).text()
  for (const id of ['1e20ed78942043718789', '0d87980994c148308f7c', '0bdd0346f0e4b3c08fa7',
    'f34ead4b74ff0f698149', '4abd17624a19874aaa43', '0c1446ab737b1cbd13cb', '2a810d11fe4025cd15e0']) {
    const indexed = ['1e20ed78942043718789', '0d87980994c148308f7c'].includes(id)
    const path = '/projects/project-' + id
    const html = await (await page.goto('/en' + path))!.text()
    expect(html).toContain('Costs and limits')
    await expect(page.locator('.en-edition')).toContainText('Costs and limits')
    expect(xml.includes(origin + '/en' + path)).toBe(indexed)
    expect(html.includes('rel="canonical"')).toBe(indexed)
    await expect(page.locator('link[hreflang]')).toHaveCount(indexed ? 2 : 0)
    await expect(page.locator('meta[name=robots]')).toHaveAttribute('content', indexed ? /^index,/ : /^noindex,/)
    const zh = await (await request.get(path)).text()
    expect(zh.includes('hreflang="en" href="' + origin + '/en' + path)).toBe(indexed)
  }
  const requests: string[] = []
  page.on('request', r => requests.push(r.url()))
  await page.goto('/analytics/trends')
  await expect(page.locator('.representative-projects a').first()).toBeAttached()
  expect(requests.some(url => url.endsWith('/trends/projects'))).toBeTruthy()
  expect(requests.some(url => url.endsWith('/projects/references.json'))).toBeFalsy()
})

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
    await page.goto('/projects', { waitUntil: 'domcontentloaded' })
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

for (const [path, primary, secondary, selector] of [
  ['/analytics', 'overview.json', 'analytics/signals/index.json', '.distribution-grid article'],
  ['/reports', 'macro-reports/index.json', 'reports.json', '.report-card'],
]) {
  test('primary data loads once while secondary content is pending on ' + path, async ({ page }) => {
    let release!: () => void
    const hold = new Promise<void>(resolve => { release = resolve })
    const pattern = '**/documents/' + secondary
    let intercepted = false
    await page.route(pattern, async route => {
      intercepted = true
      await hold
      await route.continue()
    })
    try {
      const response = await page.goto(path, { waitUntil: 'domcontentloaded' })
      const url = '/api/v1/web-releases/' + response!.headers()['x-cid-release'] + '/documents/' + primary
      expect(await response!.text()).toContain('as="fetch" crossorigin href="' + url + '"')
      await expect(page.locator(selector).first()).toBeVisible()
      await expect(page.locator('.cid-summary')).toHaveCount(0)
      await expect.poll(() => intercepted).toBe(true)
      const reads = await page.evaluate(key => performance.getEntriesByName(location.origin + key).length, url)
      expect(reads).toBe(1)
    } finally {
      release()
      await page.unrouteAll({ behavior: 'wait' })
    }
  })
}

test('matrix project links are created only after expansion', async ({ request, page }) => {
  const { release_id } = await (await request.get('/api/v1/web-releases/current')).json()
  const { matrices } = await (await request.get('/api/v1/web-releases/' + release_id + '/documents/analytics/matrices/index.json')).json()
  const reads: string[] = []
  const batches: string[][] = []
  page.on('request', req => {
    const url = new URL(req.url())
    if (url.pathname.endsWith('/projects/references.json')) reads.push(req.url())
    if (url.pathname.endsWith('/projects/names')) batches.push(url.searchParams.getAll('ids'))
  })
  await page.goto('/analytics/relationships/' + matrices[0].matrix_id)
  const cell = page.locator('.cell-card details').first()
  await expect(cell).toBeVisible()
  await expect(cell.locator('a')).toHaveCount(0)
  expect(reads).toHaveLength(0)
  await cell.locator('summary').click()
  await expect(cell.locator('a').first()).toBeVisible()
  expect(await cell.locator('a').count()).toBeLessThanOrEqual(40)
  expect(reads).toHaveLength(0)
  expect(batches).toHaveLength(1)
  expect(batches[0].length).toBeLessThanOrEqual(40)
})

test('English research pages keep table content and request no full project index', async ({ page }) => {
  const reads: string[] = []
  page.on('request', request => reads.push(new URL(request.url()).pathname))
  for (const [path, group] of [
    ['/en/analytics/relationships/target_user__primary_jtbd', 'matrices'],
    ['/en/analytics/research/chart-datasets/chart-dataset-snapshot-technology', 'chart-datasets'],
  ]) {
    const response = await page.goto(path)
    const table = page.locator('.en-body table')
    await expect(table.locator('a').first()).toBeVisible()
    const snapshot = await table.evaluate((node, html) => {
      const initial = new DOMParser().parseFromString(html, 'text/html').querySelector('.cid-summary table')
      return [initial?.innerHTML === node.innerHTML, node.querySelectorAll('tbody tr').length]
    }, await response!.text())
    expect(snapshot[0]).toBe(true)
    expect(Number(snapshot[1])).toBeGreaterThan(0)
    expect(reads.filter(path => path.includes('/research-pages/' + group + '/'))).toHaveLength(1)
  }
  expect(reads.filter(path => /\/projects\/(references\.json|search|pages|names|project-)/.test(path))).toEqual([])
})

test('English table links and history reuse the release index and both visited pages', async ({ page }) => {
  test.setTimeout(90_000)
  const reads: string[] = []
  // Routing disables the HTTP cache. Revisited pages must not even issue a fetch.
  await page.route('**/api/v1/web-releases/**', route => {
    reads.push(new URL(route.request().url()).pathname)
    return route.continue()
  })
  const pager = page.locator('.en-body .en-pager')
  const table = page.locator('.en-body table')
  const click = (name: string) => pager.getByRole('link', { name, exact: true }).click()
  for (const [path, group, index, id] of [
    ['relationships', 'matrices', 'matrices', 'primary_domain__pricing_model'],
    ['research/chart-datasets', 'chart-datasets', 'charts', 'chart-dataset-snapshot-pricing_model'],
  ]) {
    for (const first of [1, 2]) {
      reads.length = 0
      const base = '/en/analytics/' + path + '/' + id
      const url = (n: number) => base + (n === 1 ? '' : '?page=' + n)
      await page.goto(url(first))
      await expect(pager).toContainText('Page ' + first + ' of')
      const release = await page.locator('html').getAttribute('data-cid-release')
      const root = '/api/v1/web-releases/' + release + '/'
      const catalog = root + 'documents/analytics/' + index + '/index.json'
      const projection = root + 'research-pages/' + group + '/' + id + '/'
      expect(reads.splice(0).sort()).toEqual([catalog, projection + first].sort())
      const original = await table.innerHTML()
      const other = 3 - first
      await click(first === 1 ? 'Next' : 'Previous')
      await expect(pager).toContainText('Page ' + other + ' of')
      expect(reads.splice(0)).toEqual([projection + other])
      const adjacent = await table.innerHTML()
      expect(adjacent === original).toBe(false)
      await click(first === 1 ? 'Previous' : 'Next')
      await expect(page).toHaveURL(url(first))
      await expect(pager).toContainText('Page ' + first + ' of')
      expect(await table.innerHTML() === original).toBe(true)
      await page.goBack()
      await expect(pager).toContainText('Page ' + other + ' of')
      expect(await table.innerHTML() === adjacent).toBe(true)
      await page.goForward()
      await expect(pager).toContainText('Page ' + first + ' of')
      expect(await table.innerHTML() === original).toBe(true)
      expect(reads).toEqual([])
    }
  }
})

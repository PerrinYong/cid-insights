import { expect, test, type Page } from '@playwright/test'

const deployedBaseUrl = process.env.CID_WEB_BASE_URL?.replace(/\/$/, '')
const configuredLcpBudget = process.env.CID_WEB_LCP_BUDGET_MS?.trim()
const lcpBudgetMs = configuredLcpBudget ? Number(configuredLcpBudget) : undefined
if (
  lcpBudgetMs !== undefined &&
  (!Number.isInteger(lcpBudgetMs) || lcpBudgetMs <= 0)
) {
  throw new Error('CID_WEB_LCP_BUDGET_MS must be a positive integer when configured.')
}

// Playwright's Node request fixture does not use Chromium's pinned origin IP.
// Keep both GET and POST checks on the same verified Host/SNI as the page.
async function originRequest(page: Page) {
  const health = await page.goto('/healthz')
  expect(health?.status()).toBe(200)
  expect((await health!.text()).trim()).toBe('ok')
  expect(new URL(page.url()).origin).toBe(new URL(deployedBaseUrl!).origin)
  if (process.env.CID_WEB_ORIGIN_IP) {
    expect((await health!.serverAddr())?.ipAddress).toBe(process.env.CID_WEB_ORIGIN_IP.trim())
  }
  async function send(path: string, init: RequestInit) {
    const result = await page.evaluate(async ({ path, init }) => {
      const response = await fetch(path, { ...init, cache: 'no-store', redirect: 'error', mode: 'same-origin' })
      return { status: response.status, headers: Object.fromEntries(response.headers), body: await response.text() }
    }, { path, init })
    return {
      status: () => result.status,
      ok: () => result.status >= 200 && result.status < 300,
      headers: () => result.headers,
      json: () => JSON.parse(result.body),
    }
  }
  return {
    get: (path: string, init: RequestInit = {}) => send(path, init),
    post: (path: string) => send(path, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' }),
  }
}

test.describe('deployed CID Insights smoke tests', () => {
  test.skip(!deployedBaseUrl, 'CID_WEB_BASE_URL is required for deployed smoke tests')
  test.describe.configure({ timeout: 120_000 })

  test.beforeEach(async ({ page }) => {
    // Synthetic smoke traffic must never enter the production analytics account.
    await page.addInitScript(() => Object.defineProperty(navigator, 'doNotTrack', { value: '1' }))
  })

  test('first filtered page reads one page and no full search shards', async ({ page }) => {
    const paths: string[] = []
    page.on('request', request => paths.push(new URL(request.url()).pathname))
    await page.goto('/analytics')
    const row = page.locator('.distribution-grid article').first().getByRole('link').first()
    const expected = (await row.locator('i + span').innerText()).replace(' 个', '')
    const result = page.waitForResponse(r => new URL(r.url()).pathname.endsWith('/projects/search'))
    await row.click()
    await expect(page.locator('.explorer__summary strong')).toHaveText(expected)
    const payload = await (await result).json()
    expect(payload.projects.length).toBe(Math.min(payload.total, payload.page_size))
    expect(await page.locator('tbody tr').count()).toBe(payload.projects.length)
    expect(paths.filter(p => p.endsWith('/projects/search'))).toHaveLength(1)
    expect(paths.some(p => p.includes('/documents/projects/search/'))).toBe(false)
  })

  test('API exposes one internally consistent Web Release', async ({ page }) => {
    const request = await originRequest(page)

    const releaseResponse = await request.get('/api/v1/web-releases/current')
    expect(releaseResponse.ok()).toBe(true)
    const release = (await releaseResponse.json()) as {
      release_id: string
      data_version: string
      document_count: number
    }
    expect(releaseResponse.headers()['cache-control']).toContain('must-revalidate')
    expect(releaseResponse.headers().etag).toBeTruthy()

    const overviewResponse = await request.get(
      `/api/v1/web-releases/${release.release_id}/documents/overview.json`,
    )
    const projectCatalogResponse = await request.get(
      `/api/v1/web-releases/${release.release_id}/documents/projects/index.json`,
    )
    const projectsResponse = await request.get(
      `/api/v1/web-releases/${release.release_id}/documents/projects/pages/001.json`,
    )
    expect(overviewResponse.ok()).toBe(true)
    expect(projectCatalogResponse.ok()).toBe(true)
    expect(projectsResponse.ok()).toBe(true)
    expect(overviewResponse.headers()['cache-control']).toContain('immutable')
    const overviewEtag = overviewResponse.headers().etag
    expect(overviewEtag).toBeTruthy()
    const conditionalOverview = await request.get(
      `/api/v1/web-releases/${release.release_id}/documents/overview.json`,
      { headers: { 'If-None-Match': overviewEtag! } },
    )
    expect(conditionalOverview.status()).toBe(304)
    const overview = (await overviewResponse.json()) as {
      meta: { data_version: string; sample_size: number; analyzed_sample_size: number }
    }
    const catalog = (await projectCatalogResponse.json()) as {
      meta: { data_version: string; sample_size: number }
      total: number
    }
    const projects = (await projectsResponse.json()) as {
      meta: { data_version: string; sample_size: number }
      projects: Array<{ project_id: string }>
    }

    expect(release.document_count).toBeGreaterThan(0)
    expect(overview.meta.data_version).toBe(release.data_version)
    expect(catalog.meta.data_version).toBe(release.data_version)
    expect(projects.meta.data_version).toBe(release.data_version)
    expect(overview.meta.sample_size).toBe(projects.meta.sample_size)
    expect(catalog.total).toBe(projects.meta.sample_size)
    expect(projects.projects.length).toBeLessThanOrEqual(50)
    expect(overview.meta.analyzed_sample_size).toBeGreaterThan(0)

    const projectResponse = await request.get(
      `/api/v1/web-releases/${release.release_id}/documents/projects/${projects.projects[0].project_id}.json`,
    )
    expect(projectResponse.ok()).toBe(true)
  })

  test('desktop product routes render without runtime errors', async ({ page }) => {
    const consoleErrors: string[] = []
    page.on('console', (message) => {
      if (message.type() === 'error') consoleErrors.push(message.text())
    })

    const routes = [
      '/',
      '/projects',
      '/analytics',
      '/analytics/overview',
      '/analytics/monthly',
      '/analytics/trends',
      '/analytics/relationships',
      '/reports',
      '/about',
      '/en/about',
    ]
    for (const route of routes) {
      const response = await page.goto(route, { waitUntil: 'domcontentloaded' })
      expect(response?.status(), `${route} must return a successful document`).toBe(200)
      await expect(page.locator('main'), `${route} must render the application shell`).toBeVisible()
      await expect(
        page.locator('#main-content :is(.page, article.about) h1').first(),
        `${route} must render its content after production data loads`,
      ).toBeVisible({ timeout: 15_000 })
      await expect(page.getByText(/加载失败|无法加载/)).toHaveCount(0)
      await expect(page.locator('link[rel="canonical"]')).toHaveAttribute('href', new URL(route, deployedBaseUrl).href)
      const icp = process.env.VITE_CID_ICP_NUMBER?.trim()
      if (icp) await expect(page.locator('footer a[href="https://beian.miit.gov.cn/"]')).toHaveText(icp)
    }

    expect(consoleErrors).toEqual([])
  })

  test('mobile overview and projects fit the viewport', async ({ page }) => {
    await page.setViewportSize({ width: 393, height: 851 })
    for (const route of ['/', '/projects']) {
      const response = await page.goto(route, { waitUntil: 'domcontentloaded' })
      expect(response?.status(), `${route} must return a successful document`).toBe(200)
      await expect(page.locator('main')).toBeVisible({ timeout: 15_000 })
      const overflow = await page.evaluate(
        () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
      )
      expect(overflow).toBeLessThanOrEqual(1)
    }
  })

  test('cold overview stays within payload and configured regional budgets', async ({ page }) => {
    await page.addInitScript(() => {
      const target = window as Window & { __cidLcp?: number }
      target.__cidLcp = 0
      new PerformanceObserver((list) => {
        const lastEntry = list.getEntries().at(-1)
        if (lastEntry) target.__cidLcp = lastEntry.startTime
      }).observe({ type: 'largest-contentful-paint', buffered: true })
    })
    const dataRequests: string[] = []
    page.on('request', (request) => {
      if (request.url().includes('/api/v1/web-releases/')) dataRequests.push(request.url())
    })
    await page.goto('/', { waitUntil: 'networkidle' })
    await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
    const metrics = await page.evaluate(() => {
      const resources = performance.getEntriesByType('resource') as PerformanceResourceTiming[]
      const target = window as Window & { __cidLcp?: number }
      return {
        lcp: target.__cidLcp ?? 0,
        fontBytes: resources
          .filter((entry) => /\.(?:otf|ttf|woff2?)(?:\?|$)/i.test(entry.name))
          .reduce((total, entry) => total + entry.encodedBodySize, 0),
        documentBytes: resources
          .filter((entry) => entry.name.includes('/documents/'))
          .reduce((total, entry) => total + entry.encodedBodySize, 0),
        largestDocument: Math.max(
          0,
          ...resources
            .filter((entry) => entry.name.includes('/documents/'))
            .map((entry) => entry.encodedBodySize),
        ),
      }
    })
    expect(dataRequests.some((url) => url.endsWith('/analytics.json'))).toBe(false)
    expect(metrics.fontBytes).toBeLessThanOrEqual(500_000)
    expect(metrics.documentBytes).toBeLessThanOrEqual(150_000)
    expect(metrics.largestDocument).toBeLessThanOrEqual(500_000)
    expect(metrics.lcp).toBeGreaterThan(0)
    if (lcpBudgetMs !== undefined) expect(metrics.lcp).toBeLessThan(lcpBudgetMs)
  })

  test('warm refresh reuses immutable release documents', async ({ page }) => {
    await page.goto('/', { waitUntil: 'networkidle' })
    await page.reload({ waitUntil: 'networkidle' })
    const releaseDocuments = await page.evaluate(() =>
      (performance.getEntriesByType('resource') as PerformanceResourceTiming[])
        .filter((entry) => entry.name.includes('/documents/'))
        .map((entry) => ({ name: entry.name, transferSize: entry.transferSize })),
    )
    expect(releaseDocuments.length).toBeGreaterThan(0)
    expect(releaseDocuments.every((entry) => entry.transferSize === 0)).toBe(true)
  })

  test('weak-network loading preserves a responsive progressive shell', async ({ page }) => {
    const session = await page.context().newCDPSession(page)
    await session.send('Network.enable')
    await session.send('Network.emulateNetworkConditions', {
      offline: false,
      latency: 200,
      downloadThroughput: 200 * 1024,
      uploadThroughput: 50 * 1024,
      connectionType: 'cellular3g',
    })
    const navigation = page.goto('/', { waitUntil: 'domcontentloaded' })
    await expect(page.locator('header').first()).toBeVisible({ timeout: 5_000 })
    // Signals and reports have independent skeletons. A fast cached overview can
    // also finish before the first assertion on a throttled connection.
    await expect(page.locator('#main-content [data-testid="data-loading"]:visible, #main-content .hero h1:visible').first())
      .toBeVisible({ timeout: 5_000 })
    await navigation
    await expect(page.getByRole('heading', { level: 1 })).toBeVisible({ timeout: 15_000 })
    const sample = page.getByRole('complementary', { name: '时间和样本范围' })
    await expect(sample.getByText('收录项目', { exact: true })).toBeVisible({ timeout: 15_000 })
    await expect(sample.locator('dd').first()).toHaveText(/^[1-9][\d,]*$/)
  })

  test('production write boundary rejects unauthenticated submissions', async ({ page }) => {
    const request = await originRequest(page)
    const response = await request.post('/api/v1/submissions/project-insights')
    expect(response.status()).toBe(401)
  })
})

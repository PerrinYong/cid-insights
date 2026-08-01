import { expect, test } from '@playwright/test'

const deployedBaseUrl = process.env.CID_WEB_BASE_URL?.replace(/\/$/, '')

test.describe('deployed CID Insights smoke tests', () => {
  test.skip(!deployedBaseUrl, 'CID_WEB_BASE_URL is required for deployed smoke tests')
  test.describe.configure({ mode: 'serial', timeout: 120_000 })

  test('API exposes one internally consistent Web Release', async ({ request }) => {
    const healthResponse = await request.get('/healthz')
    expect(healthResponse.ok()).toBe(true)
    expect((await healthResponse.text()).trim()).toBe('ok')

    const releaseResponse = await request.get('/api/v1/web-releases/current')
    expect(releaseResponse.ok()).toBe(true)
    const release = (await releaseResponse.json()) as {
      data_version: string
      document_count: number
    }

    const overviewResponse = await request.get(
      '/api/v1/web-releases/current/documents/overview.json',
    )
    const projectsResponse = await request.get(
      '/api/v1/web-releases/current/documents/projects.json',
    )
    expect(overviewResponse.ok()).toBe(true)
    expect(projectsResponse.ok()).toBe(true)
    const overview = (await overviewResponse.json()) as {
      meta: { data_version: string; sample_size: number; analyzed_sample_size: number }
    }
    const projects = (await projectsResponse.json()) as {
      meta: { data_version: string; sample_size: number }
      projects: Array<{ project_id: string }>
    }

    expect(release.document_count).toBeGreaterThan(0)
    expect(overview.meta.data_version).toBe(release.data_version)
    expect(projects.meta.data_version).toBe(release.data_version)
    expect(overview.meta.sample_size).toBe(projects.meta.sample_size)
    expect(projects.projects).toHaveLength(projects.meta.sample_size)
    expect(overview.meta.analyzed_sample_size).toBeGreaterThan(0)

    const projectResponse = await request.get(
      `/api/v1/web-releases/current/documents/projects/${projects.projects[0].project_id}.json`,
    )
    expect(projectResponse.ok()).toBe(true)
  })

  test('desktop product routes render without runtime errors', async ({ page }) => {
    const consoleErrors: string[] = []
    page.on('console', (message) => {
      if (message.type() === 'error') consoleErrors.push(message.text())
    })

    const routes = ['/', '/projects', '/trends', '/landscape', '/reports', '/methodology']
    for (const route of routes) {
      const response = await page.goto(route, { waitUntil: 'domcontentloaded' })
      expect(response?.status(), `${route} must return a successful document`).toBe(200)
      await expect(page.locator('main'), `${route} must render the application shell`).toBeVisible()
      await expect(
        page.locator('h1').first(),
        `${route} must render its content after production data loads`,
      ).toBeVisible({ timeout: 15_000 })
      await expect(page.getByText(/加载失败|无法加载/)).toHaveCount(0)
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

  test('production write boundary rejects unauthenticated submissions', async ({
    request,
  }) => {
    const response = await request.post('/api/v1/submissions/project-insights', {
      data: {},
    })
    expect(response.status()).toBe(401)
  })
})

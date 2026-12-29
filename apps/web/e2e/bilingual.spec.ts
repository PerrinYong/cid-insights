import { expect, test } from '@playwright/test'

test('switch languages on a filtered directory and keep the theme', async ({ page }) => {
  await page.goto('/projects?domain=developer_tools')
  await page.locator('.nav-actions button').click()
  await page.getByRole('link', { name: 'Switch to English' }).click()
  await expect(page).toHaveURL(/\/en\/projects\?domain=developer_tools/)
  await expect(page.locator('html')).toHaveAttribute('lang', 'en')
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark')
  await expect(page.locator('.en-edition h1')).toContainText('Indie products', { timeout: 15000 })
  await expect(page.locator('select[name=domain]')).toHaveValue('developer_tools')
  await expect(page.locator('meta[name=robots]')).toHaveAttribute('content', /noindex/)
  await page.getByRole('link', { name: 'Reset' }).click()
  await expect(page.locator('select[name=domain]')).toHaveValue('')
  await page.getByRole('searchbox').fill('javascript')
  await page.getByRole('searchbox').press('Enter')
  await expect(page.locator('.en-edition article').first()).toBeVisible({ timeout: 15000 })
  const download = page.waitForEvent('download')
  await page.getByRole('button', { name: 'Export results as CSV' }).click()
  expect((await download).suggestedFilename()).toMatch(/^cid-insights-en-data-.*\.csv$/)
  await page.locator('.en-edition article a').first().click()
  await expect(page.locator('.en-edition h2').first()).toContainText('Who it serves')
  const name = await page.locator('.en-edition h1').innerText()
  await expect(page.locator('link[rel=alternate]')).toHaveCount(0)
  await page.locator('.language').click()
  await expect(page.locator('html')).toHaveAttribute('lang', 'zh-CN')
  await expect(page.locator('.project-detail h1')).toContainText(name)
})

test('English pages link to the same edition and fit the viewport', async ({ page }) => {
  await page.goto('/en/')
  await expect(page.locator('.en-edition h1')).toContainText('Chinese indie developers')
  await expect(page.locator('link[hreflang="zh-CN"]')).toHaveAttribute('href', new URL('/', page.url()).href)
  await expect(page.locator('link[hreflang="en"]')).toHaveAttribute('href', page.url())
  expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(1)
  await page.locator('.nav-links a[href="/en/analytics"]').click()
  await page.getByRole('link', { name: 'What kinds of products are listed?' }).click()
  await expect(page.locator('meter').first()).toBeVisible()
  await page.locator('.nav-links a[href="/en/reports"]').click()
  await page.locator('.en-grid a').first().click()
  await expect(page.locator('.en-edition a[href^="/reports/"]')).toBeVisible()
  expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(1)
  await page.goto('/en/projects?page=2#main-content')
  await expect(page.locator('.language')).toHaveAttribute('href', '/projects?page=2#main-content')
  await expect(page.locator('.en-pager')).toContainText('Page 2 of')
  await expect(page).toHaveTitle(/Page 2/)
  await page.goto('/en/projects?q=%22%3E%3Csvg%20onload%3Dalert(1)%3E')
  await expect(page.locator('.en-edition form')).toBeVisible({ timeout: 15000 })
  await expect(page.locator('.en-edition svg')).toHaveCount(0)
})

test('English directory paging keeps results below the sticky header through history', async ({ page, isMobile }) => {
  await page.setViewportSize(isMobile ? { width: 390, height: 844 } : { width: 1280, height: 720 })
  const pager = page.locator('.en-pager')
  const first = page.locator('.en-body article h3 a').first()
  const navigate = (name: string) => pager.getByRole('link', { name, exact: true }).click()
  async function atResults(number: number) {
    await expect(pager).toContainText('Page ' + number + ' of')
    await expect.poll(() => page.evaluate(() => {
      const nav = document.querySelector('.top-nav')!.getBoundingClientRect()
      const count = document.querySelector('.en-body section h2')!.getBoundingClientRect()
      const title = document.querySelector('.en-body article h3 a')!.getBoundingClientRect()
      return count.top >= nav.bottom && count.top < nav.bottom + 48 &&
        title.top >= count.bottom && title.bottom <= innerHeight
    })).toBe(true)
  }

  const path = '/en/projects?domain=productivity&user=developers'
  await page.goto(path)
  await expect(pager).toContainText('Page 1 of')
  expect(await page.evaluate(() => scrollY)).toBe(0)
  const one = await first.innerText()
  await navigate('Next')
  await atResults(2)
  expect(new URL(page.url()).search).toBe('?domain=productivity&user=developers&page=2')
  const two = await first.innerText()
  expect(two).not.toBe(one)
  await page.goBack()
  await atResults(1)
  await expect(first).toHaveText(one)
  await page.goForward()
  await atResults(2)
  await expect(first).toHaveText(two)
  await navigate('Previous')
  await atResults(1)
  await expect(first).toHaveText(one)

  await page.goto(path + '&sort=name_asc&page=2')
  await expect(pager).toContainText('Page 2 of')
  expect(await page.evaluate(() => scrollY)).toBe(0)
  await navigate('Previous')
  await atResults(1)
  expect(new URL(page.url()).search).toBe('?domain=productivity&user=developers&sort=name_asc')

  await page.goto('/en/projects')
  await pager.locator('summary').click()
  let release!: () => void
  const hold = new Promise<void>(resolve => { release = resolve })
  await page.route('**/projects/pages/010.json', async route => {
    await hold
    await route.continue()
  })
  try {
    const pending = page.waitForRequest('**/projects/pages/010.json')
    await navigate('10')
    await pending
    await expect(page.locator('.en-edition')).toHaveCount(0)
  } finally {
    release()
  }
  await atResults(10)
  await page.locator('.nav-links a[href="/en/reports"]').click()
  // Both pages have articles. Wait for the destination before measuring its scroll position.
  await expect(page.locator('.en-edition h1')).toHaveText('Research reports')
  await expect(page.locator('.en-body article').first()).toBeVisible()
  expect(await page.evaluate(() => scrollY)).toBe(0)
})

test('English research tables explain how to reach project examples by keyboard', async ({ page }) => {
  await page.goto('/en/analytics/relationships/human_need__technical_domain')
  const table = page.getByRole('region', { name: 'User need × Technology area', exact: true })
  await expect(table).toBeVisible()
  await expect(page.getByText('Scroll right for project examples.', { exact: false })).toBeVisible()
  await table.focus()
  await page.keyboard.press('Tab')
  const first = table.getByRole('link').first()
  await expect(first).toBeFocused()
  await expect(first).toBeInViewport()
  await expect(first).toHaveAttribute('href', /^\/en\/projects(?:\/project-|\?analysis=approved&)/)
  await expect(table.locator('a[href^="/en/projects/project-"]').first()).toBeVisible()
})

test('Back from an English project restores the selected card on the same filtered page', async ({ page }) => {
  const path = '/en/projects?domain=productivity&user=developers&page=2'
  await page.goto(path)
  const link = page.locator('.en-body article h3 a').nth(8)
  await link.evaluate(el => el.scrollIntoView({ block: 'center' }))
  const top = (await link.boundingBox())!.y
  const title = await link.innerText()
  await link.click()
  await expect(page.locator('.en-edition h1')).toContainText(title)
  await page.route('**/projects/search?*', async route => {
    await new Promise(resolve => setTimeout(resolve, 350))
    await route.continue()
  })
  await page.goBack()
  await expect(page).toHaveURL(path)
  await expect(link).toHaveText(title)
  await expect.poll(async () => Math.abs((await link.boundingBox())!.y - top)).toBeLessThan(3)
})

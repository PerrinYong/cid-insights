import { expect, test } from '@playwright/test'

test('About is reachable in both languages and credits the directory and maintainer separately', async ({ page }) => {
  for (const prefix of ['', '/en']) {
    await page.goto(prefix + '/reports')
    await expect(page.locator('main h1').first()).toBeVisible()
    await expect(page.locator('a[href="https://perrinyong.com/"]')).toHaveCount(0)
    const entry = page.locator('.nav-actions a[href$="/about"]')
    await expect(entry).toBeInViewport()
    await entry.click()
    await expect(page).toHaveURL(new RegExp(prefix + '/about$'))
    const about = page.locator('article.about')
    await expect(about.locator('h1')).toHaveText(prefix ? 'About CID Insights' : '关于 CID Insights')
    await expect(about.locator('h3')).toContainText('Perrin Yong')
    for (const url of ['https://github.com/1c7/chinese-independent-developer',
      'https://github.com/PerrinYong', 'https://perrinyong.com/']) {
      await expect(about.locator('a[href="' + url + '"]')).toBeVisible()
    }
    await expect(page.locator('link[rel="canonical"]')).toHaveAttribute('href', new URL(page.url()).origin + prefix + '/about')
    await expect(page.locator('link[hreflang]')).toHaveCount(2)
    await page.locator('.nav-actions button').click()
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
    await page.locator('.nav-actions .language').click()
    await expect(page.locator('article.about h1')).toHaveText(prefix ? '关于 CID Insights' : 'About CID Insights')
    await page.locator('article.about a[href*="/projects?"]').click()
    await expect(page.getByRole('searchbox')).toHaveValue('字幕')
    await expect(page.locator('main a[href*="/projects/project-"]').first()).toBeVisible()
  }
})

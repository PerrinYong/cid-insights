import { expect, test } from '@playwright/test'

test('the project maintainer and blog appear after reports, not on the homepage', async ({ page }) => {
  const blog = page.locator('a[href="https://perrinyong.com/"]')
  await page.goto('/reports')
  const about = page.getByRole('complementary', { name: '关于 CID Insights' })
  await expect(about).toContainText('石心（Perrin Yong）')
  await expect(blog).toHaveCount(1)
  await expect(about.getByRole('link', { name: '阅读石心的博客' })).toHaveAttribute('href', 'https://perrinyong.com/')
  await blog.scrollIntoViewIfNeeded()
  await expect(blog).toBeInViewport()
  expect(await about.evaluate(el => el.scrollWidth <= el.clientWidth)).toBe(true)

  await page.goto('/')
  await expect(page.locator('main h1').first()).toBeVisible()
  await expect(blog).toHaveCount(0)
  await expect(about).toHaveCount(0)
})

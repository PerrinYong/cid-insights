import { readFile } from 'node:fs/promises'

import AxeBuilder from '@axe-core/playwright'
import { expect, test } from '@playwright/test'

test('overview renders the real serving snapshot without demo claims', async ({ page }) => {
  const consoleErrors: string[] = []
  page.on('console', (message) => {
    if (message.type() === 'error') consoleErrors.push(message.text())
  })

  await page.goto('/')

  await expect(page.getByText(/真实上游 revision 19d37429/)).toBeVisible()
  await expect(page.getByText('2,714', { exact: true })).toBeVisible()
  await expect(page.getByText('摸鱼解压玩具', { exact: true })).toBeVisible()
  await expect(page.getByText(/框架演示数据/)).toHaveCount(0)
  await expect(page.locator('.chart-panel')).toHaveCount(2)
  await expect(page.getByText(/项目—板面归属 n=2718/)).toBeVisible()
  await expect(page.getByText(/同一项目可能出现在多个来源板面/)).toBeVisible()
  await expect(page.getByText('已达到门槛的聚合观察')).toBeVisible()
  await expect(page.getByText('内容创作者 × 生成内容')).toBeVisible()
  await expect(
    page.getByRole('heading', { name: '近期完成审核的项目观察' }),
  ).toBeVisible()
  await expect(page.getByText('聚合洞察尚未达到发布门槛')).toHaveCount(0)
  expect(consoleErrors).toEqual([])
})

test('chart data is available without hover and exports the published values', async ({
  page,
}) => {
  await page.goto('/')
  const collectionChart = page
    .locator('.chart-panel')
    .filter({ hasText: '每月项目收录量' })

  await collectionChart.getByRole('button', { name: '查看数据' }).click()
  await expect(collectionChart.getByRole('table')).toBeVisible()
  await expect(collectionChart.getByRole('columnheader', { name: '收录月份' })).toBeVisible()

  const downloadPromise = page.waitForEvent('download')
  await collectionChart.getByRole('button', { name: '下载 CSV' }).click()
  const download = await downloadPromise
  expect(download.suggestedFilename()).toMatch(/^cid-insights-monthly-collection-data-.+\.csv$/)
  const downloadedPath = await download.path()
  expect(downloadedPath).not.toBeNull()
  const csv = await readFile(downloadedPath!, 'utf8')
  expect(csv).toContain('收录月份,项目数')
  expect(csv).toContain('2026-07')
})

test('project search reaches approved analysis details', async ({ page }) => {
  await page.goto('/projects')
  const search = page.getByRole('searchbox', { name: '搜索项目' })

  const accessibleSearchLabel = page.getByText('搜索项目', { exact: true })
  const labelBox = await accessibleSearchLabel.boundingBox()
  expect(labelBox?.width).toBeLessThanOrEqual(1)
  expect(labelBox?.height).toBeLessThanOrEqual(1)
  expect(
    await accessibleSearchLabel.evaluate((element) => getComputedStyle(element).clip),
  ).not.toBe('auto')
  await search.fill('OpenTypeless')
  await expect(page.getByText('OpenTypeless', { exact: true })).toBeVisible()
  await page.getByRole('link', { name: /OpenTypeless/ }).click()
  await expect(page.getByRole('heading', { name: 'OpenTypeless' })).toBeVisible()
  await expect(page.getByText('事实、推断与编辑判断')).toBeVisible()
  await expect(page.getByText(/Tauri 2、Rust、React 19/)).toBeVisible()

  await page.goto('/projects')
  await search.fill('OpenFiles')
  await page.getByRole('link', { name: /OpenFiles/ }).click()
  await expect(page.getByRole('heading', { name: 'OpenFiles' })).toBeVisible()
  await expect(page.getByText('事实、推断与编辑判断')).toBeVisible()
  await expect(page.getByText(/350 多种文件格式/).first()).toBeVisible()
})

test('project combination filters are URL-addressable and deterministic', async ({
  page,
}) => {
  await page.goto(
    '/projects?user=general_users&jtbd=voice_input_and_rewrite&analysis=approved',
  )

  await expect(page.getByText('OpenTypeless', { exact: true })).toBeVisible()
  await expect(page.getByText('whisper-input', { exact: true })).toBeVisible()
  await expect(page.locator('.explorer__summary')).toContainText('找到 2 个项目')
  await expect(page).toHaveURL(
    /user=general_users.*jtbd=voice_input_and_rewrite.*analysis=approved/,
  )

  const downloadPromise = page.waitForEvent('download')
  await page.getByRole('button', { name: '导出筛选结果 CSV' }).click()
  const download = await downloadPromise
  const downloadedPath = await download.path()
  expect(downloadedPath).not.toBeNull()
  const csv = await readFile(downloadedPath!, 'utf8')
  expect(csv).toContain('OpenTypeless')
  expect(csv).toContain('whisper-input')
  expect(csv).not.toContain('Fin-Agent')
})

test('project search reveals descriptive usage-context matches', async ({ page }) => {
  await page.goto('/projects?q=生日礼物')

  await expect(page.getByRole('searchbox', { name: '搜索项目' })).toHaveValue('生日礼物')
  await expect(page.locator('.explorer__summary')).toContainText('找到 2 个项目')
  await expect(page.locator('tbody tr')).toHaveCount(2)
  const celebrateYouRow = page.getByRole('row', { name: /CelebrateYou/ })
  await expect(celebrateYouRow).toContainText('CelebrateYou')
  await expect(celebrateYouRow).toContainText(
    '场景：为伴侣、父母、孩子或朋友制作生日礼物',
  )

  const downloadPromise = page.waitForEvent('download')
  await page.getByRole('button', { name: '导出筛选结果 CSV' }).click()
  const download = await downloadPromise
  const downloadedPath = await download.path()
  expect(downloadedPath).not.toBeNull()
  const csv = await readFile(downloadedPath!, 'utf8')
  expect(csv).toContain('使用场景')
  expect(csv).toContain('为伴侣、父母、孩子或朋友制作生日礼物')
})

test('advanced project filters and sorting remain URL-addressable', async ({ page }) => {
  await page.goto(
    '/projects?analysis=approved&delivery=local_first&technology=tauri&sort=name_asc',
  )

  await expect(page.getByText('已启用 2 项')).toBeVisible()
  await expect(page.getByLabel('交付方式')).toHaveValue('local_first')
  await expect(page.getByLabel('明确技术')).toHaveValue('tauri')
  await expect(page.locator('.explorer__summary')).toContainText('找到 2 个项目')
  await expect(page.locator('tbody tr').first()).toContainText('薪跳 PayDance')

  await page.getByLabel('排序').selectOption('collected_asc')
  await expect(page).toHaveURL(
    /analysis=approved.*delivery=local_first.*technology=tauri.*sort=collected_asc/,
  )
  await expect(page.locator('tbody tr').first()).toContainText('OpenTypeless')

  const downloadPromise = page.waitForEvent('download')
  await page.getByRole('button', { name: '导出筛选结果 CSV' }).click()
  const download = await downloadPromise
  const downloadedPath = await download.path()
  expect(downloadedPath).not.toBeNull()
  const csv = await readFile(downloadedPath!, 'utf8')
  expect(csv.indexOf('OpenTypeless')).toBeLessThan(csv.indexOf('薪跳 PayDance'))
})

test('landscape publishes only matrix cells that meet the sample guardrail', async ({
  page,
}) => {
  await page.goto('/landscape')

  await expect(page.getByText('哪些用户任务正在形成项目聚集？')).toBeVisible()
  await expect(page.getByText(/已展示 2 个单元格/)).toBeVisible()
  await expect(page.getByText(/抑制 44 个低样本单元格/)).toBeVisible()
  await expect(page.locator('.matrix-panel')).toBeVisible()
  const publishedCell = page.getByRole('link', {
    name: '内容创作者与生成内容：6 个项目',
  })
  await expect(publishedCell).toBeVisible()
  await publishedCell.click()
  await expect(page).toHaveURL(
    /user=content_creators.*jtbd=generate_content.*analysis=approved/,
  )
  await expect(page.locator('.explorer__summary')).toContainText('找到 6 个项目')
})

test('reports publish a deterministic digest of approved project analyses', async ({
  page,
}) => {
  await page.goto('/reports')

  await expect(
    page.getByRole('heading', { name: '近期完成审核的项目观察' }),
  ).toBeVisible()
  await expect(page.getByText(/最近完成证据审核的 12 个项目覆盖 7 个主领域/)).toBeVisible()
  await expect(page.getByText('49 条已绑定证据')).toBeVisible()
  await expect(page.getByText('Waggle', { exact: true })).toBeVisible()
  await expect(page.getByText('Scribix', { exact: true })).toBeVisible()
  await expect(page.getByText('PUBLICATION / PENDING')).toHaveCount(0)
})

test('methodology exposes deterministic Agent production health', async ({ page }) => {
  await page.goto('/methodology')

  await expect(
    page.getByRole('heading', { name: 'Agent 分析生产健康' }),
  ).toBeVisible()
  await expect(page.getByText('正式分析', { exact: true }).locator('..')).toContainText(
    '42',
  )
  await expect(page.getByText('声明证据覆盖率').locator('..')).toContainText('100%')
  await expect(page.getByText('记录中位耗时').locator('..')).toContainText('6 分钟')
  await expect(page.getByText('证据记录').locator('..')).toContainText('114')
  await expect(page.getByText('用量遥测覆盖率').locator('..')).toContainText('0%')
  await expect(page.getByText('人工复核率', { exact: true }).locator('..')).toContainText(
    '2.4%',
  )
  await expect(page.getByText('复核修正率', { exact: true }).locator('..')).toContainText(
    '100%',
  )
  await expect(page.getByRole('link', { name: 'Fin-Agent' })).toBeVisible()
  await expect(page.getByText('已复核 · 有修正')).toBeVisible()
  await expect(page.getByText('未提供').first()).toBeVisible()
  await expect(page.getByText('gpt-5.6 · 40')).toBeVisible()
  await expect(
    page.getByRole('heading', { name: '来源、身份与链接健康' }),
  ).toBeVisible()
  await expect(page.getByText('来源解析覆盖率').locator('..')).toContainText('99.9%')
  await expect(page.getByText('身份候选复核覆盖率').locator('..')).toContainText('100%')
  await expect(page.getByText('待复核身份候选').locator('..')).toContainText('0')
  await expect(
    page.getByText('来源身份冲突', { exact: true }).locator('..'),
  ).toContainText('24')
  await expect(page.getByText('链接检查覆盖率').locator('..')).toContainText('29.5%')
  await expect(page.getByText('已检查链接可达率').locator('..')).toContainText('78.5%')
  await expect(page.getByText('已确认失效链接').locator('..')).toContainText('0')
})

test('core pages have no serious automated accessibility violations', async ({ page }) => {
  for (const path of [
    '/',
    '/projects',
    '/trends',
    '/landscape',
    '/reports',
    '/methodology',
    '/projects/project-31c289066f0b7a4c2552',
  ]) {
    await page.goto(path)
    await page.waitForLoadState('networkidle')
    const results = await new AxeBuilder({ page }).analyze()
    expect(
      results.violations.filter((violation) =>
        ['serious', 'critical'].includes(violation.impact ?? ''),
      ),
      `Accessibility violations on ${path}`,
    ).toEqual([])
  }
})

test('browser payloads stay within the current static performance budget', async ({ page }) => {
  await page.goto('/projects')
  await page.waitForLoadState('networkidle')
  const resources = await page.evaluate(() =>
    performance.getEntriesByType('resource').map((entry) => {
      const resource = entry as PerformanceResourceTiming
      return {
        name: resource.name,
        initiatorType: resource.initiatorType,
        decodedBodySize: resource.decodedBodySize,
      }
    }),
  )
  const scripts = resources.filter((resource) => resource.initiatorType === 'script')
  const projectIndex = resources.find((resource) => resource.name.endsWith('/projects.json'))

  expect(Math.max(...scripts.map((resource) => resource.decodedBodySize))).toBeLessThan(
    650_000,
  )
  expect(
    scripts.reduce((total, resource) => total + resource.decodedBodySize, 0),
  ).toBeLessThan(850_000)
  expect(projectIndex?.decodedBodySize).toBeLessThan(2_000_000)
})

test('mobile product pages do not overflow the viewport', async ({ page }) => {
  for (const path of [
    '/',
    '/projects?analysis=approved&delivery=local_first&technology=tauri',
    '/reports',
    '/methodology',
    '/projects/project-31c289066f0b7a4c2552',
  ]) {
    await page.goto(path)
    await page.waitForLoadState('networkidle')
    const dimensions = await page.evaluate(() => ({
      viewport: window.innerWidth,
      content: document.documentElement.scrollWidth,
    }))
    expect(dimensions.content).toBeLessThanOrEqual(dimensions.viewport + 1)
  }
})

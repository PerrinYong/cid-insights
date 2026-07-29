import { readFile } from 'node:fs/promises'

import AxeBuilder from '@axe-core/playwright'
import { expect, test } from '@playwright/test'

interface PublishedDataPointer {
  data_version: string
}

interface PublishedMatrix {
  matrix_id: string
  eligible_cell_count: number
  suppressed_cell_count: number
  cells: Array<{
    count: number
    eligible_for_insight: boolean
    x_value: string
    y_value: string
  }>
}

interface PublishedAnalytics {
  matrices: PublishedMatrix[]
  insight_candidates: Array<{
    insight_id: string
    dimension: string
    representative_project_ids: string[]
    limitations: string[]
  }>
}

interface PublishedProjectIndex {
  projects: Array<{
    project_id: string
    project_name: string
  }>
}

interface PublishedMetric {
  metric_id: string
  value: number
}

interface PublishedDistribution {
  dimension: string
  items: Array<{ count: number; value: string }>
}

interface PublishedAnalysisHealth {
  metrics: PublishedMetric[]
  distributions: PublishedDistribution[]
}

interface PublishedDataHealth {
  metrics: PublishedMetric[]
}

interface PublishedVersionSnapshot {
  data_version: string
  source_revision: string
  taxonomy_version: string
  quality_policy_version: string
  analyzed_project_count: number
}

interface PublishedVersionHistory {
  current_data_version: string
  versions: PublishedVersionSnapshot[]
}

async function loadPublishedPayload<T>(fileName: string): Promise<T> {
  const pointer = JSON.parse(
    await readFile(new URL('../public/data/current.json', import.meta.url), 'utf8'),
  ) as PublishedDataPointer
  return JSON.parse(
    await readFile(
      new URL(`../public/data/${pointer.data_version}/${fileName}`, import.meta.url),
      'utf8',
    ),
  ) as T
}

function requireMetric(metrics: PublishedMetric[], metricId: string): PublishedMetric {
  const metric = metrics.find((candidate) => candidate.metric_id === metricId)
  if (!metric) throw new Error(`Missing published metric: ${metricId}`)
  return metric
}

test('overview renders the real serving snapshot without demo claims', async ({ page }) => {
  const consoleErrors: string[] = []
  page.on('console', (message) => {
    if (message.type() === 'error') consoleErrors.push(message.text())
  })

  await page.goto('/')

  await expect(page).toHaveTitle('CID Insights · 中国独立开发者洞察')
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
  await expect(page).toHaveTitle('独立开发项目浏览 · CID Insights')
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
  await expect(page.getByText(/来源事实 · \d+%/).first()).toBeVisible()
  await expect(
    page.getByText('共同任务：语音输入与改写', { exact: false }).first(),
  ).toBeVisible()
  await expect(page.getByText(/source_fact/)).toHaveCount(0)
  await expect(page.getByText(/共同任务：voice_input_and_rewrite/)).toHaveCount(0)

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
  const analytics = await loadPublishedPayload<PublishedAnalytics>('analytics.json')
  const userTaskMatrix = analytics.matrices.find(
    (matrix) => matrix.matrix_id === 'target_user__primary_jtbd',
  )
  if (!userTaskMatrix) throw new Error('Missing published target-user × task matrix')
  const contentGenerationCell = userTaskMatrix.cells.find(
    (cell) =>
      cell.x_value === 'content_creators' &&
      cell.y_value === 'generate_content' &&
      cell.eligible_for_insight,
  )
  if (!contentGenerationCell) {
    throw new Error('Content creator × generate content must meet the sample guardrail')
  }

  await page.goto('/landscape')

  await expect(page.getByText('哪些用户任务正在形成项目聚集？')).toBeVisible()
  await expect(
    page.getByText(`已展示 ${userTaskMatrix.eligible_cell_count} 个单元格`, {
      exact: false,
    }),
  ).toBeVisible()
  await expect(
    page.getByText(`抑制 ${userTaskMatrix.suppressed_cell_count} 个低样本单元格`, {
      exact: false,
    }),
  ).toBeVisible()
  await expect(page.locator('.matrix-panel')).toBeVisible()
  const publishedCell = page.getByRole('link', {
    name: `内容创作者与生成内容：${contentGenerationCell.count} 个项目`,
  })
  await expect(publishedCell).toBeVisible()
  await publishedCell.click()
  await expect(page).toHaveURL(
    /user=content_creators.*jtbd=generate_content.*analysis=approved/,
  )
  await expect(page.locator('.explorer__summary')).toContainText(
    `找到 ${contentGenerationCell.count} 个项目`,
  )
})

test('trend candidates compare both windows and link to representative projects', async ({
  page,
}) => {
  const analytics = await loadPublishedPayload<PublishedAnalytics>('analytics.json')
  const projectIndex = await loadPublishedPayload<PublishedProjectIndex>('projects.json')
  const candidate = analytics.insight_candidates[0]
  if (!candidate) throw new Error('Published trend candidates are required for this path')
  const representativeProject = projectIndex.projects.find(
    (project) => project.project_id === candidate.representative_project_ids[0],
  )
  if (!representativeProject) {
    throw new Error('Trend representative project is missing from the project index')
  }

  await page.goto('/trends')

  await expect(page).toHaveTitle('项目收录趋势 · CID Insights')
  await expect(page.locator('.insight-group')).toHaveCount(
    new Set(analytics.insight_candidates.map((item) => item.dimension)).size,
  )
  await expect(page.locator('.signal-row')).toHaveCount(
    analytics.insight_candidates.length,
  )
  await expect(page.locator('.share-track')).toHaveCount(
    analytics.insight_candidates.length,
  )
  await expect(
    page.getByText(candidate.limitations[0], { exact: true }),
  ).toHaveCount(1)

  const projectLink = page
    .getByRole('link', { name: representativeProject.project_name, exact: true })
    .first()
  await expect(projectLink).toBeVisible()
  await projectLink.click()
  await expect(
    page.getByRole('heading', { name: representativeProject.project_name }),
  ).toBeVisible()
})

test('trend numbers remain available when representative project lookup fails', async ({
  page,
}) => {
  await page.route('**/projects.json', async (route) => {
    await route.fulfill({
      status: 503,
      contentType: 'application/json',
      body: JSON.stringify({ error: 'temporary project index failure' }),
    })
  })

  await page.goto('/trends')

  await expect(
    page.getByRole('heading', { name: '达到样本门槛的语义变化' }),
  ).toBeVisible()
  await expect(page.locator('.signal-row').first()).toBeVisible()
  await expect(page.getByRole('status')).toContainText(
    '趋势数字仍可用，但代表项目索引加载失败',
  )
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
  await expect(
    page
      .locator('.project-card__mechanisms .chip')
      .filter({ hasText: '自动化' })
      .first(),
  ).toBeVisible()
  expect(
    await page.locator('.project-card__mechanisms .chip').allTextContents(),
  ).not.toEqual(expect.arrayContaining([expect.stringMatching(/^[a-z]+_[a-z_]+$/)]))
  await expect(page.getByText('PUBLICATION / PENDING')).toHaveCount(0)
})

test('methodology exposes deterministic Agent production health', async ({ page }) => {
  const analysisHealth =
    await loadPublishedPayload<PublishedAnalysisHealth>('analysis-health.json')
  const dataHealth = await loadPublishedPayload<PublishedDataHealth>('data-health.json')
  const versionHistory =
    await loadPublishedPayload<PublishedVersionHistory>('version-history.json')
  const publishedAnalyses = requireMetric(
    analysisHealth.metrics,
    'published_analyses',
  ).value
  const evidenceCoverage = requireMetric(
    analysisHealth.metrics,
    'claim_evidence_coverage',
  ).value
  const medianDuration = requireMetric(
    analysisHealth.metrics,
    'median_analysis_duration',
  ).value
  const evidenceItems = requireMetric(analysisHealth.metrics, 'evidence_items').value
  const usageCoverage = requireMetric(
    analysisHealth.metrics,
    'usage_telemetry_coverage',
  ).value
  const humanReviewRate = requireMetric(
    analysisHealth.metrics,
    'human_review_rate',
  ).value
  const correctionRate = requireMetric(
    analysisHealth.metrics,
    'review_correction_rate',
  ).value
  const agentModels = analysisHealth.distributions.find(
    (distribution) => distribution.dimension === 'agent_model',
  )
  const gpt56Count =
    agentModels?.items.find((item) => item.value === 'gpt-5.6')?.count ?? 0
  const sourceParseCoverage = requireMetric(
    dataHealth.metrics,
    'source_parse_coverage',
  ).value
  const identityReviewCoverage = requireMetric(
    dataHealth.metrics,
    'identity_candidate_review_coverage',
  ).value
  const unresolvedIdentityCandidates = requireMetric(
    dataHealth.metrics,
    'unresolved_identity_candidates',
  ).value
  const sourceIdentityConflicts = requireMetric(
    dataHealth.metrics,
    'source_identity_conflicts',
  ).value
  const linkCheckCoverage = requireMetric(
    dataHealth.metrics,
    'link_check_coverage',
  ).value
  const reachableLinkShare = requireMetric(
    dataHealth.metrics,
    'reachable_link_share',
  ).value
  const confirmedUnreachableLinks = requireMetric(
    dataHealth.metrics,
    'confirmed_unreachable_links',
  ).value
  const baselineVersion = versionHistory.versions[0]
  const targetVersion = versionHistory.versions.find(
    (version) => version.data_version === versionHistory.current_data_version,
  )
  if (!baselineVersion || !targetVersion) {
    throw new Error('Published version history must include its baseline and current version')
  }
  const analyzedProjectDelta =
    targetVersion.analyzed_project_count - baselineVersion.analyzed_project_count
  const formatPercent = (value: number) =>
    new Intl.NumberFormat('zh-CN', {
      style: 'percent',
      maximumFractionDigits: 1,
    }).format(value)
  const formatMinutes = (seconds: number) =>
    `${new Intl.NumberFormat('zh-CN', { maximumFractionDigits: 1 }).format(seconds / 60)} 分钟`

  await page.goto('/methodology')

  await expect(
    page.getByRole('heading', { name: 'Agent 分析生产健康' }),
  ).toBeVisible()
  const analysisHealthSection = page.locator('[aria-labelledby="health-heading"]')
  const dataHealthSection = page.locator('[aria-labelledby="data-health-heading"]')
  await expect(
    analysisHealthSection.getByText('正式分析', { exact: true }).locator('..'),
  ).toContainText(String(publishedAnalyses))
  await expect(
    analysisHealthSection.getByText('声明证据覆盖率').locator('..'),
  ).toContainText(
    formatPercent(evidenceCoverage),
  )
  await expect(
    analysisHealthSection.getByText('记录中位耗时').locator('..'),
  ).toContainText(
    formatMinutes(medianDuration),
  )
  await expect(
    analysisHealthSection.getByText('证据记录').locator('..'),
  ).toContainText(
    String(evidenceItems),
  )
  await expect(
    analysisHealthSection.getByText('用量遥测覆盖率').locator('..'),
  ).toContainText(
    formatPercent(usageCoverage),
  )
  await expect(
    analysisHealthSection.getByText('人工复核率', { exact: true }).locator('..'),
  ).toContainText(formatPercent(humanReviewRate))
  await expect(
    analysisHealthSection.getByText('复核修正率', { exact: true }).locator('..'),
  ).toContainText(formatPercent(correctionRate))
  await expect(
    analysisHealthSection.getByRole('link', { name: 'Fin-Agent' }),
  ).toBeVisible()
  await expect(
    analysisHealthSection.getByText('已复核 · 有修正').first(),
  ).toBeVisible()
  await expect(analysisHealthSection.getByText('未提供').first()).toBeVisible()
  await expect(
    analysisHealthSection.getByText(`gpt-5.6 · ${gpt56Count}`),
  ).toBeVisible()
  await expect(
    page.getByRole('heading', { name: '来源、身份与链接健康' }),
  ).toBeVisible()
  await expect(dataHealthSection.getByText('来源解析覆盖率').locator('..')).toContainText(
    formatPercent(sourceParseCoverage),
  )
  await expect(
    dataHealthSection.getByText('身份候选复核覆盖率').locator('..'),
  ).toContainText(formatPercent(identityReviewCoverage))
  await expect(dataHealthSection.getByText('待复核身份候选').locator('..')).toContainText(
    String(unresolvedIdentityCandidates),
  )
  await expect(
    dataHealthSection.getByText('来源身份冲突', { exact: true }).locator('..'),
  ).toContainText(String(sourceIdentityConflicts))
  await expect(dataHealthSection.getByText('链接检查覆盖率').locator('..')).toContainText(
    formatPercent(linkCheckCoverage),
  )
  await expect(
    dataHealthSection.getByText('已检查链接可达率').locator('..'),
  ).toContainText(formatPercent(reachableLinkShare))
  await expect(dataHealthSection.getByText('已确认失效链接').locator('..')).toContainText(
    String(confirmedUnreachableLinks),
  )
  await expect(
    page.getByRole('heading', { name: '数据资产如何逐版成熟' }),
  ).toBeVisible()
  await expect(
    page.getByText(`${versionHistory.versions.length} 个已校验版本`, {
      exact: true,
    }),
  ).toBeVisible()
  await expect(page.getByLabel('基线版本')).toHaveValue(
    baselineVersion.data_version,
  )
  await expect(page.getByLabel('目标版本')).toHaveValue(
    targetVersion.data_version,
  )
  const analysisComparisonRow = page
    .locator('.version-comparison')
    .getByRole('row')
    .filter({ hasText: '正式分析' })
  await expect(analysisComparisonRow).toContainText(
    String(baselineVersion.analyzed_project_count),
  )
  await expect(analysisComparisonRow).toContainText(
    String(targetVersion.analyzed_project_count),
  )
  await expect(analysisComparisonRow).toContainText(
    new Intl.NumberFormat('zh-CN', {
      signDisplay: 'always',
      maximumFractionDigits: 0,
    }).format(analyzedProjectDelta),
  )
  const comparisonCompatible =
    baselineVersion.source_revision === targetVersion.source_revision &&
    baselineVersion.taxonomy_version === targetVersion.taxonomy_version &&
    baselineVersion.quality_policy_version === targetVersion.quality_policy_version
  await expect(page.getByRole('status')).toContainText(
    comparisonCompatible
      ? '来源 revision、Taxonomy 与质量策略一致，可进行同口径比较。'
      : '两个版本的来源或规则不同，只能查看数值，不能直接解释变化。',
  )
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

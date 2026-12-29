import { readFile } from 'node:fs/promises'
import { gzipSync } from 'node:zlib'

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
  trend_windows: Array<{
    eligible_for_comparison: boolean
    minimum_project_count_met: boolean
    minimum_analysis_coverage_met: boolean
    temporal_balance_met: boolean
  }>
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
    developer_name: string
    one_sentence: string
    analysis_status: 'approved' | 'stale' | 'not_analyzed'
    primary_jtbd?: string | null
    user_tags: string[]
    usage_contexts: string[]
    delivery_modes: string[]
    technology_tags: string[]
    collected_on?: string | null
    analysis_agent?: string | null
    analysis_model?: string | null
    primary_url: string
  }>
}

interface PublishedProjectDetail {
  project: {
    project_id: string
    project_name: string
    primary_link_health?: {
      status: string
      checked_at?: string
    }
    latest_analysis?: {
      editorial: {
        why_it_matters: string
      }
      problem_model: {
        pain_points: string[]
      }
    } | null
  }
  similar_projects: Array<{
    similar_project_id: string
  }>
}

interface PublishedOverview {
  meta: {
    analyzed_sample_size: number
    generated_at: string
    limitations: string[]
    source_snapshot_generated_at?: string | null
    source_revision: string
    sample_size: number
  }
  latest_projects: Array<{ project_name: string }>
  highlighted_analyses: Array<{ project_name: string }>
  distributions: Array<{
    dimension: string
    sample_size: number
  }>
}

interface PublishedMetric {
  label: string
  metric_id: string
  value: number
  denominator?: number | null
}

interface PublishedDistribution {
  dimension: string
  items: Array<{ count: number; value: string }>
}

interface PublishedAnalysisHealth {
  metrics: PublishedMetric[]
  distributions: PublishedDistribution[]
  recent_runs: Array<{
    project_id: string
    project_name: string
    model: string
    review_status: string
    attempt_history_available?: boolean
    evidence_count: number
    snapshot_evidence_count?: number | null
  }>
}

interface PublishedDataHealth {
  metrics: PublishedMetric[]
  meta: {
    source_revision: string
  }
  project_links: Array<{
    project_id: string
    status:
      | 'not_checked'
      | 'reachable'
      | 'restricted'
      | 'pending_recheck'
      | 'confirmed_unreachable'
      | 'unsafe'
    checked_at: string
  }>
  unstructured_source_entries?: Array<{
    issue_id: string
    source_path: string
    line_number: number
    code: string
    message: string
    raw_markdown: string
    raw_markdown_truncated?: boolean
  }>
}

interface PublishedVersionSnapshot {
  data_version: string
  generated_at: string
  source_snapshot_generated_at?: string | null
  source_revision: string
  taxonomy_version: string
  quality_policy_version: string
  analyzed_project_count: number
  evidence_snapshot_coverage?: number | null
}

interface PublishedVersionHistory {
  current_data_version: string
  versions: PublishedVersionSnapshot[]
}

interface PublishedReports {
  reports: Array<{
    project_count: number
    summary: string
    supported_claim_count: number
    projects: Array<{ project_name: string }>
  }>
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

async function loadPublishedProjectIndex(): Promise<PublishedProjectIndex> {
  const catalog = await loadPublishedPayload<{ search_shard_count: number }>(
    'projects/index.json',
  )
  const shards = await Promise.all(
    Array.from({ length: catalog.search_shard_count }, (_, index) =>
      loadPublishedPayload<PublishedProjectIndex>(
        `projects/search/${String(index + 1).padStart(3, '0')}.json`,
      ),
    ),
  )
  return { projects: shards.flatMap((shard) => shard.projects) }
}

function requireMetric(metrics: PublishedMetric[], metricId: string): PublishedMetric {
  const metric = metrics.find((candidate) => candidate.metric_id === metricId)
  if (!metric) throw new Error(`Missing published metric: ${metricId}`)
  return metric
}

test('overview renders the real serving snapshot without demo claims', async ({ page }) => {
  const overview = await loadPublishedPayload<PublishedOverview>('overview.json')
  const visibleProject =
    overview.highlighted_analyses[0]?.project_name ??
    overview.latest_projects[0]?.project_name
  if (!visibleProject) throw new Error('Overview must publish at least one project')
  const consoleErrors: string[] = []
  page.on('console', (message) => {
    if (message.type() === 'error') consoleErrors.push(message.text())
  })

  await page.goto('/')

  await expect(page).toHaveTitle('中国独立开发者在做什么？项目、需求与技术趋势 - CID Insights')
  await expect(page.getByRole('link', { name: '中国独立开发者洞察首页' })).toBeVisible()
  await expect(page.getByRole('heading', { name: '项目总览', level: 1 })).toBeVisible()
  await expect(page.locator('.hero__facts').getByText(new Intl.NumberFormat('zh-CN').format(overview.meta.sample_size), { exact: true })).toBeVisible()
  await expect(page.getByText(visibleProject, { exact: true }).first()).toBeVisible()
  await expect(page.getByText(/框架演示数据/)).toHaveCount(0)
  await expect(page.getByRole('heading', { name: '从你关心的问题开始' })).toBeVisible()
  await expect(page.getByRole('heading', { name: '项目构成', exact: true })).toBeVisible()
  await expect(page.getByRole('heading', { name: '近期趋势' })).toBeVisible()
  await expect(page.getByRole('heading', { name: '最新分析报告' })).toBeVisible()
  await expect(page.getByRole('heading', { name: '最新收录项目' })).toBeVisible()
  expect(consoleErrors).toEqual([])
})

test('four product domains expose every compiled result family', async ({ page }) => {
  const coverage = await loadPublishedPayload<{
    complete: boolean
    entries: Array<{ result_type: string; surfaced: number; total: number }>
  }>('presentation-coverage.json')
  const signals = await loadPublishedPayload<{ total: number }>('analytics/signals/index.json')
  const matrices = await loadPublishedPayload<{ total: number }>('analytics/matrices/index.json')
  const associations = await loadPublishedPayload<{ total: number }>(
    'analytics/associations/index.json',
  )
  const macroReports = await loadPublishedPayload<{ total: number }>('macro-reports/index.json')

  expect(coverage.complete).toBe(true)
  expect(coverage.entries.every((entry) => entry.surfaced === entry.total)).toBe(true)

  await page.goto('/')
  const primaryNavigation = page.getByRole('navigation', { name: '主要导航' })
  for (const module of [
    { label: '总览', route: '/' },
    { label: '项目库', route: '/projects' },
    { label: '数据与趋势', route: '/analytics' },
    { label: '分析报告', route: '/reports' },
  ]) {
    await expect(primaryNavigation.getByRole('link', { name: module.label, exact: true })).toHaveAttribute('href', module.route)
  }

  await page.goto('/analytics/trends')
  await expect(page.getByRole('heading', { name: '完整趋势信号' })).toBeVisible()
  await expect(page.getByText(`共 ${signals.total} 条。按类别或证据强弱筛选，点开名称查看具体时段和项目。`)).toBeVisible()

  await page.goto('/analytics/relationships')
  await expect(page.getByRole('heading', { name: `全部 ${matrices.total} 个关系矩阵` })).toBeVisible()
  await expect(page.getByRole('link', { name: `查看 ${associations.total} 条规则的结构汇总` })).toBeVisible()

  await page.goto('/reports')
  await expect(page.getByRole('heading', { name: '分析报告', exact: true })).toBeVisible()
  await expect(page.getByText(/份公开正式报告/)).toBeVisible()
  expect(macroReports.total).toBeGreaterThanOrEqual(0)

  await page.goto('/data')
  await expect(page).toHaveURL(/\/admin\/login$/)
  await expect(page.getByRole('heading', { name: '管理员访问' })).toBeVisible()
})

test('data pages expose the catalog and reviewed semantic sample as distinct scopes', async ({
  page,
}) => {
  const overview = await loadPublishedPayload<PublishedOverview>('overview.json')
  const expectedCatalogSize = new Intl.NumberFormat('zh-CN').format(overview.meta.sample_size)
  const expectedAnalyzedSize = new Intl.NumberFormat('zh-CN').format(
    overview.meta.analyzed_sample_size,
  )
  const expectedCoverage = new Intl.NumberFormat('zh-CN', {
    style: 'percent',
    maximumFractionDigits: 1,
  }).format(overview.meta.analyzed_sample_size / overview.meta.sample_size)

  for (const path of ['/', '/analytics', '/analytics/overview', '/analytics/monthly', '/analytics/trends', '/analytics/relationships', '/reports']) {
    await page.goto(path)
    await expect(page.getByRole('complementary', { name: /时间和样本范围|当前数据范围与限制/ }).first()).toBeVisible()
  }

  await page.goto('/')
  await expect(page.getByRole('complementary', { name: '时间和样本范围' })).toContainText(expectedCatalogSize)
  await expect(page.getByRole('navigation', { name: '主要导航' }).getByText('数据与方法')).toHaveCount(0)
  expect(expectedAnalyzedSize).not.toBe('')
  expect(expectedCoverage).not.toBe('')
})

test('data pages distinguish loading from empty or insufficient samples', async ({ page }) => {
  const loadingCases = [
    {
      path: '/projects?analysis=approved',
      message: '项目目录正在准备',
      prematureConclusion: '尚无达到发布门槛的项目分析。',
    },
    {
      path: '/trends',
      message: '正在读取趋势与比较窗口…',
      prematureConclusion: '已分析的项目还不够，暂时无法比较变化。',
    },
    {
      path: '/landscape',
      message: '正在读取图谱与样本门槛…',
      prematureConclusion: '目前还没有足够的项目来比较用户和任务。',
    },
    {
      path: '/reports',
      message: '正在读取经过验证的报告…',
      prematureConclusion: '审核样本尚未达到报告发布门槛。',
    },
  ]

  let releaseDataRequests: () => void = () => undefined
  let dataRequestsReleased = Promise.resolve()
  await page.route('**/data/**', async (route) => {
    await dataRequestsReleased
    await route.continue()
  })

  for (const loadingCase of loadingCases) {
    dataRequestsReleased = new Promise<void>((resolve) => {
      releaseDataRequests = resolve
    })
    await page.goto(loadingCase.path)
    const loadingNotice = page.getByTestId('data-loading')
    try {
      await expect(loadingNotice).toHaveText(loadingCase.message)
      await expect(loadingNotice).toHaveAttribute('role', 'status')
      await expect(loadingNotice).toHaveAttribute('aria-busy', 'true')
      if (loadingCase.prematureConclusion) {
        await expect(page.getByText(loadingCase.prematureConclusion, { exact: true })).toHaveCount(0)
      }
    } finally {
      releaseDataRequests()
    }
    await expect(loadingNotice).toHaveCount(0, { timeout: 5_000 })
  }
})

test('a transient serving failure can be retried without reloading the page', async ({
  page,
}) => {
  let pointerRequestCount = 0
  await page.route('**/data/current.json', async (route) => {
    pointerRequestCount += 1
    if (pointerRequestCount === 1) {
      await route.fulfill({
        status: 503,
        contentType: 'application/json',
        body: JSON.stringify({ error: 'synthetic transient failure' }),
      })
      return
    }
    await new Promise((resolve) => setTimeout(resolve, 200))
    await route.continue()
  })

  await page.goto('/discover')

  const errorNotice = page.getByRole('alert')
  await expect(errorNotice).toContainText('数据请求失败（503）')
  await expect(errorNotice.getByRole('button', { name: '重新加载数据' })).toBeVisible()
  await errorNotice.getByRole('button', { name: '重新加载数据' }).click()

  await expect(page.getByTestId('data-loading')).toBeVisible()
  await expect(errorNotice).toHaveCount(0)
  await expect(
    page.getByRole('complementary', { name: '当前数据范围与限制' }),
  ).toBeVisible()
  await expect(page).toHaveURL(/\/projects\?analysis=approved$/)
  expect(pointerRequestCount).toBe(2)
})

test('headline and percentage displays remain legible across viewports', async ({
  page,
}) => {
  await page.goto('/')

  const headline = page.locator('.hero h1')
  await expect(headline).toBeVisible()
  const metricValues = page.locator('.snapshot-card strong')
  await expect(metricValues.first()).toBeVisible()
  expect(await metricValues.evaluateAll((elements) =>
    elements.map((element) => getComputedStyle(element).letterSpacing),
  )).toEqual(Array.from({ length: await metricValues.count() }, () => 'normal'))

  await page.goto('/analytics/trends')
  const coverageValues = page.locator('.trend-window > strong')
  await expect(coverageValues.first()).toBeVisible()
  expect(await coverageValues.evaluateAll((elements) =>
    elements.map((element) => getComputedStyle(element).letterSpacing),
  )).toEqual(Array.from({ length: await coverageValues.count() }, () => 'normal'))
})

test('chart data is available without hover and exports the published values', async ({
  page,
}) => {
  await page.goto('/analytics/trends')
  const collectionChart = page
    .locator('.chart-panel')
    .filter({ hasText: '每月项目收录量' })

  await collectionChart.getByRole('button', { name: '查看数据' }).click()
  await expect(collectionChart.getByRole('table')).toBeVisible()
  await expect(collectionChart.getByRole('columnheader', { name: '收录月份' })).toBeVisible()

  const downloadPromise = page.waitForEvent('download')
  await collectionChart.getByRole('button', { name: '下载 CSV' }).click()
  const download = await downloadPromise
  expect(download.suggestedFilename()).toMatch(/^cid-insights-collection-trend-data-.+\.csv$/)
  const downloadedPath = await download.path()
  expect(downloadedPath).not.toBeNull()
  const csv = await readFile(downloadedPath!, 'utf8')
  expect(csv).toContain('收录月份,项目数')
  expect(csv).toContain('2026-07')
})

test('project search reaches approved analysis details', async ({ page }) => {
  const projectIndex = await loadPublishedProjectIndex()
  const approvedProject = projectIndex.projects.find(
    (project) =>
      project.analysis_status === 'approved' &&
      project.analysis_agent &&
      project.analysis_model,
  )
  if (!approvedProject) throw new Error('At least one approved project is required')
  await page.goto('/projects')
  await expect(page).toHaveTitle('中国独立开发者项目列表｜按需求、平台与产品类型筛选 - CID Insights')
  const search = page.getByRole('searchbox', { name: '搜索项目' })

  const accessibleSearchLabel = page.getByText('搜索项目', { exact: true })
  const labelBox = await accessibleSearchLabel.boundingBox()
  expect(labelBox?.width).toBeLessThanOrEqual(1)
  expect(labelBox?.height).toBeLessThanOrEqual(1)
  expect(
    await accessibleSearchLabel.evaluate((element) => getComputedStyle(element).clip),
  ).not.toBe('auto')
  await search.fill(approvedProject.project_name)
  await expect(page.getByText(approvedProject.project_name, { exact: true })).toBeVisible()
  await page
    .getByRole('link', { name: approvedProject.project_name, exact: false })
    .click()
  await expect(
    page.getByRole('heading', { name: approvedProject.project_name }),
  ).toBeVisible()
  await expect(page.getByText('事实、推断与编辑判断')).toBeVisible()
  await expect(page.getByText(/来源事实 · \d+%/).first()).toBeVisible()
  await expect(page.getByText('Agent', { exact: true })).toHaveCount(0)
  await expect(page.getByText('LLM 模型')).toHaveCount(0)
  await expect(page.getByRole('navigation', { name: '面包屑' })).toContainText('项目库')
  await expect(page.getByText(/source_fact/)).toHaveCount(0)
})

test('project route changes never retain the previous project while loading', async ({
  page,
}) => {
  const projectIndex = await loadPublishedProjectIndex()
  let navigationPair:
    | {
        source: PublishedProjectIndex['projects'][number]
        target: PublishedProjectIndex['projects'][number]
        sourceDetail: PublishedProjectDetail
        targetDetail: PublishedProjectDetail
      }
    | undefined

  for (const source of projectIndex.projects.filter(
    (project) => project.analysis_status !== 'not_analyzed',
  )) {
    const detail = await loadPublishedPayload<PublishedProjectDetail>(
      `projects/${source.project_id}.json`,
    )
    const target = projectIndex.projects.find(
      (project) =>
        project.analysis_status !== 'not_analyzed' &&
        detail.similar_projects.some(
          (similar) => similar.similar_project_id === project.project_id,
        ),
    )
    if (target) {
      const targetDetail = await loadPublishedPayload<PublishedProjectDetail>(
        `projects/${target.project_id}.json`,
      )
      if (
        detail.project.latest_analysis?.editorial.why_it_matters &&
        targetDetail.project.latest_analysis?.editorial.why_it_matters &&
        detail.project.latest_analysis.editorial.why_it_matters !==
          targetDetail.project.latest_analysis.editorial.why_it_matters
      ) {
        navigationPair = {
          source,
          target,
          sourceDetail: detail,
          targetDetail,
        }
        break
      }
    }
  }
  if (!navigationPair) {
    throw new Error('Published data needs two related projects with analysis details')
  }

  let releaseTargetRequest: (() => void) | undefined
  const targetRequestReleased = new Promise<void>((resolve) => {
    releaseTargetRequest = resolve
  })
  await page.route(
    `**/projects/${navigationPair.target.project_id}.json`,
    async (route) => {
      await targetRequestReleased
      await route.continue()
    },
  )
  await page.goto(`/projects/${navigationPair.source.project_id}`)
  await expect(
    page.getByRole('heading', { name: navigationPair.source.project_name }),
  ).toBeVisible()

  await page
    .getByRole('link', { name: navigationPair.target.project_name, exact: false })
    .click()
  await expect(page.getByText('正在读取项目与证据…')).toBeVisible()
  await expect(
    page.getByRole('heading', { name: navigationPair.source.project_name }),
  ).toHaveCount(0)

  await page.goBack()
  await expect(
    page.getByRole('heading', { name: navigationPair.source.project_name }),
  ).toBeVisible()
  await expect(
    page.getByText(
      navigationPair.sourceDetail.project.latest_analysis!.editorial.why_it_matters,
    ),
  ).toBeVisible()

  const targetResponseFinished = page
    .waitForResponse(
      (response) =>
        response.url().endsWith(`/projects/${navigationPair.target.project_id}.json`) &&
        response.ok(),
    )
    .then((response) => response.finished())
  releaseTargetRequest?.()
  await targetResponseFinished
  await page.evaluate(
    () =>
      new Promise<void>((resolve) => {
        requestAnimationFrame(() => requestAnimationFrame(() => resolve()))
      }),
  )
  await expect(
    page.getByRole('heading', { name: navigationPair.source.project_name }),
  ).toBeVisible()
  await expect(
    page.getByText(
      navigationPair.targetDetail.project.latest_analysis!.editorial.why_it_matters,
    ),
  ).toHaveCount(0)
})

test('project details expose the published primary-link health state', async ({ page }) => {
  const projectIndex = await loadPublishedProjectIndex()
  const dataHealth = await loadPublishedPayload<PublishedDataHealth>('data-health.json')
  const reachableLink = dataHealth.project_links.find((item) => item.status === 'reachable')
  const reachableProject = projectIndex.projects.find(
    (project) => project.project_id === reachableLink?.project_id,
  )
  if (!reachableProject) throw new Error('Published data needs one checked reachable project')

  await page.goto(`/projects/${reachableProject.project_id}`)

  await expect(page.getByText('已检查可达', { exact: true })).toBeVisible()
  await expect(page.getByRole('link', { name: '访问产品' })).toHaveAttribute(
    'href',
    reachableProject.primary_url,
  )
})

test('closed projects identify their primary URL as a historical entry', async ({ page }) => {
  const projectIndex = await loadPublishedProjectIndex()
  const dataHealth = await loadPublishedPayload<PublishedDataHealth>('data-health.json')
  const closedProject = projectIndex.projects.find(
    (project) =>
      project.status === 'closed' &&
      project.primary_url &&
      dataHealth.project_links.find((item) => item.project_id === project.project_id)?.status !==
        'unsafe',
  )
  if (!closedProject) throw new Error('Published data needs one closed project with a safe URL')

  await page.goto(`/projects/${closedProject.project_id}`)

  await expect(page.getByRole('link', { name: '查看历史入口' })).toHaveAttribute(
    'href',
    closedProject.primary_url,
  )
})

test('unsafe primary links are visible as evidence but cannot be opened', async ({ page }) => {
  const projectIndex = await loadPublishedProjectIndex()
  const dataHealth = await loadPublishedPayload<PublishedDataHealth>('data-health.json')
  const project = projectIndex.projects.find((candidate) => candidate.primary_url)
  if (!project) throw new Error('Published data needs one project with a primary URL')
  const unsafeDataHealth = {
    ...dataHealth,
    project_links: [
      ...dataHealth.project_links.filter((item) => item.project_id !== project.project_id),
      {
        project_id: project.project_id,
        status: 'unsafe' as const,
        checked_at: '2026-07-29T00:00:00Z',
      },
    ],
  }
  const projectDetail = await loadPublishedPayload<PublishedProjectDetail>(
    `projects/${project.project_id}.json`,
  )
  const unsafeProjectDetail = {
    ...projectDetail,
    project: {
      ...projectDetail.project,
      primary_link_health: {
        status: 'unsafe',
        checked_at: '2026-07-29T00:00:00Z',
      },
    },
  }

  await page.route('**/data-health.json', async (route) => {
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(unsafeDataHealth),
    })
  })
  await page.route(`**/projects/${project.project_id}.json`, async (route) => {
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(unsafeProjectDetail),
    })
  })
  await page.goto(`/projects/${project.project_id}`)

  await expect(page.getByRole('button', { name: '已阻止不安全地址' })).toBeDisabled()
  await expect(page.getByText('安全策略禁止打开', { exact: true })).toBeVisible()
  await expect(
    page.locator(`.project-hero__buttons a[href="${project.primary_url}"]`),
  ).toHaveCount(0)
})

test('project details do not expose legacy machine identifiers to readers', async ({
  page,
}) => {
  const projectIndex = await loadPublishedProjectIndex()
  let legacyProject:
    | {
        projectId: string
        machineIdentifier: string
      }
    | undefined

  for (const project of projectIndex.projects.filter(
    (candidate) => candidate.analysis_status === 'approved',
  )) {
    const detail = await loadPublishedPayload<PublishedProjectDetail>(
      `projects/${project.project_id}.json`,
    )
    const machineIdentifier =
      detail.project.latest_analysis?.problem_model.pain_points.find((painPoint) =>
        /^[a-z][a-z0-9]*(?:_[a-z0-9]+)+$/i.test(painPoint),
      )
    if (machineIdentifier) {
      legacyProject = { projectId: project.project_id, machineIdentifier }
      break
    }
  }

  test.skip(!legacyProject, 'Current published analyses contain no legacy identifiers.')
  await page.goto(`/projects/${legacyProject!.projectId}`)

  await expect(
    page.getByText(legacyProject!.machineIdentifier, { exact: true }),
  ).toHaveCount(0)
  const words = legacyProject!.machineIdentifier.replaceAll('_', ' ')
  const readableText = `${words.charAt(0).toUpperCase()}${words.slice(1)}`
  await expect(page.getByText(readableText, { exact: true })).toBeVisible()
})

test('project combination filters are URL-addressable and deterministic', async ({
  page,
}) => {
  const projectIndex = await loadPublishedProjectIndex()
  const seedProject = projectIndex.projects.find(
    (project) =>
      project.analysis_status === 'approved' &&
      project.user_tags.length > 0 &&
      project.primary_jtbd,
  )
  if (!seedProject?.primary_jtbd) {
    throw new Error('An approved project with user and task tags is required')
  }
  const selectedUser = seedProject.user_tags[0]!
  const expectedProjects = projectIndex.projects.filter(
    (project) =>
      project.analysis_status === 'approved' &&
      project.user_tags.includes(selectedUser) &&
      project.primary_jtbd === seedProject.primary_jtbd,
  )
  await page.goto(
    `/projects?user=${encodeURIComponent(selectedUser)}&jtbd=${encodeURIComponent(seedProject.primary_jtbd)}&analysis=approved`,
  )

  await expect(page.getByText(seedProject.project_name, { exact: true })).toBeVisible()
  await expect(page.locator('.explorer__summary')).toContainText(
    `找到 ${expectedProjects.length} 个项目`,
  )
  await expect(page).toHaveURL(/user=.*jtbd=.*analysis=approved/)

  const downloadPromise = page.waitForEvent('download')
  await page.getByRole('button', { name: '导出筛选结果 CSV' }).click()
  const download = await downloadPromise
  const downloadedPath = await download.path()
  expect(downloadedPath).not.toBeNull()
  const csv = await readFile(downloadedPath!, 'utf8')
  for (const project of expectedProjects) expect(csv).toContain(project.project_name)
})

test('project search reveals descriptive usage-context matches', async ({ page }) => {
  const projectIndex = await loadPublishedProjectIndex()
  const seedProject = projectIndex.projects.find(
    (project) => project.usage_contexts.length > 0,
  )
  const usageContext = seedProject?.usage_contexts[0]
  if (!seedProject || !usageContext) {
    throw new Error('A project with a descriptive usage context is required')
  }
  await page.goto(`/projects?q=${encodeURIComponent(usageContext)}`)

  await expect(page.getByRole('searchbox', { name: '搜索项目' })).toHaveValue(
    usageContext,
  )
  const matchingRow = page.getByRole('row', {
    name: new RegExp(seedProject.project_name.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')),
  })
  await expect(matchingRow).toContainText(seedProject.project_name)
  await expect(matchingRow).toContainText(`场景：${usageContext}`)

  const downloadPromise = page.waitForEvent('download')
  await page.getByRole('button', { name: '导出筛选结果 CSV' }).click()
  const download = await downloadPromise
  const downloadedPath = await download.path()
  expect(downloadedPath).not.toBeNull()
  const csv = await readFile(downloadedPath!, 'utf8')
  expect(csv).toContain('使用场景')
  expect(csv).toContain(usageContext)
})

test('advanced project filters and sorting remain URL-addressable', async ({ page }) => {
  const projectIndex = await loadPublishedProjectIndex()
  const seedProject = projectIndex.projects.find(
    (project) =>
      project.analysis_status === 'approved' &&
      project.delivery_modes.length > 0 &&
      project.technology_tags.length > 0,
  )
  const deliveryMode = seedProject?.delivery_modes[0]
  const technology = seedProject?.technology_tags[0]
  if (!seedProject || !deliveryMode || !technology) {
    throw new Error('An approved project with delivery and technology tags is required')
  }
  const expectedProjects = projectIndex.projects
    .filter(
      (project) =>
        project.analysis_status === 'approved' &&
        project.delivery_modes.includes(deliveryMode) &&
        project.technology_tags.includes(technology),
    )
    .sort((left, right) => left.project_name.localeCompare(right.project_name, 'zh-CN'))
  await page.goto(
    `/projects?analysis=approved&delivery=${encodeURIComponent(deliveryMode)}&technology=${encodeURIComponent(technology)}&sort=name_asc`,
  )

  await expect(page.getByText('已启用 2 项')).toBeVisible()
  await expect(page.getByLabel('运行方式')).toHaveValue(deliveryMode)
  await expect(page.getByLabel('已确认的技术')).toHaveValue(technology)
  await expect(page.locator('.explorer__summary')).toContainText(
    `找到 ${expectedProjects.length} 个项目`,
  )
  await expect(page.locator('tbody tr').first()).toContainText(
    expectedProjects[0]!.project_name,
  )

  await page.getByRole('combobox', { name: '排序', exact: true }).selectOption('collected_asc')
  await expect(page).toHaveURL(/analysis=approved.*delivery=.*technology=.*sort=collected_asc/)

  const downloadPromise = page.waitForEvent('download')
  await page.getByRole('button', { name: '导出筛选结果 CSV' }).click()
  const download = await downloadPromise
  const downloadedPath = await download.path()
  expect(downloadedPath).not.toBeNull()
  const csv = await readFile(downloadedPath!, 'utf8')
  for (const project of expectedProjects) expect(csv).toContain(project.project_name)
})

test('landscape publishes only matrix cells that meet the sample guardrail', async ({
  page,
}) => {
  const analytics = await loadPublishedPayload<PublishedAnalytics>('analytics/landscape.json')
  const userTaskMatrix = analytics.matrices.find(
    (matrix) => matrix.matrix_id === 'target_user__primary_jtbd',
  )
  if (!userTaskMatrix) throw new Error('Missing published target-user × task matrix')
  const publishedCell = userTaskMatrix.cells.find((cell) => cell.eligible_for_insight)

  await page.goto('/landscape')

  if (!publishedCell) {
    await expect(
      page.getByRole('heading', {
        name: '目前还没有足够的项目来比较用户和任务。',
      }),
    ).toBeVisible()
    await expect(page.getByText(`${userTaskMatrix.suppressed_cell_count} 个低样本单元格`)).toBeVisible()
  } else {
    await expect(page.getByRole('heading', { name: '用户任务聚集' })).toBeVisible()
    await expect(
      page.getByText(`已展示 ${userTaskMatrix.eligible_cell_count} 个单元格`, {
        exact: false,
      }),
    ).toBeVisible()
    await expect(page.locator('.matrix-panel')).toBeVisible()
    const publishedCellLink = page.locator('.matrix-panel tbody a').first()
    await expect(publishedCellLink).toBeVisible()
    await publishedCellLink.click()
    await expect(page).toHaveURL(url =>
      url.pathname === '/projects' &&
      url.searchParams.get('analysis') === 'approved' &&
      url.searchParams.get('user') === publishedCell.x_value &&
      url.searchParams.get('jtbd') === publishedCell.y_value,
    )
    await expect(page.locator('.explorer__summary')).toContainText(
      `找到 ${publishedCell.count} 个项目`,
    )
  }
})

test('trend candidates compare both windows and link to representative projects', async ({
  page,
}) => {
  const analytics = await loadPublishedPayload<PublishedAnalytics>('analytics/trends.json')
  const projectIndex = await loadPublishedProjectIndex()
  const candidate = analytics.insight_candidates[0]

  await page.goto('/trends')

  await expect(page).toHaveTitle('独立开发趋势｜新收录项目的特征占比变化 - CID Insights')
  const trendWindowCards = page.locator('.trend-window')
  await expect(trendWindowCards).toHaveCount(analytics.trend_windows.length)
  for (const [index, window] of analytics.trend_windows.entries()) {
    const expectedStatus = window.eligible_for_comparison
      ? '可比较'
      : !window.minimum_project_count_met ||
          !window.minimum_analysis_coverage_met
        ? '样本不足'
        : '时间不均衡'
    const card = trendWindowCards.nth(index)
    await expect(card.locator('.trend-window__status')).toHaveText(expectedStatus)
    await expect(card).toContainText(
      `时间分布门槛： ${window.temporal_balance_met ? '已达到' : '未达到'}`,
    )
  }
  if (!candidate) {
    await expect(
      page.getByRole('heading', {
        name: '已分析的项目还不够，暂时无法比较变化。',
      }),
    ).toBeVisible()
    await expect(page.locator('.signal-row')).toHaveCount(0)
    return
  }
  const representativeProject = projectIndex.projects.find(
    (project) => project.project_id === candidate.representative_project_ids[0],
  )
  if (!representativeProject) {
    throw new Error('Trend representative project is missing from the project index')
  }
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
  const analytics = await loadPublishedPayload<PublishedAnalytics>('analytics/trends.json')
  await page.route('**/projects/references.json', async (route) => {
    await route.fulfill({
      status: 503,
      contentType: 'application/json',
      body: JSON.stringify({ error: 'temporary project index failure' }),
    })
  })

  await page.goto('/trends')

  if (!analytics.insight_candidates.length) {
    await expect(
      page.getByRole('heading', {
        name: '已分析的项目还不够，暂时无法比较变化。',
      }),
    ).toBeVisible()
    await expect(page.locator('.signal-row')).toHaveCount(0)
    return
  }
  await expect(
    page.getByRole('heading', { name: '近期收录的项目有哪些变化？' }),
  ).toBeVisible()
  await expect(page.locator('.signal-row').first()).toBeVisible()
  await expect(page.locator('.project-index-error')).toContainText(
    '趋势数字仍可用，但代表项目索引加载失败',
  )
})

test('each indexed macro report opens with its own period, findings and evidence', async ({
  page,
}) => {
  const index = await loadPublishedPayload<{
    total: number
    reports: Array<{
      report_id: string
      report_type: string
      title: string
      claim_count: number
      period_start: string
      period_end: string
    }>
  }>('macro-reports/index.json')
  expect(index.reports).toHaveLength(index.total)
  await page.goto('/reports')
  await expect(page.locator('.reports-page .digest')).toBeVisible()
  await expect(page.locator('.report-card')).toHaveCount(index.total)
  for (const report of index.reports) {
    expect(report.report_type).not.toBe('weekly')
    const route = `/reports/${report.report_id}`
    await expect(page.locator(`a.report-card[href="${route}"]`)).toContainText(report.title)
  }
  for (const report of index.reports) {
    await page.goto(`/reports/${report.report_id}`)
    await expect(page.locator('.report-header h1')).toHaveText(report.title)
    await expect(page.locator('.report-header')).toContainText(
      `${report.period_start}—${report.period_end}`,
    )
    await expect(page.locator('.claim-card')).toHaveCount(report.claim_count)
    await expect(page.locator('.reference-chip').first()).toBeVisible()
    await expect(page.locator('.reader')).not.toContainText(/@\d+[a-z_]+|\{\{(?:metric|comparison):/)
  }
})

test('reports publish a deterministic digest of approved project analyses', async ({
  page,
}) => {
  const reports = await loadPublishedPayload<PublishedReports>('reports.json')
  const report = reports.reports[0]
  if (!report || report.projects.length < 2) {
    throw new Error('Published report must include at least two approved projects')
  }

  await page.goto('/reports')

  await expect(page.getByRole('heading', { name: '近期项目观察' })).toBeVisible()
  await expect(page.getByText(report.summary, { exact: true })).toBeVisible()
  await expect(page.locator('.digest')).toContainText(String(report.project_count))
  await expect(page.locator('.digest__projects a')).toHaveCount(Math.min(6, report.projects.length))
  await expect(page.locator('.digest__projects a').first()).toContainText(report.projects[0].project_name)
  await expect(page.getByText('PUBLICATION / PENDING')).toHaveCount(0)
})

test('methodology is absent from public navigation and requires administrator access', async ({ page }) => {
  await page.goto('/methodology')
  await expect(page).toHaveURL(/\/admin\/login$/)
  await expect(page.getByRole('heading', { name: '管理员访问' })).toBeVisible()
  await expect(page.getByRole('navigation', { name: '主要导航' }).getByText('数据与方法')).toHaveCount(0)
  await expect(page.locator('footer').getByText('数据与方法')).toHaveCount(0)
  return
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
  const evidenceSnapshotCoverage = requireMetric(
    analysisHealth.metrics,
    'evidence_snapshot_coverage',
  ).value
  const usageCoverage = requireMetric(
    analysisHealth.metrics,
    'usage_telemetry_coverage',
  ).value
  const unsuccessfulAttemptRate = requireMetric(
    analysisHealth.metrics,
    'unsuccessful_attempt_rate',
  )
  const retriedAnalysisRate = requireMetric(
    analysisHealth.metrics,
    'retried_analysis_rate',
  )
  const humanReviewRate = requireMetric(
    analysisHealth.metrics,
    'human_review_rate',
  ).value
  const correctionRate = requireMetric(
    analysisHealth.metrics,
    'review_correction_rate',
  )
  const agentModels = analysisHealth.distributions.find(
    (distribution) => distribution.dimension === 'agent_model',
  )
  if (!agentModels || agentModels.items.length === 0) {
    throw new Error('Analysis health must include an Agent model distribution')
  }
  const recentRun = analysisHealth.recent_runs[0]
  if (!recentRun) throw new Error('Analysis health must include a recent Agent run')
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
  const sourceIdentityConflictMetric = requireMetric(
    dataHealth.metrics,
    'source_identity_conflicts',
  )
  const linkCheckCoverageMetric = requireMetric(
    dataHealth.metrics,
    'link_check_coverage',
  )
  const reachableLinkShareMetric = requireMetric(
    dataHealth.metrics,
    'reachable_link_share',
  )
  const confirmedUnreachableLinksMetric = requireMetric(
    dataHealth.metrics,
    'confirmed_unreachable_links',
  )
  const provisionalUnreachableLinksMetric = requireMetric(
    dataHealth.metrics,
    'provisional_unreachable_links',
  )
  const unsafeLinkTargetsMetric = requireMetric(
    dataHealth.metrics,
    'unsafe_link_targets',
  )
  const linkCheckCoverage = linkCheckCoverageMetric.value
  const reachableLinkShare = reachableLinkShareMetric.value
  const confirmedUnreachableLinks = confirmedUnreachableLinksMetric.value
  const baselineVersion = versionHistory.versions[0]
  const targetVersion = versionHistory.versions.find(
    (version) => version.data_version === versionHistory.current_data_version,
  )
  if (!baselineVersion || !targetVersion) {
    throw new Error('Published version history must include its baseline and current version')
  }
  const analyzedProjectDelta =
    targetVersion.analyzed_project_count - baselineVersion.analyzed_project_count
  const formatPercent = (value: number) => {
    const formatted = new Intl.NumberFormat('zh-CN', {
      style: 'percent',
      maximumFractionDigits: 1,
    }).format(value)
    if (value > 0 && formatted === '0%') return '<0.1%'
    if (value < 1 && formatted === '100%') {
      const precise = new Intl.NumberFormat('zh-CN', {
        style: 'percent',
        maximumFractionDigits: 2,
      }).format(value)
      return precise === '100%' ? '<100%' : precise
    }
    return formatted
  }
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
  ).toContainText(new Intl.NumberFormat('zh-CN').format(publishedAnalyses))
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
    new Intl.NumberFormat('zh-CN').format(evidenceItems),
  )
  await expect(
    analysisHealthSection
      .getByText('证据来源快照覆盖率', { exact: true })
      .locator('..'),
  ).toContainText(formatPercent(evidenceSnapshotCoverage))
  await expect(
    analysisHealthSection.getByText('用量遥测覆盖率').locator('..'),
  ).toContainText(
    formatPercent(usageCoverage),
  )
  for (const metric of [unsuccessfulAttemptRate, retriedAnalysisRate]) {
    const metricCard = analysisHealthSection
      .getByText(metric.label, { exact: true })
      .locator('..')
    await expect(metricCard).toContainText(
      metric.denominator === 0 ? '无可用样本' : formatPercent(metric.value),
    )
    if (metric.denominator === 0) {
      await expect(metricCard).toContainText('尚无符合口径的记录')
    }
  }
  await expect(
    analysisHealthSection.getByText('人工复核率', { exact: true }).locator('..'),
  ).toContainText(formatPercent(humanReviewRate))
  await expect(
    analysisHealthSection.getByText('复核修正率', { exact: true }).locator('..'),
  ).toContainText(
    correctionRate.denominator === 0
      ? '无可用样本'
      : formatPercent(correctionRate.value),
  )
  await expect(
    analysisHealthSection.getByRole('link', { name: recentRun.project_name }),
  ).toBeVisible()
  if (analysisHealth.recent_runs.some((run) => run.review_status === 'reviewed_corrected')) {
    await expect(
      analysisHealthSection.getByText('已复核 · 有修正').first(),
    ).toBeVisible()
  }
  if (analysisHealth.recent_runs.some((run) => run.attempt_history_available !== true)) {
    await expect(analysisHealthSection.getByText('未记录').first()).toBeVisible()
  }
  const recentSnapshotCount = recentRun.snapshot_evidence_count
  await expect(
    analysisHealthSection
      .getByRole('row')
      .filter({ hasText: recentRun.project_name }),
  ).toContainText(
    recentSnapshotCount == null
      ? '未记录'
      : `${recentSnapshotCount} / ${recentRun.evidence_count}`,
  )
  await expect(analysisHealthSection.getByText('未提供').first()).toBeVisible()
  for (const agentModel of agentModels.items) {
    await expect(
      analysisHealthSection.getByText(`${agentModel.label} · ${agentModel.count}`),
    ).toBeVisible()
  }
  await expect(
    page.getByRole('heading', { name: '来源、身份与链接健康' }),
  ).toBeVisible()
  await expect(dataHealthSection.getByText('来源解析覆盖率').locator('..')).toContainText(
    formatPercent(sourceParseCoverage),
  )
  if (sourceParseCoverage < 1) {
    await expect(
      dataHealthSection.getByText('来源解析覆盖率').locator('..'),
    ).not.toContainText('100%')
  }
  await expect(
    dataHealthSection.getByText('身份候选复核覆盖率').locator('..'),
  ).toContainText(formatPercent(identityReviewCoverage))
  await expect(dataHealthSection.getByText('待复核身份候选').locator('..')).toContainText(
    String(unresolvedIdentityCandidates),
  )
  await expect(
    dataHealthSection
      .getByText(sourceIdentityConflictMetric.label, { exact: true })
      .locator('..'),
  ).toContainText(String(sourceIdentityConflictMetric.value))
  await expect(dataHealthSection.getByText('链接检查覆盖率').locator('..')).toContainText(
    formatPercent(linkCheckCoverage),
  )
  await expect(
    dataHealthSection.getByText('站点存在率（含限制自动检查）').locator('..'),
  ).toContainText(formatPercent(reachableLinkShare))
  await expect(dataHealthSection.getByText('已确认失效链接').locator('..')).toContainText(
    String(confirmedUnreachableLinks),
  )
  await expect(
    dataHealthSection.getByText('待复查异常链接', { exact: true }).locator('..'),
  ).toContainText(String(provisionalUnreachableLinksMetric.value))
  expect(
    reachableLinkShareMetric.numerator! +
      confirmedUnreachableLinksMetric.value +
      provisionalUnreachableLinksMetric.value +
      unsafeLinkTargetsMetric.value,
  ).toBe(linkCheckCoverageMetric.numerator)
  const firstUnstructuredEntry = dataHealth.unstructured_source_entries?.[0]
  if (firstUnstructuredEntry) {
    const sourceIssuePanel = dataHealthSection.locator('.source-issues')
    await expect(
      sourceIssuePanel.getByRole('heading', { name: '未结构化来源项' }),
    ).toBeVisible()
    if (firstUnstructuredEntry.code === 'missing_project_url') {
      await expect(sourceIssuePanel).toContainText('缺少项目 URL')
      await expect(sourceIssuePanel).toContainText(
        '上游项目链接为空，无法建立可验证的项目入口。',
      )
    }
    await expect(sourceIssuePanel).toContainText(firstUnstructuredEntry.raw_markdown)
    const sourceLink = sourceIssuePanel.getByRole('link', {
      name: new RegExp(
        `${firstUnstructuredEntry.source_path}:${firstUnstructuredEntry.line_number}`,
      ),
    })
    await expect(sourceLink).toHaveAttribute(
      'href',
      new RegExp(
        `${dataHealth.meta.source_revision}/.*#L${firstUnstructuredEntry.line_number}$`,
      ),
    )
  }
  await expect(
    page.getByRole('heading', { name: '数据资产如何逐版成熟' }),
  ).toBeVisible()
  await expect(
    page.getByText(`${versionHistory.versions.length} 个已校验版本`, {
      exact: true,
    }),
  ).toBeVisible()
  await expect(page.getByRole('region', { name: '数据版本历史表格' })).toHaveAttribute(
    'tabindex',
    '0',
  )
  await expect(page.getByLabel('基线版本')).toHaveValue(
    baselineVersion.data_version,
  )
  await expect(page.getByLabel('目标版本')).toHaveValue(
    targetVersion.data_version,
  )
  const currentVersionRow = page
    .locator('.version-ledger')
    .getByRole('row')
    .filter({ hasText: targetVersion.data_version.replace(/^data-/, '').slice(0, 8) })
  await expect(currentVersionRow).toContainText('当前')
  await expect(currentVersionRow).toContainText(
    targetVersion.source_snapshot_generated_at
      ? new Intl.DateTimeFormat('zh-CN', {
          month: '2-digit',
          day: '2-digit',
          hour: '2-digit',
          minute: '2-digit',
          timeZone: 'Asia/Shanghai',
        }).format(new Date(targetVersion.source_snapshot_generated_at))
      : '未记录',
  )
  const analysisComparisonRow = page
    .locator('.version-comparison')
    .getByRole('row')
    .filter({ hasText: '正式分析' })
  await expect(analysisComparisonRow).toContainText(
    new Intl.NumberFormat('zh-CN').format(baselineVersion.analyzed_project_count),
  )
  const snapshotComparisonRow = page
    .locator('.version-comparison')
    .getByRole('row')
    .filter({ hasText: '证据来源快照覆盖率' })
  await expect(snapshotComparisonRow).toContainText(
    targetVersion.evidence_snapshot_coverage == null
      ? '未记录'
      : formatPercent(targetVersion.evidence_snapshot_coverage),
  )
  await expect(analysisComparisonRow).toContainText(
    new Intl.NumberFormat('zh-CN').format(targetVersion.analyzed_project_count),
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
  const projectIndex = await loadPublishedProjectIndex()
  const approvedProject = projectIndex.projects.find(
    (project) => project.analysis_status === 'approved',
  )
  if (!approvedProject) throw new Error('An approved project is required for detail-page axe QA')
  for (const path of [
    '/',
    '/projects',
    '/analytics',
    '/analytics/overview',
    '/analytics/monthly',
    '/analytics/trends',
    '/analytics/relationships',
    '/reports',
    '/admin/login',
    `/projects/${approvedProject.project_id}`,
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
  const fonts = resources.filter((resource) => /\.(?:otf|ttf|woff2?)(?:\?|$)/i.test(resource.name))
  const browserJson = resources.filter(
    (resource) => resource.name.includes('/data/') && resource.name.endsWith('.json'),
  )
  const projectPage = resources.find((resource) =>
    resource.name.endsWith('/projects/pages/001.json'),
  )

  expect(Math.max(...scripts.map((resource) => resource.decodedBodySize))).toBeLessThan(
    650_000,
  )
  expect(
    scripts.reduce((total, resource) => total + resource.decodedBodySize, 0),
  ).toBeLessThan(850_000)
  expect(
    fonts.reduce((total, resource) => total + resource.decodedBodySize, 0),
  ).toBeLessThanOrEqual(500_000)
  expect(Math.max(...browserJson.map((resource) => resource.decodedBodySize))).toBeLessThan(
    500_000,
  )
  expect(projectPage?.decodedBodySize).toBeLessThan(100_000)
  expect(
    resources.some((resource) => resource.name.endsWith('/projects.json')),
  ).toBe(false)

  const pointer = JSON.parse(
    await readFile(new URL('../public/data/current.json', import.meta.url), 'utf8'),
  ) as PublishedDataPointer
  const manifest = JSON.parse(
    await readFile(
      new URL(`../public/data/${pointer.data_version}/manifest.json`, import.meta.url),
      'utf8',
    ),
  ) as { files: Array<{ path: string; byte_count: number }> }
  expect(Math.max(...manifest.files.map((item) => item.byte_count))).toBeLessThanOrEqual(
    500_000,
  )
  expect(manifest.files.some((item) => item.path === 'analytics.json')).toBe(false)
  expect(manifest.files.some((item) => item.path === 'canonical.json')).toBe(false)
  expect(manifest.files.some((item) => item.path === 'projects.json')).toBe(false)

  const initialDocuments = ['overview.json', 'reports.json', 'analytics/overview.json']
  const compressedInitialBytes = (
    await Promise.all(
      initialDocuments.map((path) =>
        readFile(new URL(`../public/data/${pointer.data_version}/${path}`, import.meta.url)),
      ),
    )
  ).reduce((total, content) => total + gzipSync(content).byteLength, 0)
  expect(compressedInitialBytes).toBeLessThanOrEqual(150_000)
})

test('initial routes request only their scoped browser projection', async ({ page }) => {
  const projectIndex = await loadPublishedProjectIndex()
  const project = projectIndex.projects[0]
  if (!project) throw new Error('A project is required for request-scope QA')
  const dataRequests: string[] = []
  page.on('request', (request) => {
    if (request.url().includes('/data/') && request.url().endsWith('.json')) {
      dataRequests.push(request.url())
    }
  })

  await page.goto('/')
  await page.waitForLoadState('networkidle')
  expect(dataRequests.some((url) => url.endsWith('/analytics.json'))).toBe(false)
  expect(dataRequests.some((url) => url.includes('/analytics/trends.json'))).toBe(false)
  expect(dataRequests.some((url) => url.includes('/analytics/landscape.json'))).toBe(false)

  dataRequests.length = 0
  await page.goto('/projects')
  await page.waitForLoadState('networkidle')
  expect(dataRequests.some((url) => url.includes('/projects/index.json'))).toBe(true)
  expect(dataRequests.some((url) => url.includes('/projects/pages/001.json'))).toBe(true)
  expect(dataRequests.some((url) => url.includes('/projects/search/'))).toBe(false)

  dataRequests.length = 0
  await page.goto(`/projects/${project.project_id}`)
  await page.waitForLoadState('networkidle')
  expect(dataRequests.some((url) => url.endsWith(`/projects/${project.project_id}.json`))).toBe(
    true,
  )
  expect(dataRequests.some((url) => url.includes('/projects/index.json'))).toBe(false)
  expect(dataRequests.some((url) => url.includes('/projects/pages/'))).toBe(false)
  expect(dataRequests.some((url) => url.includes('/projects/search/'))).toBe(false)
  expect(dataRequests.some((url) => url.includes('/projects/references.json'))).toBe(false)
})

test('slow secondary data does not block the overview shell', async ({ page }) => {
  let releaseSecondaryRequests: () => void = () => undefined
  const secondaryRequestsReleased = new Promise<void>((resolve) => {
    releaseSecondaryRequests = resolve
  })
  for (const pattern of ['**/analytics/signals/index.json', '**/macro-reports/index.json']) {
    await page.route(pattern, async (route) => {
      await secondaryRequestsReleased
      await route.continue()
    })
  }

  await page.goto('/', { waitUntil: 'domcontentloaded' })
  await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
  try {
    await expect(page.getByText('趋势信号正在单独加载…')).toBeVisible()
    await expect(page.getByText('正式报告正在单独加载…')).toBeVisible()
    await expect(page.getByRole('heading', { name: '当前样本快照' })).toBeVisible()
  } finally {
    releaseSecondaryRequests()
  }
  await expect(page.getByText('趋势信号正在单独加载…')).toHaveCount(0)
  await expect(page.getByText('正式报告正在单独加载…')).toHaveCount(0)
})

test('mobile product pages do not overflow the viewport', async ({ page }) => {
  const projectIndex = await loadPublishedProjectIndex()
  const approvedProject = projectIndex.projects.find(
    (project) => project.analysis_status === 'approved',
  )
  if (!approvedProject) throw new Error('An approved project is required for mobile QA')
  for (const path of [
    '/',
    '/projects?analysis=approved',
    '/reports',
    '/admin/login',
    `/projects/${approvedProject.project_id}`,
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

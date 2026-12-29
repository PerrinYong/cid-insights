import type { ProjectFilters, ProjectSort } from '@/projects/project-explorer'
import { grouped } from '@/projects/groups'
import { getAdminToken } from '@/data/admin-auth'
import type {
  AnalysisHealthPayload,
  AnalyticsChartModule,
  AnalyticsDrilldownPayload,
  AnalyticsPayload,
  AssociationIndexPayload,
  ChartIndexPayload,
  DataHealthPayload,
  MacroReportDetailPayload,
  MacroReportIndexPayload,
  MatrixIndexPayload,
  OverviewPayload,
  PresentationCoveragePayload,
  PresentationCoverageSummaryPayload,
  PresentationPayload,
  ProjectCatalogPayload,
  ProjectDetailPayload,
  ProjectIndexPayload,
  ProjectPagePayload,
  ProjectReferencePayload,
  ReportsPayload,
  ResearchCatalogPayload,
  ResearchResultPage,
  ServingProject,
  SignalDetailPayload,
  SignalIndexPayload,
  VersionHistoryPayload,
} from '@/types/serving'

interface CurrentServingVersion {
  release_id?: string
  data_version: string
  manifest_path?: string
}

const dataRoot = `${import.meta.env.BASE_URL}data`
const apiBaseUrl = import.meta.env.VITE_CID_API_BASE_URL?.trim().replace(/\/+$/, '')
let currentVersionPromise: Promise<CurrentServingVersion> | undefined
let currentVersionRefreshPromise: Promise<CurrentServingVersion> | undefined
let overviewPromise: Promise<OverviewPayload> | undefined
let compactCatalog: Promise<ProjectCatalogPayload> | undefined
let projectCatalogPromise: Promise<ProjectCatalogPayload> | undefined
let projectSearchPromise: Promise<ProjectIndexPayload> | undefined
let projectReferencesPromise: Promise<ProjectReferencePayload> | undefined
const projectPagePromises = new Map<number, Promise<ProjectPagePayload>>()
const analyticsPromises = new Map<string, Promise<AnalyticsPayload>>()
const chartPromises = new Map<string, Promise<AnalyticsChartModule>>()
const drilldownPromises = new Map<string, Promise<AnalyticsDrilldownPayload>>()
let presentationPromise: Promise<PresentationPayload> | undefined
let presentationCoveragePromise: Promise<PresentationCoveragePayload> | undefined
let presentationCoverageSummaryPromise: Promise<PresentationCoverageSummaryPayload> | undefined
let signalIndexPromise: Promise<SignalIndexPayload> | undefined
let matrixIndexPromise: Promise<MatrixIndexPayload> | undefined
let associationIndexPromise: Promise<AssociationIndexPayload> | undefined
let researchCatalogPromise: Promise<ResearchCatalogPayload> | undefined
let chartIndexPromise: Promise<ChartIndexPayload> | undefined
let macroReportIndexPromise: Promise<MacroReportIndexPayload> | undefined
let reportsPromise: Promise<ReportsPayload> | undefined
let analysisHealthPromise: Promise<AnalysisHealthPayload> | undefined
let dataHealthPromise: Promise<DataHealthPayload> | undefined
let versionHistoryPromise: Promise<VersionHistoryPayload> | undefined

function cacheUntilRejected<T>(
  cachedRequest: Promise<T> | undefined,
  createRequest: () => Promise<T>,
  clearRequest: () => void,
): Promise<T> {
  if (cachedRequest) return cachedRequest
  const request = createRequest()
  void request.catch(clearRequest)
  return request
}

async function fetchJson<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await fetch(url, init)
  if (!response.ok) {
    throw new Error(`数据请求失败（${response.status}），请稍后重试。`)
  }
  return (await response.json()) as T
}

async function fetchAdminJson<T>(relativePath: string, token = getAdminToken()): Promise<T> {
  if (!apiBaseUrl) {
    throw new Error('管理员页面只在连接受认证 API 时可用。')
  }
  if (token.length < 32) throw new Error('需要管理员令牌。')
  return fetchJson<T>(
    `${apiBaseUrl}/api/v1/admin/web-releases/current/documents/${relativePath}`,
    { headers: { Authorization: `Bearer ${token}` }, cache: 'no-store' },
  )
}

export async function verifyAdminToken(token: string): Promise<void> {
  await fetchAdminJson<AnalysisHealthPayload>('analysis-health.json', token)
}

export async function loadCurrentVersion(): Promise<CurrentServingVersion> {
  currentVersionPromise = cacheUntilRejected(
    currentVersionPromise,
    async () => {
      if (!apiBaseUrl) return fetchJson<CurrentServingVersion>(`${dataRoot}/current.json`)
      // A cold HTML request has already resolved current. Pin Vue to that same snapshot.
      const release = document.documentElement.dataset.cidRelease
      const version = document.documentElement.dataset.cidVersion
      if (release && version) return { release_id: release, data_version: version }
      const storageKey = 'cid-insights-current-release'
      const cachedText = localStorage.getItem(storageKey)
      let cached: CurrentServingVersion | undefined
      if (cachedText) {
        try {
          cached = JSON.parse(cachedText) as CurrentServingVersion
        } catch {
          localStorage.removeItem(storageKey)
        }
      }
      const refresh = async (): Promise<CurrentServingVersion> => {
        const current = await fetchJson<CurrentServingVersion>(
          `${apiBaseUrl}/api/v1/web-releases/current`,
        )
        localStorage.setItem(storageKey, JSON.stringify(current))
        if (
          cached?.release_id &&
          current.release_id &&
          cached.release_id !== current.release_id
        ) {
          window.location.reload()
        }
        return current
      }
      if (!cached?.release_id) return refresh()
      currentVersionRefreshPromise ??= refresh().finally(() => {
        currentVersionRefreshPromise = undefined
      })
      void currentVersionRefreshPromise.catch(() => undefined)
      return cached
    },
    () => {
      currentVersionPromise = undefined
    },
  )
  return currentVersionPromise
}

async function versionedDataUrl(relativePath: string): Promise<string> {
  if (apiBaseUrl) {
    const currentVersion = await loadCurrentVersion()
    const releaseId = currentVersion.release_id
    if (!releaseId) throw new Error('当前 Web Release 缺少版本标识。')
    return `${apiBaseUrl}/api/v1/web-releases/${encodeURIComponent(releaseId)}/documents/${relativePath}`
  }
  const currentVersion = await loadCurrentVersion()
  return `${dataRoot}/${currentVersion.data_version}/${relativePath}`
}

// English tables revisit the same index and page via links and history. Share parsed
// responses within this document only, keyed by the exact release URL used for preload.
const tableIndexes = new Map([
  ['analytics/matrices/index', 'matrices'],
  ['analytics/charts/index', 'charts'],
  ['research/index', 'collections'],
])
const tableIndex = recentDetails<Record<string, unknown>>(tableIndexes.size)
type ExamplePage = ResearchResultPage & { release_id: string; example_names: Record<string, string> }
const tablePage = recentDetails<ExamplePage>(4)

// Same release pin as the Chinese views. Only the page resolver constructs document paths.
export async function readPublicDocument<T>(path: string): Promise<T | null> {
  if (!/^[a-z0-9_-]+(?:\/[a-z0-9_-]+)*$/i.test(path)) throw new Error('Invalid document path')
  if (path.startsWith('research-pages/')) {
    if (!apiBaseUrl) return staticResearchPage(path) as Promise<T>
    const { release_id, data_version } = await loadCurrentVersion()
    if (!release_id) throw new Error('Missing release')
    const url = `${apiBaseUrl}/api/v1/web-releases/${encodeURIComponent(release_id)}/${path}`
    return tablePage(url, async () => {
      const data = await fetchJson<ExamplePage>(url)
      if (data.release_id !== release_id || data.data_version !== data_version) throw new Error('Mixed releases')
      const [, , collection, number] = path.split('/')
      if (data.collection !== collection || data.page !== Number(number) || !Number.isSafeInteger(data.page_count) ||
          data.page_count < data.page || !Array.isArray(data.items) || !data.example_names)
        throw new Error('Incomplete research page')
      return data
    }) as Promise<T>
  }
  if (apiBaseUrl && path === 'projects/references') throw new Error('Use scoped project names')
  const url = await versionedDataUrl(path + '.json')
  const list = tableIndexes.get(path)
  if (apiBaseUrl && list) {
    return tableIndex(url, async () => {
      const data = await fetchJson<Record<string, unknown>>(url)
      if (data.data_version !== (await loadCurrentVersion()).data_version) throw new Error('Mixed releases')
      if (!Array.isArray(data[list])) throw new Error('Incomplete research index')
      return data
    }) as Promise<T>
  }
  const response = await fetch(url)
  if (response.status === 404) return null
  if (!response.ok) throw new Error('Document unavailable')
  const data = await response.json()
  const version = (await loadCurrentVersion()).data_version
  if ([data, data.meta, data.report].some(row => row?.data_version && row.data_version !== version))
    throw new Error('Mixed releases')
  return data
}

export async function loadOverview(): Promise<OverviewPayload> {
  overviewPromise = cacheUntilRejected(
    overviewPromise,
    () => versionedDataUrl('overview.json').then((url) => fetchJson<OverviewPayload>(url)),
    () => {
      overviewPromise = undefined
    },
  )
  return overviewPromise
}

async function directoryUrl(path: string) {
  const { release_id } = await loadCurrentVersion()
  if (!release_id) throw new Error('当前 Web Release 缺少版本标识。')
  return `${apiBaseUrl}/api/v1/web-releases/${encodeURIComponent(release_id)}/projects/${path}`
}

export function loadDirectoryCatalog(): Promise<ProjectCatalogPayload> {
  if (!apiBaseUrl) return loadProjectCatalog()
  compactCatalog = cacheUntilRejected(compactCatalog, async () => {
    const data = await fetchJson<ProjectCatalogPayload>(await directoryUrl('catalog'))
    if (data.meta.data_version !== (await loadCurrentVersion()).data_version) throw new Error('Mixed releases')
    return data
  }, () => { compactCatalog = undefined })
  return compactCatalog
}

// The static preview has no API. Production must never fan out to all search shards on failure.
export async function searchDirectory(
  filters: ProjectFilters, sort: ProjectSort, page: number, language: 'zh' | 'en',
  signal: AbortSignal, localMatches: (rows: ServingProject[]) => ServingProject[],
): Promise<ProjectPagePayload> {
  if (!apiBaseUrl) {
    const [catalog, index] = await Promise.all([loadProjectCatalog(), loadProjects()])
    signal.throwIfAborted()
    const { rows: matches, groups } = await localSelection(filters, index.projects, localMatches)
    const size = catalog.page_size
    return { schema_version: '1.0', meta: catalog.meta, total: matches.length, page, page_size: size, groups,
      projects: matches.slice((page - 1) * size, page * size) }
  }
  const params = new URLSearchParams({ page: String(page), sort, language })
  for (const [key, value] of Object.entries(filters)) if (value) params.set(key, value)
  const response = await fetch(await directoryUrl('search?' + params), { signal })
  if (response.status === 409) throw new Error('项目库已更新，请刷新页面。')
  if (!response.ok) throw new Error(`项目查询失败（${response.status}），请重试。`)
  const data = await response.json() as ProjectPagePayload
  if (data.page !== page || data.meta.data_version !== (await loadCurrentVersion()).data_version ||
      data.projects.length > data.page_size) throw new Error('项目页与当前版本不一致，请刷新页面。')
  return data
}

async function localSelection(filters: ProjectFilters, rows: ServingProject[], match: (rows: ServingProject[]) => ServingProject[]) {
  if (filters.window) {
    const { periodRows } = await import('@/projects/periods')
    rows = await periodRows(filters.window, rows)
  }
  return grouped(match(rows), filters)
}

export async function exportDirectory(
  filters: ProjectFilters, sort: ProjectSort, language: 'zh' | 'en',
  localMatches: (rows: ServingProject[]) => ServingProject[],
): Promise<ServingProject[]> {
  if (!apiBaseUrl) return (await localSelection(filters, (await loadProjects()).projects, localMatches)).rows
  const controller = new AbortController()
  const read = (page: number) => searchDirectory(filters, sort, page, language, controller.signal, localMatches)
  try {
    const first = await read(1)
    const rows = first.projects.slice()
    const last = Math.ceil(first.total / first.page_size)
    for (let page = 2; page <= last; page += 4) {
      const pages = await Promise.all(Array.from({ length: Math.min(4, last - page + 1) },
        (_, offset) => read(page + offset)))
      for (const result of pages) rows.push(...result.projects)
    }
    if (rows.length !== first.total || new Set(rows.map(p => p.project_id)).size !== first.total)
      throw new Error('Incomplete project export')
    return rows
  } finally {
    controller.abort()
  }
}

export async function loadProjectCatalog(): Promise<ProjectCatalogPayload> {
  projectCatalogPromise = cacheUntilRejected(
    projectCatalogPromise,
    () =>
      versionedDataUrl('projects/index.json').then((url) =>
        fetchJson<ProjectCatalogPayload>(url),
      ),
    () => {
      projectCatalogPromise = undefined
    },
  )
  return projectCatalogPromise
}

export async function loadProjectPage(page: number): Promise<ProjectPagePayload> {
  const cached = projectPagePromises.get(page)
  if (cached) return cached
  const request = versionedDataUrl(`projects/pages/${String(page).padStart(3, '0')}.json`)
    .then((url) => fetchJson<ProjectPagePayload>(url))
    .catch((error) => {
      if (projectPagePromises.get(page) === request) projectPagePromises.delete(page)
      throw error
    })
  if (projectPagePromises.size >= 8) projectPagePromises.delete(projectPagePromises.keys().next().value!)
  projectPagePromises.set(page, request)
  return request
}

export async function loadProjects(): Promise<ProjectIndexPayload> {
  projectSearchPromise = cacheUntilRejected(
    projectSearchPromise,
    async () => {
      const catalog = await loadProjectCatalog()
      const projects: ServingProject[] = []
      for (let start = 1; start <= catalog.search_shard_count; start += 4) {
        const count = Math.min(4, catalog.search_shard_count - start + 1)
        const batch = await Promise.all(Array.from({ length: count }, async (_, offset) => {
          const url = await versionedDataUrl(`projects/search/${String(start + offset).padStart(3, '0')}.json`)
          return fetchJson<{ projects: ServingProject[] }>(url)
        }))
        for (const shard of batch) projects.push(...shard.projects)
      }
      if (projects.length !== catalog.total) throw new Error('项目数据不完整，请重试。')
      return { schema_version: '1.0', meta: catalog.meta, projects }
    },
    () => {
      projectSearchPromise = undefined
    },
  )
  return projectSearchPromise
}

// Static Serving has no API. Never use this path as an error fallback in production.
async function loadProjectReferences(): Promise<ProjectReferencePayload> {
  if (apiBaseUrl) throw new Error('Static references unavailable in API mode')
  projectReferencesPromise = cacheUntilRejected(
    projectReferencesPromise,
    () =>
      versionedDataUrl('projects/references.json').then((url) =>
        fetchJson<ProjectReferencePayload>(url),
      ),
    () => {
      projectReferencesPromise = undefined
    },
  )
  return projectReferencesPromise
}

let projectNames: Promise<ReadonlyMap<string, string>> | undefined
async function staticResearchPage(path: string) {
  const [, group, id, page] = path.split('/')
  const folder = group === 'research' ? group : 'analytics/' + group
  const data = await readPublicDocument<ResearchResultPage>(folder + '/' + id + '/pages/' + page.padStart(3, '0'))
  if (!data) return null
  const names: Record<string, string> = {}
  const ids = data.items.flatMap(row => {
    if (!Array.isArray(row.project_ids)) return []
    const examples = row.project_ids.slice(0, 3)
    row.example_project_ids = examples
    delete row.project_ids
    return examples
  })
  if (ids.length) {
    const index = await staticProjectNames()
    for (const id of ids) if (index.has(id)) names[id] = index.get(id)!
  }
  return { ...data, example_names: names }
}

async function staticProjectNames() {
  return projectNames ??= loadProjectReferences()
    .then(({ projects }) => new Map(projects.map(item => [item.project_id, item.project_name])))
    .catch(error => { projectNames = undefined; throw error })
}

export async function loadProjectNames(ids: string[]): Promise<ReadonlyMap<string, string>> {
  const unique = [...new Set(ids)]
  if (!unique.length) return new Map()
  if (unique.length > 40) throw new Error('Too many project names')
  if (!apiBaseUrl) return staticProjectNames()
  const params = new URLSearchParams()
  for (const id of unique) params.append('ids', id)
  const current = await loadCurrentVersion()
  const data = await fetchJson<{ release_id: string; data_version: string; names: Record<string, string> }>(
    await directoryUrl('names?' + params),
  )
  if (data.release_id !== current.release_id || data.data_version !== current.data_version)
    throw new Error('Mixed releases')
  return new Map(Object.entries(data.names))
}

export async function loadPresentation(): Promise<PresentationPayload> {
  presentationPromise = cacheUntilRejected(
    presentationPromise,
    () =>
      versionedDataUrl('presentation.json').then((url) =>
        fetchJson<PresentationPayload>(url),
      ),
    () => {
      presentationPromise = undefined
    },
  )
  return presentationPromise
}

export async function loadPresentationCoverage(): Promise<PresentationCoveragePayload> {
  presentationCoveragePromise = cacheUntilRejected(
    presentationCoveragePromise,
    () =>
      versionedDataUrl('presentation-coverage.json').then((url) =>
        fetchJson<PresentationCoveragePayload>(url),
      ),
    () => {
      presentationCoveragePromise = undefined
    },
  )
  return presentationCoveragePromise
}

export async function loadSignalIndex(): Promise<SignalIndexPayload> {
  signalIndexPromise = cacheUntilRejected(
    signalIndexPromise,
    async () => {
      const data = await fetchJson<SignalIndexPayload>(await versionedDataUrl('analytics/signals/index.json'))
      if (data.data_version !== (await loadCurrentVersion()).data_version) throw new Error('Mixed releases')
      return data
    },
    () => {
      signalIndexPromise = undefined
    },
  )
  return signalIndexPromise
}

export async function loadSignal(insightId: string): Promise<SignalDetailPayload> {
  const url = await versionedDataUrl(
    `analytics/signals/${encodeURIComponent(insightId)}.json`,
  )
  return fetchJson<SignalDetailPayload>(url)
}

export async function loadMatrixIndex(): Promise<MatrixIndexPayload> {
  matrixIndexPromise = cacheUntilRejected(
    matrixIndexPromise,
    () =>
      versionedDataUrl('analytics/matrices/index.json').then((url) =>
        fetchJson<MatrixIndexPayload>(url),
      ),
    () => {
      matrixIndexPromise = undefined
    },
  )
  return matrixIndexPromise
}

export async function loadMatrixPage(
  matrixId: string,
  page: number,
): Promise<ResearchResultPage> {
  const url = await versionedDataUrl(
    `analytics/matrices/${encodeURIComponent(matrixId)}/pages/${String(page).padStart(3, '0')}.json`,
  )
  return fetchJson<ResearchResultPage>(url)
}

export async function loadAssociationIndex(): Promise<AssociationIndexPayload> {
  associationIndexPromise = cacheUntilRejected(
    associationIndexPromise,
    () =>
      versionedDataUrl('analytics/associations/index.json').then((url) =>
        fetchJson<AssociationIndexPayload>(url),
      ),
    () => {
      associationIndexPromise = undefined
    },
  )
  return associationIndexPromise
}

export async function loadResearchCatalog(): Promise<ResearchCatalogPayload> {
  researchCatalogPromise = cacheUntilRejected(
    researchCatalogPromise,
    () =>
      versionedDataUrl('research/index.json').then((url) =>
        fetchJson<ResearchCatalogPayload>(url),
      ),
    () => {
      researchCatalogPromise = undefined
    },
  )
  return researchCatalogPromise
}

export async function loadResearchPage(
  collection: string,
  page: number,
): Promise<ResearchResultPage> {
  if (!/^[a-z-]+$/.test(collection)) throw new Error('研究目录名称无效。')
  const url = await versionedDataUrl(
    `research/${collection}/pages/${String(page).padStart(3, '0')}.json`,
  )
  return fetchJson<ResearchResultPage>(url)
}

export async function loadChartIndex(): Promise<ChartIndexPayload> {
  chartIndexPromise = cacheUntilRejected(
    chartIndexPromise,
    () =>
      versionedDataUrl('analytics/charts/index.json').then((url) =>
        fetchJson<ChartIndexPayload>(url),
      ),
    () => {
      chartIndexPromise = undefined
    },
  )
  return chartIndexPromise
}

export async function loadChartDatasetPage(
  datasetId: string,
  page: number,
): Promise<ResearchResultPage> {
  const url = await versionedDataUrl(
    `analytics/chart-datasets/${encodeURIComponent(datasetId)}/pages/${String(page).padStart(3, '0')}.json`,
  )
  return fetchJson<ResearchResultPage>(url)
}

export async function loadMacroReportIndex(): Promise<MacroReportIndexPayload> {
  macroReportIndexPromise = cacheUntilRejected(
    macroReportIndexPromise,
    () =>
      versionedDataUrl('macro-reports/index.json').then((url) =>
        fetchJson<MacroReportIndexPayload>(url),
      ),
    () => {
      macroReportIndexPromise = undefined
    },
  )
  return macroReportIndexPromise
}

export async function loadReportProjects(reportId: string): Promise<ProjectReferencePayload> {
  return loadScopedProjects(`reports/${encodeURIComponent(reportId)}`)
}

export async function loadTrendProjects(): Promise<ProjectReferencePayload> {
  return loadScopedProjects('trends')
}

async function loadScopedProjects(scope: string): Promise<ProjectReferencePayload> {
  if (!apiBaseUrl) return loadProjectReferences()
  const { release_id: releaseId } = await loadCurrentVersion()
  if (!releaseId) throw new Error('无法确认当前数据版本。')
  const url = `${apiBaseUrl}/api/v1/web-releases/${encodeURIComponent(releaseId)}/${scope}/projects`
  const response = await fetch(url)
  if (!response.ok) throw new Error('暂时无法读取代表项目名称。')
  return response.json()
}

// Concurrent navigation and view requests share one parse of each versioned detail.
function recentDetails<T>(limit: number) {
  const entries = new Map<string, Promise<T>>()
  return (url: string, load = () => fetchJson<T>(url)) => {
    const cached = entries.get(url)
    if (cached) {
      entries.delete(url)
      entries.set(url, cached)
      return cached
    }
    const request = load()
    entries.set(url, request)
    if (entries.size > limit) entries.delete(entries.keys().next().value!)
    void request.catch(() => { if (entries.get(url) === request) entries.delete(url) })
    return request
  }
}
const projectDetail = recentDetails<ProjectDetailPayload>(6)
const reportDetail = recentDetails<MacroReportDetailPayload>(3)

export async function loadMacroReport(
  reportId: string,
): Promise<MacroReportDetailPayload> {
  const url = await versionedDataUrl(
    `macro-reports/${encodeURIComponent(reportId)}.json`,
  )
  return reportDetail(url)
}

async function loadAnalyticsProjection(name: string): Promise<AnalyticsPayload> {
  const cached = analyticsPromises.get(name)
  if (cached) return cached
  const request = versionedDataUrl(`analytics/${name}.json`)
    .then((url) => fetchJson<AnalyticsPayload>(url))
    .catch((error) => {
      analyticsPromises.delete(name)
      throw error
    })
  analyticsPromises.set(name, request)
  return request
}

export function loadOverviewAnalytics(): Promise<AnalyticsPayload> {
  return loadAnalyticsProjection('overview')
}

export function loadTrendsAnalytics(): Promise<AnalyticsPayload> {
  return loadAnalyticsProjection('trends')
}

export function loadLandscapeAnalytics(): Promise<AnalyticsPayload> {
  return loadAnalyticsProjection('landscape')
}

export async function loadAnalyticsChart(chartId: string): Promise<AnalyticsChartModule> {
  const cached = chartPromises.get(chartId)
  if (cached) return cached
  const request = versionedDataUrl(`analytics/charts/${encodeURIComponent(chartId)}.json`)
    .then((url) => fetchJson<AnalyticsChartModule>(url))
    .catch((error) => {
      chartPromises.delete(chartId)
      throw error
    })
  chartPromises.set(chartId, request)
  return request
}

export async function loadAnalyticsDrilldown(
  datasetId: string,
  rowIndex: number,
  shardSize: number,
): Promise<AnalyticsDrilldownPayload> {
  const shardNumber = Math.floor(rowIndex / shardSize) + 1
  const cacheKey = `${datasetId}:${shardNumber}`
  const cached = drilldownPromises.get(cacheKey)
  if (cached) return cached
  const request = versionedDataUrl(
    `analytics/drilldowns/${encodeURIComponent(datasetId)}/${String(shardNumber).padStart(3, '0')}.json`,
  )
    .then((url) => fetchJson<AnalyticsDrilldownPayload>(url))
    .catch((error) => {
      drilldownPromises.delete(cacheKey)
      throw error
    })
  drilldownPromises.set(cacheKey, request)
  return request
}

export async function loadReports(): Promise<ReportsPayload> {
  reportsPromise = cacheUntilRejected(
    reportsPromise,
    () => versionedDataUrl('reports.json').then((url) => fetchJson<ReportsPayload>(url)),
    () => {
      reportsPromise = undefined
    },
  )
  return reportsPromise
}

export async function loadAnalysisHealth(): Promise<AnalysisHealthPayload> {
  analysisHealthPromise = cacheUntilRejected(
    analysisHealthPromise,
    () =>
      versionedDataUrl('analysis-health.json').then((url) =>
        fetchJson<AnalysisHealthPayload>(url),
      ),
    () => {
      analysisHealthPromise = undefined
    },
  )
  return analysisHealthPromise
}

export async function loadPresentationCoverageSummary(): Promise<PresentationCoverageSummaryPayload> {
  presentationCoverageSummaryPromise = cacheUntilRejected(
    presentationCoverageSummaryPromise,
    async () => {
      try {
        const url = await versionedDataUrl('presentation-coverage-summary.json')
        return await fetchJson<PresentationCoverageSummaryPayload>(url)
      } catch (error) {
        if (apiBaseUrl) throw error
        const legacy = await loadPresentationCoverage()
        return {
          schema_version: '1.0',
          data_version: legacy.data_version,
          generated_at: legacy.generated_at,
          complete: legacy.complete,
          result_type_count: legacy.entries.length,
          total: legacy.entries.reduce((sum, entry) => sum + entry.total, 0),
          surfaced: legacy.entries.reduce((sum, entry) => sum + entry.surfaced, 0),
        }
      }
    },
    () => {
      presentationCoverageSummaryPromise = undefined
    },
  )
  return presentationCoverageSummaryPromise
}

export async function loadAdminPresentationCoverage(): Promise<PresentationCoveragePayload> {
  return fetchAdminJson<PresentationCoveragePayload>('presentation-coverage.json')
}

export function loadAdminAnalysisHealth(): Promise<AnalysisHealthPayload> {
  return fetchAdminJson<AnalysisHealthPayload>('analysis-health.json')
}

export async function loadDataHealth(): Promise<DataHealthPayload> {
  dataHealthPromise = cacheUntilRejected(
    dataHealthPromise,
    () =>
      versionedDataUrl('data-health.json').then((url) => fetchJson<DataHealthPayload>(url)),
    () => {
      dataHealthPromise = undefined
    },
  )
  return dataHealthPromise
}

export function loadAdminDataHealth(): Promise<DataHealthPayload> {
  return fetchAdminJson<DataHealthPayload>('data-health.json')
}

export async function loadVersionHistory(): Promise<VersionHistoryPayload> {
  versionHistoryPromise = cacheUntilRejected(
    versionHistoryPromise,
    () =>
      versionedDataUrl('version-history.json').then((url) =>
        fetchJson<VersionHistoryPayload>(url),
      ),
    () => {
      versionHistoryPromise = undefined
    },
  )
  return versionHistoryPromise
}

export function loadAdminVersionHistory(): Promise<VersionHistoryPayload> {
  return fetchAdminJson<VersionHistoryPayload>('version-history.json')
}

export async function loadProject(projectId: string): Promise<ProjectDetailPayload> {
  const url = await versionedDataUrl(`projects/${encodeURIComponent(projectId)}.json`)
  return projectDetail(url)
}

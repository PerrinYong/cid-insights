import { projectPage } from './project-page'
import { aboutPage } from './about'
import { reportPage } from './report-page'
import { catalogEn, notFoundEn, unavailableEn } from '@/english/catalog'
import type {
  AssociationIndexPayload, ChartIndexPayload, MacroReportDetailPayload, MacroReportIndexPayload, MatrixIndexPayload,
  OverviewPayload, ProjectCatalogPayload, ProjectDetailPayload, ProjectPagePayload,
  ProjectReferencePayload, ResearchCatalogPayload, SignalDetailPayload, SignalIndexPayload,
} from '@/types/serving'
import { chartTopic, metricName, topicName } from '@/content/metric-labels'
import { labelDimensionValue } from '@/taxonomy/labels'
import { reportTopic } from './report-topics'
import {
  catalog, chartPageSize, collectionPage, datasetPage, filtered, matrixPage, metadata, missing,
  pagination, projectJumps, signalPage, unavailable, type Page, type Query,
} from './pages'

export type ReadDocument = <T>(path: string) => Promise<T | null>
type Result = { page: Page; body: string }
const notFound = { page: missing, body: '' }
const idPattern = /^[a-zA-Z0-9_-]{1,128}$/

function escape(text: string) {
  return text.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;')
}
function paragraph(text?: string | null) {
  return text ? '<p>' + escape(text) + '</p>' : ''
}
function link(href: string, label: string) {
  return '<a href="' + escape(href) + '">' + escape(label) + '</a>'
}
function projectLink(id: string, label: string) {
  return idPattern.test(id) ? link('/projects/' + id, label) : escape(label)
}
function list(items: string[]) {
  return items.length ? '<ul><li>' + items.join('</li><li>') + '</li></ul>' : ''
}
function required<T>(data: T | null) {
  if (!data) throw new Error('Incomplete public document')
  return data
}
function adjacent(path: string, n: number, last: number) {
  const jump = (i: number, text: string) => link(path + (i > 1 ? '?page=' + i : ''), text)
  const shortcuts = path === '/projects' ? projectJumps(n, last) : []
  return '<nav>' + (n > 2 ? jump(1, '首页') + ' ' : '') + (n > 1 ? jump(n - 1, '上一页') : '') +
    ' 第 ' + n + ' / ' + last + ' 页 ' + (n < last ? jump(n + 1, '下一页') : '') +
    (n + 1 < last ? ' ' + jump(last, '末页') : '') + (shortcuts.length ?
      '<details><summary>按页跳转</summary>' + shortcuts.map(i => jump(i, '第 ' + i + ' 页')).join(' ') + '</details>' : '') + '</nav>'
}

function overview(path: string, data: OverviewPayload) {
  const { meta } = data
  const scope = paragraph('收录 ' + meta.sample_size + ' 个项目，已分析 ' + meta.analyzed_sample_size +
    ' 个。占比仅描述收录样本，不能推算市场份额。')
  if (path === '/') return scope + '<h2>新收录的项目</h2>' + list(data.latest_projects.slice(0, 8)
    .map(item => projectLink(item.project_id, item.project_name) + paragraph(item.one_sentence)))
  if (path === '/analytics/monthly') {
    const month = (meta.source_snapshot_generated_at || meta.generated_at).slice(0, 7)
    return list(data.monthly_collection.filter(row => row.month < month).slice(-12)
      .map(row => escape(row.month) + ' 新增收录 ' + Number(row.count) + ' 个项目'))
  }
  if (path === '/analytics') return '<h2>从问题出发</h2>' + list([
    link('/projects', '找同类产品') + '，按用户、任务和产品形态筛选。',
    link('/analytics/overview', '哪些领域的项目最多？') + ' 对照各领域、用户和技术的分布。',
    link('/analytics/monthly', '每个月新收录了多少项目？'),
    link('/analytics/trends', '哪些需求和功能在新增项目中占比上升？'),
    link('/analytics/relationships', '哪些用户和产品形态经常一起出现？'),
    link('/analytics/research/charts', '核对完整数据与代表案例'),
  ]) + scope
  return scope + data.distributions.filter(group => ['primary_domain', 'ai_role'].includes(group.dimension))
    .map(group => '<h2>' + (group.dimension === 'primary_domain' ? '产品领域分布' : 'AI 在产品中的作用') +
      '</h2>' + paragraph('样本为 ' + group.sample_size + ' 个已分析项目。') + list(group.items.map(row =>
        escape(labelDimensionValue(group.dimension, row.value)) + ' · ' + Number(row.count) + ' 个，占 ' +
        (row.share * 100).toFixed(1) + '%'))).join('')
}

async function project(id: string, read: ReadDocument): Promise<Result> {
  const data = await read<ProjectDetailPayload>('projects/' + id)
  if (!data) {
    const refs = required(await read<ProjectReferencePayload>('project-reference/' + id))
    if (refs.projects.some(row => row.project_id === id)) throw new Error('Project detail missing')
    return notFound
  }
  const p = data.project
  if (p.project_id !== id) throw new Error('Wrong project')
  const page = projectPage(p)
  const editorial = p.latest_analysis?.editorial
  const original = /^https?:\/\/[^\s/]+/i.test(p.primary_url) && p.primary_link_health?.status !== 'unsafe'
    ? '<p><a rel="noreferrer" href="' + escape(p.primary_url) + '">查看项目原始入口</a></p>' : ''
  const body = paragraph('开发者 ' + p.developer_name + ' · 收录于 ' + (p.first_collected_on || '日期未知') +
    ' · 名录状态 ' + labelDimensionValue('status', p.status)) +
    (page.exclude ? paragraph('项目分析有待补充或更新。') :
      paragraph(editorial?.why_it_matters) + list((editorial?.key_takeaways ?? []).map(escape))) + original +
    list((data.similar_projects ?? []).map(row => projectLink(row.similar_project_id, row.similar_project_name || '相关项目')))
  return { page, body }
}

async function reports(id: string | undefined, query: Query, read: ReadDocument): Promise<Result> {
  const index = required(await read<MacroReportIndexPayload>('macro-reports/index'))
  const visible = index.reports.filter(row => row.report_type !== 'weekly')
  if (!id) return { page: catalog['/reports'], body: list(visible
    .filter(row => !query.type || query.type === 'all' || row.report_type === query.type)
    .map(row => paragraph(reportTopic(row, index.data_version)) +
      link('/reports/' + row.report_id, row.title) + paragraph(row.executive_summary))) }
  if (!visible.some(row => row.report_id === id)) return notFound
  const { report } = required(await read<MacroReportDetailPayload>('macro-reports/' + id))
  if (report.report_id !== id || report.report_type === 'weekly' || report.validation_status !== 'validated')
    throw new Error('Invalid public report')
  const groups = [
    ['业务与商业', report.business_findings], ['技术与实现', report.technology_findings],
    ['需求与技术', report.cross_perspective_findings], ['使用环境', report.social_findings],
    ['有待验证的变化', report.watch_signals], ['相反的证据', report.counterevidence],
  ] as const
  const names = new Map<string, string>()
  if (groups.some(([, claims]) => claims.some(claim => claim.project_ids.length))) {
    const refs = required(await read<ProjectReferencePayload>('report-projects/' + id))
    for (const row of refs.projects) names.set(row.project_id, row.project_name)
  }
  const body = paragraph('收录窗口 ' + report.period_start + ' 至 ' + report.period_end) +
    paragraph(report.data_health_summary) + groups.map(([label, claims]) => !claims.length ? '' :
      '<h2>' + label + '</h2>' + claims.map(claim => '<h3>' + escape(claim.headline) + '</h3>' +
        paragraph(claim.statement) + list(claim.caveats.map(escape)) +
        list(claim.project_ids.filter(key => names.has(key)).map(key => projectLink(key, names.get(key)!)))).join('')).join('') +
    list(report.limitations.map(escape))
  return { page: reportPage(report), body }
}

export async function resolvePage(path: string, query: Query, read: ReadDocument): Promise<Result> {
  if (path === '/about') return aboutPage(false)
  if (path === '/projects/compare') return { page: catalog[path], body: paragraph('请启用 JavaScript 查看项目对比。') }
  const page = catalog[path]
  const n = pagination(path, query)
  if (!n) return notFound
  if (page && path.startsWith('/admin/')) return { page, body: '' }
  if (path === '/analytics/relationships/associations') {
    const index = required(await read<AssociationIndexPayload>('analytics/associations/index'))
    return { page, body: paragraph('共 ' + Number(index.total) + ' 条关联记录，仅展示汇总结果。') }
  }
  if (['/', '/analytics', '/analytics/overview', '/analytics/monthly'].includes(path)) {
    return { page, body: overview(path, required(await read<OverviewPayload>('overview'))) }
  }
  if (path === '/projects') {
    const index = required(await read<ProjectCatalogPayload>('projects/index'))
    if (n > index.page_count) return notFound
    if (filtered(path, query)) return { page, body: paragraph('请启用 JavaScript 查看筛选结果。') }
    const data = required(await read<ProjectPagePayload>('projects/pages/' + String(n).padStart(3, '0')))
    if (data.page !== n || data.total !== index.total || !data.projects.length) throw new Error('Incomplete page')
    return { page, body: list(data.projects.map(item => projectLink(item.project_id, item.project_name) +
      paragraph(item.one_sentence))) + adjacent(path, n, index.page_count) }
  }
  const id = path.split('/').pop()!
  if (!idPattern.test(id)) return notFound
  if (path === '/projects/' + id && id.startsWith('project-')) return project(id, read)
  if (path === '/reports') return reports(undefined, query, read)
  if (path === '/reports/' + id && id.startsWith('macro-report-')) return reports(id, query, read)
  if (path === '/analytics/trends' || (path === '/analytics/trends/' + id && id.startsWith('insight-'))) {
    const index = required(await read<SignalIndexPayload>('analytics/signals/index'))
    if (page) return { page, body: list(index.signals.map(row => link(path + '/' + row.insight_id,
      metricName(row) + (row.metric_id.startsWith('iso_week.') ? '（周）' : '（月）')))) }
    if (!index.signals.some(row => row.insight_id === id)) return notFound
    const detail = required(await read<SignalDetailPayload>('analytics/signals/' + id))
    if (detail.candidate.insight_id !== id) throw new Error('Wrong signal')
    const c = detail.comparison
    const grade = { strong: '强证据', moderate: '中等证据', watch: '继续观察', insufficient: '证据不足' }
    return { page: signalPage(detail), body: paragraph(grade[detail.candidate.evidence_grade] +
      '。近期占比较对照期变化 ' + c.share_change_pp.toFixed(1) + ' 个百分点。') +
      paragraph('近期样本 ' + c.recent_denominator + ' 个，对照期 ' +
      c.baseline_period_ids.join('、') + '，样本 ' + c.baseline_denominator + ' 个。') +
      list(detail.candidate.limitations.map(escape)) +
      list(detail.representative_projects.map(row => projectLink(row.project_id, row.project_name))) }
  }
  if (path === '/analytics/relationships' || path === '/analytics/relationships/' + id) {
    const index = required(await read<MatrixIndexPayload>('analytics/matrices/index'))
    if (page) return { page, body: list(index.matrices.map(row => link(path + '/' + row.matrix_id,
      topicName(row.x_dimension) + ' × ' + topicName(row.y_dimension)))) }
    const matrix = index.matrices.find(row => row.matrix_id === id)
    return matrix ? { page: matrixPage(matrix), body: '' } : notFound
  }
  if (path === '/analytics/research/charts' || path === '/analytics/research/chart-datasets/' + id) {
    const index = required(await read<ChartIndexPayload>('analytics/charts/index'))
    if (!page) return index.charts.some(row => row.dataset_id === id) ? { page: datasetPage(id), body: '' } : notFound
    const last = Math.ceil(index.charts.length / chartPageSize)
    if (n > last) return notFound
    return { page, body: list(index.charts.slice((n - 1) * chartPageSize, n * chartPageSize).map(row =>
      link('/analytics/research/chart-datasets/' + row.dataset_id, chartTopic(row.dataset_id).title) +
      paragraph(chartTopic(row.dataset_id).question))) + adjacent(path, n, last) }
  }
  if (path === '/analytics/research/' + id) {
    const collection = collectionPage(id)
    if (collection === missing) return notFound
    const index = required(await read<ResearchCatalogPayload>('research/index'))
    const item = index.collections.find(row => row.collection === id)
    return item ? { page: collection, body: paragraph('共 ' + Number(item.total) + ' 条记录。') } : notFound
  }
  return notFound
}

export function render(shell: string, path: string, query: Query, base: string, result: Result,
  release?: { release_id: string; data_version: string }, english = false) {
  const { body } = result
  const status = result.page === missing ? 404 : result.page === unavailable ? 503 : 200
  const page = english && status !== 200 ? (status === 404 ? notFoundEn : unavailableEn) : result.page
  const head = metadata(path, query, page, base, english)
  const extra = (head.canonical ? '<link rel="canonical" href="' + escape(head.canonical) + '">' : '') +
    head.alternates.map(row => '<link rel="alternate" hreflang="' + row.lang + '" href="' + escape(row.href) + '">').join('') +
    (head.schema ? '<script id="cid-schema" type="application/ld+json">' +
      JSON.stringify(head.schema).replace(/</g, '\\u003c') + '</script>' : '')
  const fields: Record<string, string> = {
    'og:locale': english ? 'en_US' : 'zh_CN',
    'og:title': head.title, 'twitter:title': head.title, 'og:url': head.canonical,
    'og:description': head.description, 'twitter:description': head.description,
    description: head.description, robots: head.robots,
  }
  const menu = english ? catalogEn : catalog
  const ui = '<main class="cid-summary"><nav>' + Object.keys(menu).filter(key => !menu[key].exclude)
    .map(key => link((english ? '/en' : '') + key, menu[key].heading)).join(' · ') + '</nav>' +
    paragraph(page.topic) + '<h1>' + escape(page.heading) +
    '</h1>' + paragraph(page.description) + body + '</main>'
  const html = shell.replace(/<title>[^<]*<\/title>/, () => '<title>' + escape(head.title) + '</title>' + extra)
    .replace(/(<meta\s+(?:name|property)="([^"]+)"\s+content=")[^"]*"/g,
      (tag, prefix, key) => fields[key] === undefined ? tag : prefix + escape(fields[key]) + '"')
    .replace('<html lang="zh-CN"', () => '<html lang="' + (english ? 'en' : 'zh-CN') + '" data-cid-path="' + escape(path) + '"' +
      (release ? ' data-cid-release="' + escape(release.release_id) + '" data-cid-version="' + escape(release.data_version) + '"' : ''))
    .replace('<div id="app"></div>', () => '<div id="app">' + ui + '</div>')
  return { status, html: status === 200 ? html : html.replace(/<script type="module"[^>]*><\/script>/g, '') }
}

import { edition } from '@/english/editions'
import { reviewedProfile } from '@/english/profiles'
import { reportTopic } from './report-topics'
import { chartTopic, metricName, topicName } from '@/content/metric-labels'
import type { MacroReport, MatrixIndexItem, ProjectDetailPayload, SignalDetailPayload } from '@/types/serving'

export interface Page {
  heading: string
  title: string
  description: string
  exclude?: boolean
  bilingual?: boolean
  topic?: string
}

function page(heading: string, title: string, description: string, exclude = false): Page {
  return { heading, title, description, exclude }
}

export const catalog: Record<string, Page> = {
  '/': page('项目总览', '中国独立开发者在做什么？项目、需求与技术趋势', '从中国独立开发者的公开项目出发，了解产品为谁解决什么问题，比较不同做法，追踪新收录项目的变化。'),
  '/projects': page('项目库', '中国独立开发者项目列表｜按需求、平台与产品类型筛选', '在中国独立开发者项目列表中按需求、平台和产品类型筛选，点开项目名查看具体做法、局限和原始链接。'),
  '/analytics': page('数据与趋势', '独立开发者数据分析｜项目构成、收录趋势与特征关系', '按问题选择统计图表，了解中国独立开发项目的用户、产品形态、技术选择和跨期变化。'),
  '/analytics/overview': page('总体统计', '独立开发者项目统计｜领域、用户与产品形态分布', '查看已分析项目的领域、目标用户、需求、技术领域和商业化情况。占比仅描述收录样本。'),
  '/analytics/monthly': page('月度观察', '独立开发者项目月度统计｜每月新增收录与构成', '按完整自然月查看新增收录的项目数量、目标用户和技术领域。收录日期不代表产品发布日期。'),
  '/analytics/trends': page('趋势分析', '独立开发趋势｜新收录项目的特征占比变化', '比较不同时间窗口的项目数量、占比变化、证据强度与代表项目。'),
  '/analytics/relationships': page('关系图谱', '独立开发者产品与用户需求｜常见特征组合', '对照用户、任务、产品形态和收费方式，查看哪些特征在项目样本中共同出现。共现不能证明因果关系。'),
  '/analytics/relationships/associations': page('关联组合', '独立开发项目常见特征组合', '查看多类特征在同一项目中出现的组合和适用边界。', true),
  '/analytics/research/charts': page('完整研究图表目录', '独立开发者项目图表｜按问题查找数据与案例', '按主题查看项目构成、收录量、跨期变化和交叉统计，打开明细核对数据与案例。'),
  '/reports': page('分析报告', '中国独立开发者研究报告｜月报、长期趋势与专题', '读月报了解当月新增收录，读趋势报告比较前后变化，再回到代表项目核对证据。'),
  '/admin/login': page('管理员访问', '管理员登录', '仅限管理员访问。', true),
  '/admin/data-methodology': page('数据与方法', '数据与方法 · 管理员', '仅限管理员访问。', true),
}

export const chartPageSize = 8
export const missing = page('找不到这个页面', '页面不存在', '地址可能有误，或内容已不在当前公开版本中。请从项目库或分析报告继续查找。', true)
export const unavailable = page('数据暂时不可用', '暂时无法读取数据', '请稍后重新加载此页。', true)
export const pending = page('正在加载', '正在读取项目与研究数据', '正在读取当前公开版本。', true)

export function projectPage(project: ProjectDetailPayload['project']) {
  const editorial = project.latest_analysis?.editorial
  const name = project.project_name
  const approved = project.analysis_status === 'approved' && !!editorial?.one_sentence?.trim()
  const host = project.primary_url.match(/^https?:\/\/([^/?#:@\s]+)/i)?.[1]
  const source = host === 'github.com' ? 'GitHub' : ''
  const context = [project.developer_name || host, source].filter(Boolean).join(' · ')
  const scope = project.status === 'closed' ? '已关闭项目回顾'
    : project.status === 'developing' ? '开发中项目介绍'
    : approved ? '产品与技术分析' : '项目简介'
  const result = page(name, [name, context, scope].filter(Boolean).join('｜'),
    editorial?.one_sentence || project.source_records[0]?.project_description || name, !approved)
  return { ...result, bilingual: reviewedProfile(project)?.index === true }
}

export function reportPage(report: MacroReport) {
  const period = report.report_type === 'monthly' ? report.period_start.slice(0, 7) + ' 月报' : '独立开发者研究'
  const topic = reportTopic(report, report.data_version)
  const result = page(report.title, topic || report.title + '｜' + period, report.executive_summary,
    report.report_type === 'weekly' || report.validation_status !== 'validated' || !report.executive_summary.trim())
  return { ...result, topic, bilingual: !!edition(report) }
}

export function signalPage(detail: SignalDetailPayload) {
  const label = metricName(detail.metric)
  const period = detail.metric.period_grain === 'iso_week' ? '周' : '月'
  const c = detail.comparison
  const window = c.recent_period_ids
  return page(label, label + '｜独立开发项目' + period + '度占比变化',
    window[0] + ' 至 ' + window[window.length - 1] + '，新收录样本中该特征占比为 ' +
    (c.recent_share * 100).toFixed(1) + '%，对照期为 ' + (c.baseline_share * 100).toFixed(1) +
    '%。查看样本量、代表项目和解释边界。', !['strong', 'moderate'].includes(detail.candidate.evidence_grade))
}

export function matrixPage(matrix: MatrixIndexItem) {
  const heading = topicName(matrix.x_dimension) + ' × ' + topicName(matrix.y_dimension)
  return page(heading, '独立开发项目的' + heading, '在 ' + matrix.sample_size + ' 个项目中，共观察到 ' +
    matrix.cell_count + ' 种组合。查看两种特征共同出现的案例和统计范围。', true)
}

export function datasetPage(id: string) {
  const topic = chartTopic(id)
  const title = id === 'chart-dataset-snapshot-technology' ? '独立开发者技术栈' : '独立开发项目的' + topic.title
  return page('完整图表数据', title + '｜图表明细', topic.question + ' 查看各项数值和对应项目，核对图中没有展开的部分。', true)
}

export const collections: Record<string, { label: string; summary: string }> = {
  'metric-definitions': { label: '指标定义', summary: '每个指标计算什么、分母是什么，以及不能代表什么。' },
  'period-populations': { label: '周期总体', summary: '每个完整周/月包含多少项目、开发者和分析覆盖。' },
  observations: { label: '指标观测', summary: '指标在具体周期中的计数、分母、占比与不确定性。' },
  series: { label: '时间序列', summary: '把同一指标的周期观测组织成可复算序列。' },
  'rolling-windows': { label: '滚动窗口', summary: '跨多个完整周期形成的平滑观察窗口。' },
  comparisons: { label: '周期比较', summary: '近期与基线的计数、占比变化、精度和多重比较结果。' },
  trends: { label: '趋势模型', summary: '方向、证据等级、敏感性冲突和混杂提醒。' },
}

export function collectionPage(id: string) {
  const item = collections[id]
  return item?.label ? page(item.label, '独立开发项目统计口径｜' + item.label, item.summary, true) : missing
}

export type Query = Record<string, string | null | (string | null)[] | undefined>

// On the first page give readers a short path to every block of ten pages.
export function projectJumps(current: number, last: number) {
  if (current !== 1 || last <= 10) return []
  return Array.from({ length: Math.floor((last - 1) / 10) }, (_, i) => (i + 1) * 10)
}

export function pagination(path: string, query: Query) {
  const paged = path === '/projects' || path === '/analytics/research/charts'
  const value = paged ? query.page : undefined
  if (value === undefined) return 1
  return typeof value === 'string' && /^[1-9]\d*$/.test(value) && Number.isSafeInteger(Number(value)) ? Number(value) : 0
}

export function filtered(path: string, query: Query) {
  if (path === '/reports') return !!query.type && query.type !== 'all'
  return path === '/projects' && Object.keys(query).some(key =>
    key !== 'page' && !(key === 'sort' && query.sort === 'collected_desc') &&
    !/^(utm_.*|gclid|fbclid|msclkid|ref)$/i.test(key))
}

export function metadata(path: string, query: Query, content: Page, base: string, english = false) {
  const number = pagination(path, query)
  const excluded = content.exclude || !number || filtered(path, query)
  const suffix = path + (number > 1 ? '?page=' + number : '')
  const canonical = excluded ? '' : base + (english ? '/en' : '') + suffix
  const paired = catalog[path]?.exclude === false || path.startsWith('/analytics/trends/') || content.bilingual
  const alternates = canonical && paired ? [
    { lang: 'zh-CN', href: base + suffix }, { lang: 'en', href: base + '/en' + suffix },
  ] : []
  const title = content.title + (number > 1 ? (english ? ' · Page ' + number : ' · 第 ' + number + ' 页') : '') + ' - CID Insights'
  const description = content.description.replace(/\s+/g, ' ').trim()
  const robots = path.startsWith('/admin/') ? 'noindex,nofollow' : excluded ? 'noindex,follow' : 'index,follow,max-image-preview:large'
  const schema = canonical && path === '/' ?
    { '@context': 'https://schema.org', '@type': 'WebSite', name: 'CID Insights', alternateName: '中国独立开发者洞察', url: canonical } : null
  return { title, description, canonical, robots, schema, alternates }
}

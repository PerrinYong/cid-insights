import type { ReadDocument } from '@/seo/render'
import { aboutPage } from '@/seo/about'
import { missing, pagination, type Query } from '@/seo/pages'
import type { MacroReportDetailPayload, MacroReportIndexPayload, OverviewPayload, ProjectReferencePayload, ProjectPagePayload, SignalDetailPayload, SignalIndexPayload } from '@/types/serving'
import { catalogEn, label, page } from './catalog'
import { card, esc, facts, grid, link, original, paragraph, percent, required, section } from './html'
import { directory, project, projectCard } from './projects'
import { research } from './research'
import { localTasks } from '@/projects/research-links'

const absent = { page: missing, body: '' }
const topics = [
  ['/analytics/overview', 'What kinds of products are listed?', 'Compare categories and the role of AI.'],
  ['/analytics/monthly', 'How fast is the directory growing?', 'Follow additions by complete month.'],
  ['/analytics/trends', 'Which features are gaining ground?', 'Compare shares, samples and evidence.'],
  ['/analytics/relationships', 'Which features appear together?', 'Compare audiences, tasks and product formats.'],
  ['/analytics/research/charts', 'Where are the full figures?', 'Browse charts, measures and sample definitions.'],
  ['/analytics/research/chart-datasets/chart-dataset-snapshot-technology', 'Which technologies are visible?', 'Inspect tech stack data and unknowns.'],
]
function bars(rows: [string, number, number | null][]) {
  const max = Math.max(1, ...rows.map(row => row[1]))
  return rows.map(([text, count, share]) => '<div class="en-bar"><span>' + esc(text) +
    '</span><meter aria-label="' + esc(text) + '" min="0" max="' + max + '" value="' + Number(count) +
    '"></meter><b>' + Number(count) + '</b>' + (share === null ? '' : '<small>' + percent(share) + '</small>') + '</div>').join('')
}
function overview(path: string, data: OverviewPayload) {
  const { meta } = data
  const date = (meta.source_snapshot_generated_at || meta.generated_at).slice(0, 10)
  const scope = facts([['Projects listed', meta.sample_size], ['Projects analyzed', meta.analyzed_sample_size], ['Directory snapshot', date]])
  const note = paragraph('This sample comes from the Chinese Independent Developer community directory. Listing dates can differ from launch dates. These figures cannot establish market share, revenue or adoption.')
  if (path === '/') return scope +
    '<form role="search" method="get" action="' + esc(import.meta.env.BASE_URL + 'en/projects') +
    '"><div><input name="q" type="search" aria-label="Search projects" placeholder="Try JavaScript, education or automation"><button type="submit">Search projects</button></div></form>' +
    '<nav>' + link('/projects', 'Explore projects →') + link('/reports', 'Read research reports →') +
    '</nav>' + section('Recently listed', grid(data.latest_projects.slice(0, 6).map(row => projectCard(row)))) +
    section('Explore the numbers', grid(topics.slice(0, 2).map(([url, title, text]) => card(url, title, text)))) + note
  if (path === '/analytics') return grid(topics.map(([url, title, text]) => card(url, title, text))) +
    '<details class="local-tools"><summary>Local-first tools: web or desktop first?</summary>' +
    localTasks.map(row => '<div><strong>' + row.en + '</strong>' + row.links.map(item =>
      '<a aria-label="' + row.en + ' · ' + item.en + '" href="' + esc(import.meta.env.BASE_URL + 'en' + item.path) + '">' + item.en + '</a>').join('') + '</div>').join('') +
    paragraph('Only analyzed local-first projects are included. A product can offer both versions. A web interface may still require a local installation. Check the project documentation.') +
    '</details>' + scope + note
  if (path === '/analytics/monthly') {
    const months = data.monthly_collection.filter(m => m.month < date.slice(0, 7)).reverse()
    return scope + section('Most recent complete months', bars(months.slice(0, 12).map(m => [m.month, m.count, null]))) +
      (months.length > 12 ? '<details><summary>Earlier months</summary>' + bars(months.slice(12).map(m => [m.month, m.count, null])) + '</details>' : '') +
      link('/analytics/research/chart-datasets/chart-dataset-calendar_month-source-activity', 'Monthly project and developer counts')
  }
  return scope + data.distributions.map(group => section(label(group.dimension) + ' · ' + group.sample_size +
    (group.dimension === 'source_board' ? ' listings across sections' : ' projects'),
    bars(group.items.map(item => [label(item.value), item.count, item.share])))).join('') + note
}

async function reports(id: string | undefined, query: Query, read: ReadDocument) {
  const [index, { claimGroups, edition, hasTranslation }] = await Promise.all([
    required<MacroReportIndexPayload>(read, 'macro-reports/index'), import('./editions'),
  ])
  const visible = index.reports.filter(r => r.report_type !== 'weekly')
  if (!id) {
    const filters = ['all', ...new Set(visible.map(row => row.report_type))]
    const navigation = '<nav>' + filters.map(k => link('/reports' + (k === 'all' ? '' : '?type=' + k), label(k))).join('') + '</nav>'
    const rows = visible.filter(r => !query.type || query.type === 'all' || query.type === r.report_type)
    const cards: string[] = []
    // Preserve the index order and cap the number of concurrent SSR subrequests.
    const renderCard = async (r: typeof rows[number]) => {
      const detail = hasTranslation(r.report_id) ? await required<MacroReportDetailPayload>(read, 'macro-reports/' + r.report_id) : null
      const copy = detail?.report.report_id === r.report_id ? edition(detail.report) : undefined
      return card('/reports/' + r.report_id, copy?.heading || label(r.report_type) + ' · ' + r.period_start,
        copy?.summary || 'Original report available in Chinese.', label(r.report_type) + ' · ' + r.period_start + ' – ' + r.period_end)
    }
    for (let start = 0; start < rows.length; start += 4) {
      cards.push(...await Promise.all(rows.slice(start, start + 4).map(renderCard)))
    }
    return { page: catalogEn['/reports'], body: navigation + (grid(cards) || paragraph('No reports match this filter.')) }
  }
  if (!visible.some(r => r.report_id === id)) return absent
  const { report } = await required<MacroReportDetailPayload>(read, 'macro-reports/' + id)
  if (report.report_id !== id || report.report_type === 'weekly' || report.validation_status !== 'validated') throw new Error('Wrong report')
  const period = report.period_start + ' – ' + report.period_end
  const source = original('/reports/' + id, 'Full report and limitations in Chinese')
  const copy = edition(report)
  if (!copy) return {
    page: page(label(report.report_type) + ' · ' + period, 'This report is currently available in Chinese.', undefined, true), body: source,
  }
  const refs = await required<ProjectReferencePayload>(read, 'report-projects/' + id)
  const names = new Map(refs.projects.map(p => [p.project_id, p.project_name]))
  const titles = ['Products and users', 'Technology', 'Social context', 'Across categories', 'What to watch', 'Counterevidence']
  const sections = claimGroups.map((key, i) => section(titles[i], report[key].map(c => {
    const examples = c.project_ids.filter(pid => names.has(pid)).map(pid => link('/projects/' + pid, names.get(pid)!))
    return paragraph(copy.findings[c.claim_id].text) + (examples.length ? '<nav>Examples ' + examples.join('') + '</nav>' : '')
  }).join(''))).join('')
  return { page: { ...page(copy.heading, copy.summary, copy.title), bilingual: true }, body:
    '<div class="en-reading"><small>' + esc(label(report.report_type) + ' · ' + period) + '</small>' + sections +
    section('How to read these results', paragraph(copy.limitation)) +
    paragraph('This English digest covers the findings from the directory sample. Listing dates can differ from launch dates.') + source + '</div>' }
}

const change = (value: number) => (value > 0 ? '+' : '') + value.toFixed(1) + ' pp'
const months = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']

export function periodRange(periods: string[]) {
  const start = periods[0]
  const end = periods[periods.length - 1]
  if (!start || !end) return 'Unknown period'
  const name = (key: string) => key.includes('-W') ? 'W' + key.slice(6) : months[Number(key.slice(5)) - 1]
  const first = name(start)
  const last = name(end)
  if (!first || !last) return periods.join(', ')
  return (start === end ? '' : first + (start.slice(0, 4) === end.slice(0, 4) ? '' : ' ' + start.slice(0, 4)) + '–') +
    last + ' ' + end.slice(0, 4)
}

function feature(dimension?: string | null, value?: string | null) {
  const topic = label(value)
  if (value === 'unknown') return 'Unspecified ' + label(dimension).toLowerCase()
  switch (dimension) {
    case 'capability': return topic + ' features'
    case 'target_user': return 'Tools for ' + topic.toLowerCase()
    case 'product_form': return value === 'web' ? 'Web apps' : topic + ' as a product format'
    case 'primary_jtbd': return value === 'generate_content' ? 'Content generation as the main task' : topic + ' as the main task'
    case 'technical_domain': return topic + ' as a technology area'
    case 'technical_layer': return 'Work on the ' + topic.toLowerCase() + ' layer'
    case 'primary_domain': return value?.endsWith('_tools') ? topic : topic + ' products'
    case 'human_need': return 'Tools for ' + topic.toLowerCase()
    case 'source_board': return 'Entries from the ' + topic.toLowerCase() + ' section'
    case 'open_source': return value === 'yes' ? 'Open-source software' : 'Open source · ' + topic
    case 'ai_role': return value === 'core' ? 'AI as a core function' : 'Role of AI · ' + topic
    case 'monetization_status': return topic + ' products'
    case 'delivery_mode': return topic + ' software'
    default: return topic
  }
}

async function trends(id: string | undefined, read: ReadDocument) {
  const index = await required<SignalIndexPayload>(read, 'analytics/signals/index')
  const path = '/analytics/trends'
  const rows = index.signals.map(row => ({ ...row, name: feature(row.dimension, row.dimension_value),
    grain: row.metric_id.startsWith('iso_week.') ? 'Weekly' : 'Monthly' }))
  if (!id) return { page: catalogEn[path], body: grid(rows.map(r => card(path + '/' + r.insight_id, r.name,
    percent(r.baseline_share) + ' → ' + percent(r.recent_share) + '  (' + change(r.share_change_pp) + ')',
    r.grain + ' · ' + label(r.evidence_grade)))) }
  const row = rows.find(r => r.insight_id === id)
  if (!row) return absent
  const detail = await required<SignalDetailPayload>(read, 'analytics/signals/' + id)
  if (detail.candidate.insight_id !== id || detail.candidate.evidence_grade !== row.evidence_grade) throw new Error('Wrong comparison')
  const c = detail.comparison
  const topic = label(row.dimension_value)
  const window = periodRange([...c.baseline_period_ids, ...c.recent_period_ids])
  const heading = row.name + ' · Chinese indie projects, ' + window
  const count = (n: number) => String(n).replace(/\B(?=(\d{3})+(?!\d))/g, ',')
  const summary = 'In ' + periodRange(c.recent_period_ids) + ', ' + count(c.recent_count) + ' of ' +
    count(c.recent_denominator) + ' new listings carried the “' + topic + '” tag, compared with ' +
    count(c.baseline_count) + ' of ' + count(c.baseline_denominator) + ' in ' + periodRange(c.baseline_period_ids) +
    '. The share moved from ' + percent(c.baseline_share) + ' to ' + percent(c.recent_share) +
    ' (' + change(c.share_change_pp) + ').'
  const body = facts([['Measure', label(row.dimension)], ['Evidence', label(row.evidence_grade)], ['Change', change(c.share_change_pp)], ['Adjusted q', c.q_value?.toPrecision(3) || 'Unknown']]) +
    section('Baseline', paragraph(c.baseline_period_ids.join(', ')) + facts([['Projects', c.baseline_count + ' / ' + c.baseline_denominator],
      ['Share', percent(c.baseline_share)], ['Coverage', percent(c.baseline_coverage)]])) +
    section('Recent window', paragraph(c.recent_period_ids.join(', ')) + facts([['Projects', c.recent_count + ' / ' + c.recent_denominator],
      ['Share', percent(c.recent_share)], ['Coverage', percent(c.recent_coverage)]])) +
    (row.evidence_grade === 'watch' ? paragraph('This comparison is on the watchlist. The evidence is too limited to establish a sustained trend.') : '') +
    paragraph('A percentage point (pp) is the difference between two percentages. Changes in who submitted projects or how much was documented can also affect these results.') +
    section('Representative projects', detail.representative_projects.map(p => '<p>' + link('/projects/' + p.project_id, p.project_name) + '</p>').join(''))
  return { page: page(heading, summary, heading, !['strong', 'moderate'].includes(row.evidence_grade)), body }
}

export async function resolveEnglish(path: string, query: Query, read: ReadDocument, search?: (n: number) => Promise<ProjectPagePayload>) {
  if (path === '/about') return aboutPage(true)
  if (path === '/projects/compare') return { page: catalogEn[path], body: paragraph('Enable JavaScript to compare projects.') }
  const n = pagination(path, query)
  if (!n) return absent
  if (['/', '/analytics', '/analytics/overview', '/analytics/monthly'].includes(path))
    return { page: catalogEn[path], body: overview(path, await required<OverviewPayload>(read, 'overview')) }
  if (path === '/projects') return directory(query, n, read, search)
  const id = path.split('/').pop()!
  if (!/^[a-zA-Z0-9_-]{1,128}$/.test(id)) return absent
  if (path === '/projects/' + id && id.startsWith('project-')) return project(id, read)
  if (path === '/reports') return reports(undefined, query, read)
  if (path === '/reports/' + id && id.startsWith('macro-report-')) return reports(id, query, read)
  if (path === '/analytics/trends') return trends(undefined, read)
  if (path === '/analytics/trends/' + id && id.startsWith('insight-')) return trends(id, read)
  return research(path, id, query, n, read)
}

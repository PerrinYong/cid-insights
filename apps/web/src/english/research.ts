import type { ReadDocument } from '@/seo/render'
import { chartPageSize, collections, missing, type Query } from '@/seo/pages'
import type { AssociationIndexPayload, ChartIndexPayload, MatrixIndexPayload, ResearchCatalogPayload, ResearchResultPage } from '@/types/serving'
import { catalogEn, label, chartName, page } from './catalog'
import { projectQuery, proportion, snapshot } from '@/projects/research-links'
import { card, esc, grid, link, pager, paragraph, percent, required, section, single } from './html'

const absent = { page: missing, body: '' }

function table(title: string, headers: string[], rows: string[][]) {
  return '<div class="en-table" role="region" aria-label="' + esc(title) + '" tabindex="0"><table><thead><tr>' +
    headers.map(name => '<th scope="col">' + esc(name) + '</th>').join('') +
    '</tr></thead><tbody>' + rows.map(row => '<tr>' + row.map(cell => '<td>' + cell + '</td>').join('') +
      '</tr>').join('') + '</tbody></table></div>'
}

const columns: Record<string, string> = {
  period: 'Period', end_period_id: 'Through', grain: 'Window', metric_id: 'Measure', category: 'Category',
  x: 'First feature', x_value: 'First feature', y: 'Second feature', y_value: 'Second feature',
  total_project_count: 'Projects', analyzed_project_count: 'Analyzed', developer_count: 'Developers',
  observation_ids: 'Observations', window_size: 'Periods', count: 'Count', denominator: 'Sample',
  share: 'Share', row_share: 'Row share', row_denominator: 'Row sample', column_share: 'Column share',
  overall_denominator: 'Full sample', lift: 'Lift', analysis_coverage: 'Coverage', coverage: 'Coverage',
  unknown_count: 'Unknown', direction: 'Direction', evidence_grade: 'Evidence',
  baseline_share: 'Baseline', recent_share: 'Recent', share_change_pp: 'Change (pp)',
  q_value: 'Adjusted q', population_rule: 'Sample rule', multi_value_policy: 'Tag policy', unknown_policy: 'Unknowns',
}
function format(key: string, value: unknown) {
  if (value == null) return '—'
  if (typeof value === 'number') {
    if (key.endsWith('share') || key.endsWith('coverage')) return percent(value)
    if (key === 'q_value') return value.toPrecision(3)
    return Number.isInteger(value) ? String(value) : value.toFixed(2)
  }
  if (Array.isArray(value)) return String(value.length)
  if (typeof value === 'object') return esc((value as Record<string, unknown>).period_id)
  if (key === 'metric_id') return esc(String(value).split('.').map(label).join(' · '))
  return esc(label(String(value)))
}

async function records(path: string, query: Query, read: ReadDocument, doc: string, title: string, count: number, pages: number) {
  const n = query.page === undefined ? 1 : Number(single(query, 'page'))
  if (!Number.isSafeInteger(n) || n < 1 || n > pages) return absent
  const data = await required<ResearchResultPage & { example_names: Record<string, string> }>(
    read, 'research-pages/' + doc + '/' + n,
  )
  if (data.page !== n || data.page_count !== pages || data.collection !== doc.split('/')[1])
    throw new Error('Incomplete research page')
  const matrix = doc.startsWith('matrices/')
  const axes = data.collection.replace(/^chart-dataset-matrix-/, '').split('__')
  const keys = Object.keys(columns).filter(key => data.items.some(row => key in row) &&
    !(matrix && ['row_share', 'row_denominator', 'column_share'].includes(key)))
  const names = new Map(Object.entries(data.example_names))
  const headers = keys.map(k => {
    if (axes.length === 2) {
      if (k === 'x' || k === 'x_value') return label(axes[0])
      if (k === 'y' || k === 'y_value') return label(axes[1])
      if (k === 'row_share') return 'Share within ' + label(axes[0])
      if (k === 'column_share') return 'Share within ' + label(axes[1])
    }
    return columns[k]
  })
  if (matrix) headers.splice(0, 3, 'Projects in both groups')
  if (names.size) headers.push('Examples')
  const links = data.items.map(row => projectQuery(data.collection, row))
  const rows = data.items.map((item, i) => {
    const cells = keys.map(key => format(key, item[key]))
    if (matrix) {
      const x = format('x_value', item.x_value), y = format('y_value', item.y_value)
      const main = proportion(item, 'row'), reverse = proportion(item, 'column')
      cells.splice(0, 3, '<div class="pair"><strong>' + x + ' × ' + y + '</strong>' +
        (main ? '<b>Among ' + x + ' · ' + main + '</b>' : format('count', item.count) + ' projects') +
        (reverse ? '<span>Among ' + y + ' · ' + reverse + '</span>' : '') + '</div>')
    }
    if (names.size) cells.push(((item.example_project_ids || []) as string[])
      .filter(id => names.has(id)).map(id => link('/projects/' + id, names.get(id)!)).join(' · ') || '—')
    const params = links[i]
    if (params) {
      const cite = snapshot(data.collection, item)
      cells[0] += '<div class="row-links">' + link('/projects?' + Object.entries(params).map(([k, v]) =>
        k + '=' + encodeURIComponent(v)).join('&'), 'View all ' + item.count + ' projects in the directory') +
        (cite ? '<button type="button" data-cite="' + esc(JSON.stringify(cite)) + '">Cite this figure</button>' : '') + '</div>'
    }
    return cells
  })
  const info = keys.includes('lift') ? 'Lift above 1 means the pair occurs more often than expected under independence. It cannot establish a cause.' :
    'Coverage measures how often the attribute could be identified. Multiple tags can apply to one project.'
  const hint = names.size ? '<p class="en-table-hint">Scroll right for project examples. Select a name to read its analysis.</p>' : ''
  const body = hint + table(title, headers, rows) + pager(path, query, n, pages)
  return { page: page(title, count + ' records. ' + info, undefined, true), body }
}

export async function research(path: string, id: string, query: Query, n: number, read: ReadDocument) {
  if (path === '/analytics/relationships/associations') {
    const index = await required<AssociationIndexPayload>(read, 'analytics/associations/index')
    return { page: catalogEn[path], body: table(catalogEn[path].title, ['First feature', 'Second feature', 'Projects', 'Combinations'],
      index.pair_summaries.map(r => [esc(label(r.antecedent_dimension)), esc(label(r.consequent_dimension)),
        esc(r.project_count), esc(r.rule_count)])) }
  }
  if (path === '/analytics/relationships' || path === '/analytics/relationships/' + id) {
    const index = await required<MatrixIndexPayload>(read, 'analytics/matrices/index')
    const name = (m: MatrixIndexPayload['matrices'][number]) => label(m.x_dimension) + ' × ' + label(m.y_dimension)
    if (catalogEn[path]) return { page: catalogEn[path], body: grid(index.matrices.map(m =>
      card(path + '/' + m.matrix_id, name(m), m.cell_count + ' pairs across ' + m.sample_size + ' projects.'))) +
      link(path + '/associations', 'Browse feature combinations') }
    const m = index.matrices.find(row => row.matrix_id === id)
    return m ? records(path, query, read, 'matrices/' + id, name(m), m.cell_count, m.page_count) : absent
  }
  if (path === '/analytics/research/charts' || path === '/analytics/research/chart-datasets/' + id) {
    const index = await required<ChartIndexPayload>(read, 'analytics/charts/index')
    if (catalogEn[path]) {
      const last = Math.ceil(index.charts.length / chartPageSize)
      if (n > last) return absent
      const cards = index.charts.slice((n - 1) * chartPageSize, n * chartPageSize).map(row =>
        card('/analytics/research/chart-datasets/' + row.dataset_id, chartName(row.dataset_id), row.row_count + ' records'))
      const stack = index.charts.find(c => c.dataset_id === 'chart-dataset-snapshot-technology')
      const shortcut = stack ? '<nav>' + link('/analytics/research/chart-datasets/' + stack.dataset_id,
        'Explore tech stack data →') + '</nav>' : ''
      return { page: catalogEn[path], body: shortcut + grid(cards) + pager(path, query, n, last) +
        section('Research methods and data', '<nav>' + Object.keys(collections).map(key =>
          link('/analytics/research/' + key, label(key))).join('') + '</nav>') }
    }
    const c = index.charts.find(row => row.dataset_id === id)
    return c ? records(path, query, read, 'chart-datasets/' + id, chartName(id), c.row_count, c.data_page_count) : absent
  }
  if (path === '/analytics/research/' + id && Object.prototype.hasOwnProperty.call(collections, id)) {
    const index = await required<ResearchCatalogPayload>(read, 'research/index')
    const row = index.collections.find(r => r.collection === id)
    if (!row) return absent
    if (row.publication === 'browser_pages') return records(path, query, read, 'research/' + id, label(id), row.total, row.page_count)
    return { page: page(label(id), row.total + ' records. Only aggregate results are public for this collection.', undefined, true),
      body: paragraph('Explore the published series and charts for individual measures.') + link('/analytics/research/charts', 'Browse charts') }
  }
  return absent
}

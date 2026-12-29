import values from '@/taxonomy/values.json'

const facets = {
  target_user: 'user', primary_jtbd: 'jtbd', primary_domain: 'domain', product_form: 'form',
  delivery_mode: 'delivery', capability: 'capability', human_need: 'need', technology: 'technology',
  technical_domain: 'technicalDomain', source_board: 'source', ai_role: 'ai',
  open_source: 'openSource', monetization_status: 'monetization', pricing_model: 'pricing',
} as const

// The detailed projection includes small cells. Keep this in sync with the publication
// policy (checked against config/quality/defaults.json), without fetching another dataset.
export const minimumMatrixCount = 5
const pricing = new Set(['free', 'freemium', 'one_time', 'subscription', 'usage_based', 'open_source', 'donation', 'advertising'])

type Row = Record<string, unknown>
export function snapshot(id: string, row: Row) {
  const { count, denominator, share, category } = row
  if (!id.startsWith('chart-dataset-snapshot-') || !projectQuery(id, row) || typeof category !== 'string' ||
      typeof count !== 'number' || typeof denominator !== 'number' || !Number.isSafeInteger(denominator) ||
      denominator < count || typeof share !== 'number' || !Number.isFinite(share) || share < 0 || share > 1 ||
      Math.abs(share * denominator - count) > 0.000001 * denominator) return
  return { id, category, count, denominator, share, dimension: id.slice('chart-dataset-snapshot-'.length) }
}
export type Snapshot = NonNullable<ReturnType<typeof snapshot>>
export function projectQuery(id: string, row: Row): Record<string, string> | undefined {
  const count = row.count
  if (typeof count !== 'number' || !Number.isSafeInteger(count) || count <= 0 ||
      row.suppressed || row.eligible_for_insight === false || 'period' in row || 'grain' in row) return
  const snapshot = /^chart-dataset-snapshot-([a-z_]+)$/.exec(id)
  const matrix = /^(chart-dataset-matrix-)?([a-z_]+)__([a-z_]+)$/.exec(id)
  const terms: [string, unknown][] = []
  if (snapshot && !snapshot[1].includes('__')) terms.push([snapshot[1], row.category])
  else if (matrix && count >= minimumMatrixCount && matrix[2] !== matrix[3]) {
    terms.push([matrix[2], row[matrix[1] ? 'x' : 'x_value']], [matrix[3], row[matrix[1] ? 'y' : 'y_value']])
  } else return
  const query: Record<string, string> = { analysis: 'approved' }
  for (const [dimension, value] of terms) {
    if (!Object.hasOwn(facets, dimension) || typeof value !== 'string' || value === 'unknown') return
    const key = dimension as keyof typeof facets
    if (!Object.hasOwn(values[key], value) || (key === 'pricing_model' && !pricing.has(value))) return
    query[facets[key]] = value
  }
  return query
}

export function proportion(row: Row, axis: 'row' | 'column') {
  const count = row.count
  const total = row[axis + '_denominator']
  const share = row[axis + '_share']
  if (typeof count !== 'number' || !Number.isSafeInteger(count) || count < 0 ||
      typeof total !== 'number' || !Number.isSafeInteger(total) || total <= 0 || count > total ||
      typeof share !== 'number' || !Number.isFinite(share) || share < 0 || share > 1) return
  return count + ' / ' + total + ' (' + (share * 100).toFixed(1) + '%)'
}

export const localTasks = [
  { task: 'convert_files', zh: '文件转换', en: 'File conversion' },
  { task: 'automate_workflow', zh: '工作流自动化', en: 'Workflow automation' },
].map(item => ({
  ...item,
  links: [
    { form: '', zh: '全部', en: 'All' },
    { form: 'web', zh: '提供网页端', en: 'Web' },
    { form: 'desktop', zh: '提供桌面端', en: 'Desktop' },
  ].map(option => ({
    ...option,
    path: '/projects?analysis=approved&delivery=local_first&jtbd=' + item.task + (option.form ? '&form=' + option.form : ''),
  })),
}))

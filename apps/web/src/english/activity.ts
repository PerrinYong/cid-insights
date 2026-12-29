// The weekly plot, tooltip and table share the same release fields.
const columns: Record<string, string> = {
  period: 'Week', period_status: 'Week status',
  total_project_count: 'New listings', analyzed_project_count: 'Analyzed',
  analysis_coverage: 'Analysis coverage', developer_count: 'Developers',
  repeat_developer_count: 'Returning developers', repeat_developer_share: 'Returning developer share',
  source_board_project_counts: 'Listings by directory section',
}
const boards: Record<string, string> = { general: 'General', developer: 'Developer', game: 'Games' }
const percent = new Intl.NumberFormat('en', { style: 'percent', maximumFractionDigits: 1 })

export function activityLabel(key: string) {
  return columns[key] ?? key.replaceAll('_', ' ')
}

export function activityValue(key: string, value: unknown) {
  if (value == null) return '—'
  if (key === 'period_status') {
    if (value === 'closed') return 'Complete'
    if (value === 'partial') return 'Incomplete'
    if (value === 'undated') return 'Unknown date'
  }
  if (key === 'source_board_project_counts' && typeof value === 'object')
    return Object.entries(value).map(([id, n]) => (boards[id] ?? id) + ' ' + n).join(', ') || '—'
  if (typeof value === 'number')
    return key === 'analysis_coverage' || key === 'repeat_developer_share' ? percent.format(value) : value.toLocaleString('en')
  return String(value)
}

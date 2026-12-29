import { loadChartDatasetPage, loadCurrentVersion, loadResearchPage } from '@/data/serving-client'
import type { ServingProject } from '@/types/serving'
import { projectQuery } from './research-links'

export interface Comparison {
  comparison_id: string; metric_id: string; comparable: boolean; share_change_pp: number
  baseline_count: number; baseline_denominator: number; baseline_share: number; baseline_period_ids: string[]
  recent_count: number; recent_denominator: number; recent_share: number; recent_period_ids: string[]
  limitations: string[]
}
export type Side = 'baseline' | 'recent'
export function metric(row: Comparison) {
  const [grain, dimension, category] = row.metric_id.split('.')
  return { grain, dimension, category }
}
async function pages(key: string) {
  const version = await loadCurrentVersion()
  const read = key === 'comparisons' ? loadResearchPage : loadChartDatasetPage
  const result = []
  for (let n = 1; ; n++) {
    const page = await read(key, n)
    if (page.data_version !== version.data_version || page.collection !== key || page.page !== n ||
        !Number.isSafeInteger(page.page_count) || page.page_count < n) throw new Error('Invalid comparison data')
    result.push(...page.items)
    if (page.page_count === n) return result
  }
}
let pending: Promise<Comparison[]> | undefined
export function comparisons() {
  return pending ??= readComparisons().catch(error => { pending = undefined; throw error })
}
async function readComparisons() {
  const rows = await pages('comparisons')
  return (rows as unknown as Comparison[]).filter(r =>
    /^(calendar_month|iso_week)\.[a-z_]+\.[^.]+\.share$/.test(r.metric_id) &&
    r.baseline_period_ids?.length && r.recent_period_ids?.length)
}

export function periodQuery(row: Comparison, side: Side) {
  const { dimension, category } = metric(row)
  if (!/^[a-z_]+$/.test(category) || !/^comparison-[a-z0-9_-]+$/.test(row.comparison_id)) return
  const query = projectQuery('chart-dataset-snapshot-' + dimension, { category, count: row[`${side}_count`] })
  if (query) return { ...query, window: side + ':' + row.comparison_id }
}

// Static preview only. Production resolves cohort membership inside the release index.
export async function periodRows(window: string, projects: ServingProject[]) {
  const [side, id] = window.split(':')
  const row = (await comparisons()).find(item => item.comparison_id === id)
  if (!row || (side !== 'baseline' && side !== 'recent') || !periodQuery(row, side)) throw new Error('Unknown window')
  const { grain, dimension, category } = metric(row)
  const fields: Record<string, keyof ServingProject> = {
    primary_domain: 'primary_domain', primary_jtbd: 'primary_jtbd', target_user: 'user_tags',
    human_need: 'human_need_tags', product_form: 'product_forms', delivery_mode: 'delivery_modes',
    technology: 'technology_tags', technical_domain: 'technical_domain_tags', ai_role: 'ai_role',
    capability: 'capability_tags', source_board: 'source_boards', pricing_model: 'pricing_models',
    open_source: 'open_source', monetization_status: 'monetization_status',
  }
  const periods = row[`${side}_period_ids`]
  const activity = await pages('chart-dataset-' + grain + '-source-activity')
  const ids = new Set(activity.filter(r => r.period_status === 'closed' && periods.includes(String(r.period)))
    .flatMap(r => r.project_ids as string[]))
  const base = projects.filter(p => p.analysis_status === 'approved' && ids.has(p.project_id))
  const results = base.filter(p => {
    const raw = p[fields[dimension]]
    return Array.isArray(raw) ? raw.includes(category) : raw === category
  })
  if (base.length !== row[`${side}_denominator`] || results.length !== row[`${side}_count`]) throw new Error('Mixed period')
  return base
}

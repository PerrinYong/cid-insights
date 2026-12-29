import { labelDimensionValue } from '@/taxonomy/labels'
import { mentionFilter } from './mention'
import type { ServingProject } from '@/data/serving'

export type AnalysisFilter = 'all' | 'approved' | 'stale' | 'not_analyzed'
export type ProjectSort =
  | 'collected_desc'
  | 'collected_asc'
  | 'name_asc'
  | 'name_desc'

export interface ProjectFilters {
  left?: string
  right?: string
  group?: string
  window?: string
  match?: 'mention'
  search: string
  analysis: AnalysisFilter
  domain: string
  user: string
  jtbd: string
  productForm: string
  aiRole: string
  status: string
  sourceBoard: string
  deliveryMode: string
  capability: string
  technology: string
  humanNeed: string
  technicalDomain: string
  pricingModel: string
  monetizationStatus: string
  openSource: string
}

export function searchableProjectText(project: ServingProject): string {
  const words = [project.project_name, project.developer_name, project.one_sentence, ...project.usage_contexts]
  function include(dimension: string, values: (string | null | undefined)[]) {
    for (const value of values) {
      if (!value) continue
      words.push(value, labelDimensionValue(dimension, value))
    }
  }
  include('primary_domain', [project.primary_domain])
  include('primary_jtbd', [project.primary_jtbd])
  include('target_user', project.user_tags)
  include('product_form', project.product_forms)
  include('capability', project.capability_tags)
  include('delivery_mode', project.delivery_modes)
  include('technology', project.technology_tags)
  include('human_need', project.human_need_tags ?? [])
  include('technical_domain', project.technical_domain_tags ?? [])
  include('technical_layer', project.technical_layer_tags ?? [])
  include('pricing_model', project.pricing_models ?? [])
  include('monetization_status', [project.monetization_status])
  include('open_source', [project.open_source])
  include('ai_role', [project.ai_role])
  include('status', [project.status])
  include('source_board', project.source_boards)
  return words
    .join(' ')
    .toLocaleLowerCase('zh-CN')
}

export function filterProjects(
  projects: ServingProject[],
  filters: ProjectFilters,
  searchText = searchableProjectText,
): ServingProject[] {
  const normalizedSearch = filters.search.trim().toLocaleLowerCase('zh-CN')
  const mentions = filters.match === 'mention' ? mentionFilter(filters.search) : undefined
  return projects.filter((project) => {
    return (
      (filters.analysis === 'all' || project.analysis_status === filters.analysis) &&
      (!normalizedSearch || (mentions ? mentions(project) : searchText(project).includes(normalizedSearch))) &&
      (!filters.domain || project.primary_domain === filters.domain) &&
      (!filters.user || project.user_tags.includes(filters.user)) &&
      (!filters.jtbd || project.primary_jtbd === filters.jtbd) &&
      (!filters.productForm || project.product_forms.includes(filters.productForm)) &&
      (!filters.aiRole || project.ai_role === filters.aiRole) &&
      (!filters.status || project.status === filters.status) &&
      (!filters.sourceBoard || project.source_boards.includes(filters.sourceBoard)) &&
      (!filters.deliveryMode || project.delivery_modes.includes(filters.deliveryMode)) &&
      (!filters.capability || project.capability_tags.includes(filters.capability)) &&
      (!filters.technology || project.technology_tags.includes(filters.technology)) &&
      (!filters.humanNeed || (project.human_need_tags ?? []).includes(filters.humanNeed)) &&
      (!filters.technicalDomain || (project.technical_domain_tags ?? []).includes(filters.technicalDomain)) &&
      (!filters.pricingModel || (project.pricing_models ?? []).includes(filters.pricingModel)) &&
      (!filters.monetizationStatus || project.monetization_status === filters.monetizationStatus) &&
      (!filters.openSource || project.open_source === filters.openSource)
    )
  })
}

export function matchingUsageContexts(
  project: ServingProject,
  search: string,
): string[] {
  const normalizedSearch = search.trim().toLocaleLowerCase('zh-CN')
  if (!normalizedSearch) return []
  return project.usage_contexts
    .filter((context) =>
      context.toLocaleLowerCase('zh-CN').includes(normalizedSearch),
    )
    .slice(0, 2)
}

function compareProjectName(left: ServingProject, right: ServingProject): number {
  return (
    left.project_name.localeCompare(right.project_name, 'zh-CN') ||
    left.project_id.localeCompare(right.project_id)
  )
}

function compareCollectionDate(
  left: ServingProject,
  right: ServingProject,
  direction: 'asc' | 'desc',
): number {
  if (!left.collected_on && !right.collected_on) return compareProjectName(left, right)
  if (!left.collected_on) return 1
  if (!right.collected_on) return -1

  const dateComparison = left.collected_on.localeCompare(right.collected_on)
  if (dateComparison !== 0) {
    return direction === 'asc' ? dateComparison : -dateComparison
  }
  return compareProjectName(left, right)
}

export function sortProjects(
  projects: ServingProject[],
  sort: ProjectSort,
): ServingProject[] {
  return [...projects].sort((left, right) => {
    if (sort === 'name_asc') return compareProjectName(left, right)
    if (sort === 'name_desc') return -compareProjectName(left, right)
    return compareCollectionDate(
      left,
      right,
      sort === 'collected_asc' ? 'asc' : 'desc',
    )
  })
}

export function availableProjectValues(
  projects: ServingProject[],
  selectValues: (project: ServingProject) => Array<string | null | undefined>,
): string[] {
  return [
    ...new Set(
      projects
        .flatMap(selectValues)
        .filter((value): value is string => Boolean(value)),
    ),
  ].sort((left, right) => left.localeCompare(right, 'zh-CN'))
}

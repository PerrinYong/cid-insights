import type { ServingProject } from '@/data/serving'

export type AnalysisFilter = 'all' | 'approved' | 'stale' | 'not_analyzed'
export type ProjectSort =
  | 'collected_desc'
  | 'collected_asc'
  | 'name_asc'
  | 'name_desc'

export interface ProjectFilters {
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

function searchableProjectText(project: ServingProject): string {
  return [
    project.project_name,
    project.developer_name,
    project.one_sentence,
    project.primary_domain,
    project.primary_jtbd,
    ...project.user_tags,
    ...project.usage_contexts,
    ...project.product_forms,
    ...project.capability_tags,
    ...project.delivery_modes,
    ...project.technology_tags,
    ...(project.human_need_tags ?? []),
    ...(project.technical_domain_tags ?? []),
    ...(project.technical_layer_tags ?? []),
    ...(project.pricing_models ?? []),
    project.monetization_status,
    project.open_source,
  ]
    .filter(Boolean)
    .join(' ')
    .toLocaleLowerCase('zh-CN')
}

export function filterProjects(
  projects: ServingProject[],
  filters: ProjectFilters,
): ServingProject[] {
  const normalizedSearch = filters.search.trim().toLocaleLowerCase('zh-CN')
  return projects.filter((project) => {
    return (
      (filters.analysis === 'all' || project.analysis_status === filters.analysis) &&
      (!normalizedSearch || searchableProjectText(project).includes(normalizedSearch)) &&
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

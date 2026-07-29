import type { OverviewMetric, ProjectSummary } from '@/types/presentation'

export interface ServingMeta {
  generated_at: string
  source_snapshot_id: string
  source_revision: string
  data_version: string
  taxonomy_version: string
  quality_policy_version: string
  sample_size: number
  analyzed_sample_size: number
  limitations: string[]
}

export interface CountMetric {
  metric_id: string
  label: string
  value: number
  numerator: number
  denominator?: number | null
  unit: 'count' | 'ratio' | 'days'
}

export interface DistributionItem {
  value: string
  label: string
  count: number
  share: number
}

export interface Distribution {
  dimension: string
  sample_size: number
  items: DistributionItem[]
}

export interface MonthlyCollectionPoint {
  month: string
  count: number
}

export interface ServingProject {
  project_id: string
  project_name: string
  developer_name: string
  primary_url: string
  status: 'active' | 'developing' | 'closed' | 'unknown'
  collected_on?: string | null
  source_boards: string[]
  one_sentence: string
  why_it_matters?: string | null
  analysis_status: 'approved' | 'stale' | 'not_analyzed'
  primary_domain?: string | null
  primary_jtbd?: string | null
  user_tags: string[]
  usage_contexts: string[]
  product_forms: string[]
  ai_role?: string | null
  delivery_modes: string[]
  technology_tags: string[]
  evidence_coverage?: number | null
  capability_tags: string[]
  key_takeaways: string[]
  evidence_count: number
  inference_count: number
}

export interface OverviewPayload {
  schema_version: '1.0'
  meta: ServingMeta
  metrics: CountMetric[]
  latest_projects: ServingProject[]
  highlighted_analyses: ServingProject[]
  distributions: Distribution[]
  monthly_collection: MonthlyCollectionPoint[]
}

export interface ProjectIndexPayload {
  schema_version: '1.0'
  meta: ServingMeta
  projects: ServingProject[]
}

export interface ProjectObservationReport {
  report_id: string
  report_type: 'recent_analysis_digest'
  title: string
  summary: string
  selection_note: string
  period_start?: string | null
  period_end?: string | null
  project_count: number
  claim_count: number
  supported_claim_count: number
  evidence_coverage: number
  domain_distribution: Distribution
  ai_role_distribution: Distribution
  projects: ServingProject[]
  limitations: string[]
}

export interface ReportsPayload {
  schema_version: '1.0'
  meta: ServingMeta
  minimum_projects_per_report: number
  reports: ProjectObservationReport[]
}

export interface AnalysisHealthMetric {
  metric_id: string
  label: string
  value: number
  unit: 'count' | 'ratio' | 'seconds'
  numerator?: number | null
  denominator?: number | null
}

export interface AnalysisRunRecord {
  project_id: string
  project_name: string
  completed_at: string
  duration_seconds: number
  source_count: number
  claim_count: number
  evidence_count: number
  evidence_coverage: number
  model: string
  prompt_version: string
  total_tokens: number | null
  cost_usd: number | null
  usage_status: 'reported' | 'estimated' | 'partial' | 'unavailable'
  review_status:
    | 'not_reviewed'
    | 'reviewed_corrected'
    | 'reviewed_unchanged'
    | 'reviewed_unknown'
    | 'metadata_corrected'
}

export interface AnalysisHealthPayload {
  schema_version: '1.0'
  meta: ServingMeta
  metrics: AnalysisHealthMetric[]
  distributions: Distribution[]
  recent_runs: AnalysisRunRecord[]
  limitations: string[]
}

export interface LinkHealthEventSummary {
  event_id: string
  kind: 'confirmed_unreachable' | 'recovered' | 'unsafe_url'
  project_id: string
  project_name: string
  url: string
  occurred_at: string
  current_status: 'healthy' | 'restricted' | 'unreachable' | 'unsafe'
  consecutive_failures: number
}

export interface DataHealthPayload {
  schema_version: '1.0'
  meta: ServingMeta
  link_health_snapshot_id?: string | null
  metrics: AnalysisHealthMetric[]
  recent_link_events: LinkHealthEventSummary[]
  limitations: string[]
}

export interface EvidenceItem {
  evidence_id: string
  source_type: string
  source_url: string
  accessed_at: string
  supports: string[]
  excerpt: string
  strength: string
}

export interface ProjectAnalysis {
  schema_version: '2.0'
  analysis_id: string
  analyzed_at: string
  identity: {
    project_name: string
    developer_name: string
    primary_url?: string | null
    repository_url?: string | null
  }
  editorial: {
    one_sentence: string
    short_summary: string
    why_it_matters: string
    key_takeaways: string[]
  }
  problem_model: {
    target_users: string[]
    usage_contexts: string[]
    jobs_to_be_done: string[]
    pain_points: string[]
    existing_alternatives: string[]
  }
  product_model: {
    product_forms: string[]
    platforms: string[]
    core_capabilities: string[]
    workflow: string[]
    ai_role: string
    delivery_mode: string[]
    privacy_characteristics: string[]
  }
  differentiation: {
    distinctive_points: string[]
    tradeoffs: string[]
    limitations: string[]
    comparable_projects: string[]
  }
  business_and_technology: {
    open_source: string
    pricing_model: string[]
    technology_facts: Array<{
      name: string
      category: string
      evidence_ids: string[]
    }>
  }
  taxonomy: {
    primary_domain: string
    secondary_domains: string[]
    primary_jtbd: string
    capability_tags: string[]
    user_tags: string[]
    technology_tags: string[]
  }
  claims: Array<{
    claim_id: string
    kind: string
    statement: string
    evidence_ids: string[]
    confidence: number
  }>
  quality: {
    analysis_confidence: number
    evidence_coverage: number
    unknown_fields: string[]
    review_required: boolean
    review_reasons: string[]
  }
}

export interface SourceRecord {
  source_record_id: string
  source_revision: string
  source_path: string
  line_start: number
  collected_on?: string | null
  project_description: string
  raw_markdown: string
}

export interface ProjectDetailPayload {
  schema_version: '1.0'
  meta: ServingMeta
  project: {
    project_id: string
    project_name: string
    developer_name: string
    primary_url: string
    status: ServingProject['status']
    first_collected_on?: string | null
    last_collected_on?: string | null
    source_boards: string[]
    source_records: SourceRecord[]
    latest_analysis?: ProjectAnalysis | null
    evidence?: {
      project_id: string
      evidence: EvidenceItem[]
    } | null
  }
  similar_projects: SimilarProject[]
}

export interface SimilarProject {
  project_id: string
  similar_project_id: string
  score: number
  shared_signals: string[]
}

export interface CrossTabCell {
  x_value: string
  y_value: string
  count: number
  share_of_x: number
  eligible_for_insight: boolean
  project_ids: string[]
}

export interface CrossTabulation {
  matrix_id: string
  x_dimension: string
  y_dimension: string
  sample_size: number
  eligible_cell_count: number
  suppressed_cell_count: number
  cells: CrossTabCell[]
}

export interface InsightCandidate {
  insight_id: string
  insight_type: 'share_change'
  dimension: string
  value: string
  direction: 'increasing' | 'decreasing'
  recent_start: string
  recent_end: string
  comparison_start: string
  comparison_end: string
  metrics: {
    recent_count: number
    previous_count: number
    recent_sample_size: number
    previous_sample_size: number
    recent_share: number
    previous_share: number
    absolute_change: number
    share_change: number
  }
  strength: 'weak' | 'moderate'
  representative_project_ids: string[]
  limitations: string[]
}

export interface TrendWindowCoverage {
  window: 'recent' | 'comparison'
  start: string
  end: string
  total_project_count: number
  analyzed_project_count: number
  analysis_coverage: number
  minimum_project_count_met: boolean
  minimum_analysis_coverage_met: boolean
  eligible_for_comparison: boolean
}

export interface AnalyticsPayload {
  schema_version: '1.0'
  meta: ServingMeta
  guardrails: {
    minimum_projects_per_cell: number
    minimum_periods_for_line_chart: number
    recent_window_days: number
    comparison_window_days: number
    minimum_projects_per_period: number
    minimum_analysis_coverage_per_period: number
  }
  trend_windows: TrendWindowCoverage[]
  matrices: CrossTabulation[]
  association_rules: Array<{
    antecedent_dimension: string
    antecedent_value: string
    consequent_dimension: string
    consequent_value: string
    support_count: number
    support: number
    confidence: number
    lift: number
    project_ids: string[]
  }>
  similar_projects: SimilarProject[]
  insight_candidates: InsightCandidate[]
}

interface CurrentServingVersion {
  data_version: string
  manifest_path: string
}

const dataRoot = `${import.meta.env.BASE_URL}data`
let currentVersionPromise: Promise<CurrentServingVersion> | undefined
let overviewPromise: Promise<OverviewPayload> | undefined
let projectsPromise: Promise<ProjectIndexPayload> | undefined
let analyticsPromise: Promise<AnalyticsPayload> | undefined
let reportsPromise: Promise<ReportsPayload> | undefined
let analysisHealthPromise: Promise<AnalysisHealthPayload> | undefined
let dataHealthPromise: Promise<DataHealthPayload> | undefined

async function fetchJson<T>(url: string): Promise<T> {
  const response = await fetch(url)
  if (!response.ok) {
    throw new Error(`数据请求失败（${response.status}）：${url}`)
  }
  return (await response.json()) as T
}

async function loadCurrentVersion(): Promise<CurrentServingVersion> {
  currentVersionPromise ??= fetchJson<CurrentServingVersion>(`${dataRoot}/current.json`)
  return currentVersionPromise
}

async function versionedDataUrl(relativePath: string): Promise<string> {
  const currentVersion = await loadCurrentVersion()
  return `${dataRoot}/${currentVersion.data_version}/${relativePath}`
}

export async function loadOverview(): Promise<OverviewPayload> {
  overviewPromise ??= versionedDataUrl('overview.json').then((url) =>
    fetchJson<OverviewPayload>(url),
  )
  return overviewPromise
}

export async function loadProjects(): Promise<ProjectIndexPayload> {
  projectsPromise ??= versionedDataUrl('projects.json').then((url) =>
    fetchJson<ProjectIndexPayload>(url),
  )
  return projectsPromise
}

export async function loadAnalytics(): Promise<AnalyticsPayload> {
  analyticsPromise ??= versionedDataUrl('analytics.json').then((url) =>
    fetchJson<AnalyticsPayload>(url),
  )
  return analyticsPromise
}

export async function loadReports(): Promise<ReportsPayload> {
  reportsPromise ??= versionedDataUrl('reports.json').then((url) =>
    fetchJson<ReportsPayload>(url),
  )
  return reportsPromise
}

export async function loadAnalysisHealth(): Promise<AnalysisHealthPayload> {
  analysisHealthPromise ??= versionedDataUrl('analysis-health.json').then((url) =>
    fetchJson<AnalysisHealthPayload>(url),
  )
  return analysisHealthPromise
}

export async function loadDataHealth(): Promise<DataHealthPayload> {
  dataHealthPromise ??= versionedDataUrl('data-health.json').then((url) =>
    fetchJson<DataHealthPayload>(url),
  )
  return dataHealthPromise
}

export async function loadProject(projectId: string): Promise<ProjectDetailPayload> {
  const url = await versionedDataUrl(`projects/${encodeURIComponent(projectId)}.json`)
  return fetchJson<ProjectDetailPayload>(url)
}

const domainLabels: Record<string, string> = {
  ai_tools: 'AI 工具',
  content_creation: '内容创作',
  developer_tools: '开发工具',
  education: '教育学习',
  productivity: '效率工具',
  media_processing: '媒体处理',
  life_services: '生活服务',
  social_entertainment: '社交娱乐',
  game_tools: '游戏工具',
  marketing_growth: '营销增长',
  other: '其他',
  unknown: '待判断',
}

const productFormLabels: Record<string, string> = {
  web: 'Web',
  desktop: '桌面端',
  mobile: '移动端',
  browser_extension: '浏览器扩展',
  plugin: '插件',
  cli: 'CLI',
  api: 'API',
  library: '代码库',
  unknown: '待判断',
}

const statusLabels: Record<ServingProject['status'], string> = {
  active: '已上线',
  developing: '开发中',
  closed: '已关闭',
  unknown: '状态未知',
}

const aiRoleLabels: Record<string, string> = {
  none: '无',
  assistive: '辅助',
  core: '核心',
  agentic: 'Agentic',
  unknown: '待判断',
}

const capabilityLabels: Record<string, string> = {
  speech_to_text: '语音转文字',
  ai_rewrite: 'AI 改写',
  cross_app_input: '跨应用输入',
  translation: '翻译',
  voice_qa: '语音问答',
  generation: '生成',
  search: '搜索',
  filtering: '筛选',
  editing: '编辑',
  conversion: '转换',
  compression: '压缩',
  extraction: '提取',
  aggregation: '聚合',
  synchronization: '同步',
  backup: '备份',
  automation: '自动化',
  monitoring: '监控',
  analysis: '分析',
  structured_research: '结构化研究',
  evidence_linking: '证据关联',
  visualization: '可视化',
  collaboration: '协作',
  publishing: '发布',
  deployment: '部署',
  debugging: '调试',
  privacy_protection: '隐私保护',
  other: '其他',
  unknown: '待判断',
}

const technologyLabels: Record<string, string> = {
  javascript: 'JavaScript',
  typescript: 'TypeScript',
  python: 'Python',
  rust: 'Rust',
  go: 'Go',
  java: 'Java',
  kotlin: 'Kotlin',
  swift: 'Swift',
  vue: 'Vue',
  react: 'React',
  svelte: 'Svelte',
  nextjs: 'Next.js',
  nuxt: 'Nuxt',
  nodejs: 'Node.js',
  django: 'Django',
  fastapi: 'FastAPI',
  tauri: 'Tauri',
  electron: 'Electron',
  flutter: 'Flutter',
  react_native: 'React Native',
  sqlite: 'SQLite',
  postgresql: 'PostgreSQL',
  mysql: 'MySQL',
  redis: 'Redis',
  docker: 'Docker',
  webassembly: 'WebAssembly',
  ocr: 'OCR',
  ffmpeg: 'FFmpeg',
  unknown: '待判断',
}

const dimensionLabels: Record<string, Record<string, string>> = {
  primary_domain: domainLabels,
  product_form: productFormLabels,
  ai_role: aiRoleLabels,
  status: statusLabels,
  source_board: {
    general: '普通用户版',
    developer: '程序员版',
    game: '游戏版',
    archive: '历史归档',
  },
  target_user: {
    general_users: '普通用户',
    developers: '开发者',
    content_creators: '内容创作者',
    students: '学生',
    designers: '设计师',
    merchants: '商家',
    marketers: '营销人员',
    small_teams: '小团队',
    unknown: '待判断',
  },
  primary_jtbd: {
    voice_input_and_rewrite: '语音输入与改写',
    generate_content: '生成内容',
    edit_content: '编辑内容',
    search_information: '搜索信息',
    compare_projects: '比较项目',
    organize_knowledge: '组织知识',
    manage_tasks: '管理任务',
    automate_workflow: '自动化工作流',
    convert_files: '转换文件',
    process_media: '处理媒体',
    analyze_data: '分析数据',
    build_software: '构建软件',
    debug_software: '调试软件',
    deploy_software: '部署软件',
    monitor_systems: '监控系统',
    learn_skill: '学习技能',
    collaborate: '协作',
    communicate: '沟通',
    market_product: '推广产品',
    manage_business: '经营业务',
    entertain: '娱乐',
    other: '其他',
    unknown: '待判断',
  },
  delivery_mode: {
    cloud: '云端',
    local_first: '本地优先',
    offline: '离线',
    self_hosted: '自托管',
    hybrid: '混合',
    unknown: '待判断',
  },
  capability: capabilityLabels,
  technology: technologyLabels,
}

const dimensionNameLabels: Record<string, string> = {
  primary_domain: '主领域',
  product_form: '产品形态',
  ai_role: 'AI 角色',
  status: '项目状态',
  source_board: '来源板面',
  target_user: '目标用户',
  primary_jtbd: '用户任务',
  delivery_mode: '交付方式',
  capability: '核心能力',
  technology: '明确技术',
}

export function labelDimension(dimension: string): string {
  return dimensionNameLabels[dimension] ?? dimension
}

export function labelDimensionValue(dimension: string, value: string): string {
  return dimensionLabels[dimension]?.[value] ?? value
}

export function toProjectSummary(project: ServingProject): ProjectSummary {
  return {
    id: project.project_id,
    name: project.project_name,
    summary: project.one_sentence,
    whyItMatters: project.why_it_matters ?? '该项目尚未完成证据约束的 Agent 分析。',
    domain: project.primary_domain
      ? (domainLabels[project.primary_domain] ?? project.primary_domain)
      : '待分析',
    form: project.product_forms[0]
      ? (productFormLabels[project.product_forms[0]] ?? project.product_forms[0])
      : '待分析',
    aiRole: project.ai_role ? (aiRoleLabels[project.ai_role] ?? project.ai_role) : '待分析',
    status: statusLabels[project.status],
    analysisState:
      project.analysis_status === 'approved'
        ? 'verified'
        : project.analysis_status === 'stale'
          ? 'review'
          : 'pending',
    collectedOn: project.collected_on ?? '未知',
    mechanisms: project.capability_tags.slice(0, 4),
    takeaways: project.key_takeaways,
    evidenceCount: project.evidence_count,
    inferenceCount: project.inference_count,
  }
}

export function toOverviewMetric(metric: CountMetric): OverviewMetric {
  const isRatio = metric.unit === 'ratio'
  return {
    label: metric.label,
    value: isRatio
      ? new Intl.NumberFormat('zh-CN', {
          style: 'percent',
          maximumFractionDigits: 1,
        }).format(metric.value)
      : new Intl.NumberFormat('zh-CN').format(metric.value),
    context:
      metric.denominator != null
        ? `${new Intl.NumberFormat('zh-CN').format(metric.numerator)} / ${new Intl.NumberFormat('zh-CN').format(metric.denominator)}`
        : '确定性程序计算',
    tone:
      metric.metric_id.includes('coverage')
        ? metric.value < 0.75
          ? 'gold'
          : 'blue'
        : 'ink',
  }
}

export function formatGeneratedAt(value: string): string {
  return new Intl.DateTimeFormat('zh-CN', {
    dateStyle: 'medium',
    timeStyle: 'short',
    timeZone: 'Asia/Shanghai',
  }).format(new Date(value))
}

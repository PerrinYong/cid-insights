import type { OverviewMetric, ProjectSummary } from '@/types/presentation'
import { labelDimensionValue } from '@/taxonomy/labels'
import { getAdminToken } from '@/data/admin-auth'

export interface ServingMeta {
  generated_at: string
  source_snapshot_generated_at?: string | null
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

export interface PrimaryLinkHealth {
  status:
    | 'not_checked'
    | 'reachable'
    | 'restricted'
    | 'pending_recheck'
    | 'confirmed_unreachable'
    | 'unsafe'
  checked_at?: string | null
  status_code?: number | null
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
  human_need_tags?: string[]
  technical_domain_tags?: string[]
  technical_layer_tags?: string[]
  technology_tags: string[]
  pricing_models?: string[]
  monetization_status?: string | null
  open_source?: string | null
  evidence_coverage?: number | null
  capability_tags: string[]
  key_takeaways: string[]
  evidence_count: number
  inference_count: number
  analysis_agent?: string | null
  analysis_model?: string | null
  analysis_prompt_version?: string | null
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
  snapshot_evidence_count?: number | null
  evidence_coverage: number
  model: string
  reasoning_effort?: string | null
  service_tier?: string | null
  prompt_version: string
  attempt_history_available?: boolean
  attempt_count?: number
  failed_attempt_count?: number
  interrupted_attempt_count?: number
  retry_authorization_count?: number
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
  schema_version: '1.0' | '1.1' | '1.2' | '1.3'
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
  schema_version: '1.0' | '1.1'
  meta: ServingMeta
  link_health_snapshot_id?: string | null
  metrics: AnalysisHealthMetric[]
  project_links: Array<{
    project_id: string
    status: PrimaryLinkHealth['status']
    checked_at: string
  }>
  recent_link_events: LinkHealthEventSummary[]
  unstructured_source_entries?: Array<{
    issue_id: string
    source_id: string
    source_path: string
    line_number: number
    severity: 'info' | 'warning' | 'error'
    code: string
    message: string
    raw_markdown: string
    raw_markdown_truncated?: boolean
  }>
  unstructured_source_entries_truncated?: boolean
  limitations: string[]
}

export interface ServingVersionSnapshot {
  data_version: string
  generated_at: string
  source_snapshot_generated_at?: string | null
  source_revision: string
  taxonomy_version: string
  quality_policy_version: string
  project_count: number
  analyzed_project_count: number
  analysis_coverage: number
  claim_count: number
  evidence_count: number
  claim_evidence_coverage: number
  evidence_snapshot_coverage?: number | null
  human_review_rate: number
  link_check_coverage: number
}

export interface VersionHistoryPayload {
  schema_version: '1.0' | '1.1'
  current_data_version: string
  versions: ServingVersionSnapshot[]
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
  schema_version: '2.0' | '2.1' | '2.2'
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
    technology_inferences: Array<{
      name: string
      category: string
      confidence: {
        value: number
        rationale: string
      }
      evidence_ids: string[]
    }>
    business_perspective?: {
      value_proposition: string
      real_world_problem?: string | null
      demand_origins?: string[]
      adoption_drivers: string[]
      retention_mechanisms: string[]
      distribution_channels: string[]
      business_risks: string[]
    } | null
    commercial_model?: {
      monetization_status: string
      revenue_logic: string[]
      pricing_strategy: string[]
      cost_drivers: string[]
      scalability_constraints: string[]
    } | null
    technical_implementation?: {
      architecture_summary: string
      technical_problem?: string | null
      system_components: string[]
      data_and_storage: string[]
      ai_implementation: string[]
      deployment_and_infrastructure: string[]
      integrations: string[]
      implementation_constraints: string[]
    } | null
  }
  taxonomy: {
    primary_domain: string
    secondary_domains: string[]
    primary_jtbd: string
    capability_tags: string[]
    user_tags: string[]
    human_need_tags?: string[]
    technical_domain_tags?: string[]
    technical_layer_tags?: string[]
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
    primary_link_health: PrimaryLinkHealth
    first_collected_on?: string | null
    last_collected_on?: string | null
    source_boards: string[]
    source_records: SourceRecord[]
    analysis_status: ServingProject['analysis_status']
    latest_analysis?: ProjectAnalysis | null
    evidence?: {
      project_id: string
      evidence: EvidenceItem[]
    } | null
    analysis_run?: {
      schema_version: '1.0' | '1.1' | '1.2'
      job_id: string
      project_id: string
      source_fingerprint: string
      agent: 'codex' | 'chatgpt'
      model: string
      reasoning_effort?:
        | 'none'
        | 'minimal'
        | 'low'
        | 'medium'
        | 'high'
        | 'xhigh'
        | 'max'
        | 'ultra'
        | null
      service_tier?: 'standard' | 'fast' | null
      prompt_version: string
      analysis_schema_version: string
      taxonomy_version: string
      started_at: string
      completed_at: string
      status: 'success' | 'needs_review' | 'failed'
    } | null
  }
  similar_projects: SimilarProject[]
}

export interface SimilarProject {
  project_id: string
  similar_project_id: string
  similar_project_name?: string
  score: number
  shared_signals: string[]
}

export interface CrossTabCell {
  x_value: string
  y_value: string
  count: number
  share_of_x: number
  eligible_for_insight: boolean
  project_ids?: string[]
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
  temporal_balance_met: boolean
  segments: Array<{
    start: string
    end: string
    total_project_count: number
    analyzed_project_count: number
    analysis_coverage: number
    minimum_analysis_coverage_met: boolean
  }>
  eligible_for_comparison: boolean
}

export interface AnalyticsPayload {
  schema_version: '2.0'
  meta: ServingMeta
  guardrails: {
    minimum_projects_per_cell: number
    minimum_periods_for_line_chart: number
    recent_window_days: number
    comparison_window_days: number
    minimum_projects_per_period: number
    minimum_analysis_coverage_per_period: number
    balance_segment_days: number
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
  research: ResearchAnalyticsPayload
}

export type EvidenceGrade = 'strong' | 'moderate' | 'watch' | 'insufficient'

export interface ResearchMetricDefinition {
  metric_id: string
  metric_version: number
  public_name: string
  public_description: string
  period_grain: 'snapshot' | 'iso_week' | 'calendar_month'
  dimension?: string | null
  dimension_value?: string | null
  numerator_definition: {
    taxonomy_dimension: string
    taxonomy_value: string
    matching_rule: 'project_has_dimension_value'
  }
  denominator_definition: {
    population_rule: 'approved_project_insights'
    policy: 'all_eligible_projects'
  }
  multi_value_policy: 'exclusive' | 'multi_label' | 'not_applicable'
  denominator_policy: 'all_eligible_projects'
  unknown_policy: 'include_in_denominator'
  minimum_precision: {
    minimum_denominator: number
    maximum_interval_width_pp: number
  }
  minimum_material_effect_pp: number
  interpretation_boundary: {
    represents: string
    does_not_represent: string[]
  }
}

export interface ResearchMetricObservation {
  observation_id: string
  metric_id: string
  period: {
    period_id: string
    grain: 'snapshot' | 'iso_week' | 'calendar_month'
    start: string
    end: string
    status: 'closed' | 'partial'
    observed_days: number
    total_days: number
  }
  value: number
  count: number
  denominator: number
  unknown_count: number
  coverage: number
  known_only_value?: number | null
  uncertainty: {
    method: 'none' | 'wilson' | 'newcombe' | 'theil_sen'
    confidence_level: number
    low?: number | null
    high?: number | null
  }
  project_ids: string[]
}

export interface ResearchComparison {
  comparison_id: string
  metric_id: string
  recent_period_ids: string[]
  baseline_period_ids: string[]
  recent_count: number
  baseline_count: number
  recent_denominator: number
  baseline_denominator: number
  recent_share: number
  baseline_share: number
  recent_coverage: number
  baseline_coverage: number
  share_change_pp: number
  p_value?: number | null
  q_value?: number | null
  precision_met: boolean
  coverage_met: boolean
  material_effect: boolean
  comparable: boolean
  limitations: string[]
}

export interface ResearchTrend {
  trend_id: string
  metric_id: string
  comparison_id: string
  grain: 'iso_week' | 'calendar_month'
  direction: 'increasing' | 'decreasing' | 'stable' | 'indeterminate'
  evidence_grade: EvidenceGrade
  q_value?: number | null
  sensitivity_conflict: boolean
  confounding_warning: boolean
  limitations: string[]
}

export interface ResearchInsightCandidate {
  insight_id: string
  metric_id: string
  question: string
  comparison_id: string
  trend_id?: string | null
  direction: 'increasing' | 'decreasing' | 'stable' | 'indeterminate'
  evidence_grade: EvidenceGrade
  representative_project_ids: string[]
  limitations: string[]
}

export interface ResearchChartDataset {
  dataset_id: string
  analytics_run_id: string
  columns: string[]
  rows: Array<Record<string, unknown>>
  metric_ids: string[]
  generated_at: string
}

export interface ResearchChartSpec {
  chart_id: string
  dataset_id: string
  family: 'kpi' | 'bar' | 'trend' | 'comparison' | 'forest' | 'matrix'
  variant: string
  question: string
  title: string
  subtitle: string
  renderer: 'svg' | 'canvas'
  x?: { field: string; type: string; unit: string } | null
  y?: { field: string; type: string; unit: string } | null
  series_field?: string | null
  uncertainty_low_field?: string | null
  uncertainty_high_field?: string | null
  zoom: boolean
  drilldown: boolean
  accessibility_summary: string
  table_fallback: boolean
  methodology: string
  denominator_description: string
  time_basis: string
  provenance: {
    analytics_run_id: string
    metric_versions: Record<string, number>
    taxonomy_versions: string[]
  }
  analytics_run_id: string
  metric_ids: string[]
  limitations: string[]
}

export interface ResearchAnalyticsPayload {
  schema_version: '2.0'
  run: {
    analytics_run_id: string
    run_type: string
    metric_registry_version: string
    statistical_method_version: string
    code_revision: string
    generated_at: string
  }
  temporal_semantics: {
    reporting_timezone: 'Asia/Shanghai'
    primary_time_basis: 'upstream_added_at'
    public_interpretation: string
  }
  period_populations: Array<{
    period: ResearchMetricObservation['period']
    denominator: number
    total_project_count: number
    analyzed_project_count: number
    analysis_coverage: number
    developer_count: number
    repeat_developer_count: number
    repeat_developer_share: number
    source_board_project_counts: Record<string, number>
    project_ids: string[]
  }>
  metric_definitions: ResearchMetricDefinition[]
  observations: ResearchMetricObservation[]
  series: Array<{ series_id: string; metric_id: string; observation_ids: string[] }>
  rolling_windows: Array<{
    rolling_window_id: string
    metric_id: string
    grain: 'iso_week' | 'calendar_month'
    window_size: number
    period_ids: string[]
    end_period_id: string
    count: number
    denominator: number
    value: number
    unknown_count: number
    coverage: number
    uncertainty: ResearchMetricObservation['uncertainty']
    project_ids: string[]
  }>
  comparisons: ResearchComparison[]
  trends: ResearchTrend[]
  matrices: Array<{
    matrix_id: string
    question: string
    x_dimension: string
    y_dimension: string
    sample_size: number
    cells: Array<Record<string, unknown>>
  }>
  insight_candidates: ResearchInsightCandidate[]
  chart_datasets: ResearchChartDataset[]
  chart_specs: ResearchChartSpec[]
  known_limitations: string[]
}

interface CurrentServingVersion {
  release_id?: string
  data_version: string
  manifest_path?: string
}

export interface ProjectCatalogPayload {
  schema_version: '1.0'
  meta: ServingMeta
  total: number
  page_size: number
  page_count: number
  search_shard_count: number
  facets: Record<string, string[]>
}

export interface ProjectPagePayload {
  schema_version: '1.0'
  meta: ServingMeta
  page: number
  page_size: number
  total: number
  projects: ServingProject[]
}

export interface ProjectReferencePayload {
  schema_version: '1.0'
  projects: Array<{ project_id: string; project_name: string }>
}

export interface PresentationModule {
  module_id: 'overview' | 'projects' | 'analytics' | 'reports' | 'insights' | 'data'
  label: string
  summary: string
  route: string
  tasks: string[]
}

export interface PresentationPayload {
  schema_version: '1.0'
  data_version: string
  generated_at: string
  modules: PresentationModule[]
  reading_levels: Array<{
    level_id: 'quick' | 'deep' | 'research'
    label: string
    summary: string
  }>
  dimension_names: Record<string, string>
  value_labels: Record<string, Record<string, string>>
  evidence_grades: Record<string, string>
}

export interface PresentationCoverageEntry {
  result_type: string
  label: string
  total: number
  surfaced: number
  surface_route: string
  presentation: 'main' | 'deep' | 'research'
  note: string
}

export interface PresentationCoveragePayload {
  schema_version: '1.0'
  data_version: string
  generated_at: string
  complete: boolean
  entries: PresentationCoverageEntry[]
}

export interface SignalSummary {
  insight_id: string
  question: string
  metric_id: string
  metric_name: string
  dimension?: string | null
  dimension_value?: string | null
  direction: ResearchInsightCandidate['direction']
  evidence_grade: EvidenceGrade
  recent_share: number
  baseline_share: number
  share_change_pp: number
  representative_projects: Array<{ project_id: string; project_name: string }>
}

export interface SignalIndexPayload {
  schema_version: '1.0'
  data_version: string
  total: number
  evidence_grade_counts: Record<string, number>
  dimension_counts: Record<string, number>
  signals: SignalSummary[]
}

export interface SignalDetailPayload {
  schema_version: '1.0'
  data_version: string
  candidate: ResearchInsightCandidate
  metric: ResearchMetricDefinition
  comparison: ResearchComparison
  trend?: ResearchTrend | null
  chart_ids: string[]
  representative_projects: Array<{ project_id: string; project_name: string }>
}

export interface MatrixIndexItem {
  matrix_id: string
  question: string
  x_dimension: string
  y_dimension: string
  sample_size: number
  cell_count: number
  page_count: number
}

export interface MatrixIndexPayload {
  schema_version: '1.0'
  data_version: string
  total: number
  matrices: MatrixIndexItem[]
}

export interface ResearchResultPage<T = Record<string, unknown>> {
  schema_version: '1.0'
  data_version: string
  collection: string
  page: number
  page_count: number
  items: T[]
}

export interface AssociationPairSummary {
  antecedent_dimension: string
  consequent_dimension: string
  rule_count: number
  project_count: number
}

export interface PresentationCoverageSummaryPayload {
  schema_version: '1.0'
  data_version: string
  generated_at: string
  complete: boolean
  result_type_count: number
  total: number
  surfaced: number
}

export interface AssociationIndexPayload {
  schema_version: '1.0'
  data_version: string
  total: number
  publication: 'aggregate_only'
  dimensions: string[]
  pair_summaries: AssociationPairSummary[]
}

export interface ResearchCatalogPayload {
  schema_version: '1.0'
  data_version: string
  analytics_run_id: string
  collections: Array<{
    collection: string
    total: number
    page_count: number
    route: string
    publication: 'browser_pages' | 'analytics_only'
  }>
  known_limitations: string[]
}

export interface ChartIndexPayload {
  schema_version: '1.0'
  data_version: string
  total: number
  charts: Array<{
    chart_id: string
    family: ResearchChartSpec['family']
    question: string
    title: string
    subtitle: string
    metric_ids: string[]
    limitations: string[]
    dataset_id: string
    row_count: number
    display_row_count: number
    data_page_count: number
  }>
}

export interface MacroClaim {
  claim_id: string
  perspective: string
  claim_type: string
  kind?: string | null
  headline: string
  statement?: string | null
  metric_ids: string[]
  matrix_ids: string[]
  insight_candidate_ids: string[]
  comparison_ids: string[]
  rolling_window_ids: string[]
  trend_ids: string[]
  chart_ids: string[]
  project_ids: string[]
  evidence_grade?: EvidenceGrade | null
  alternative_explanations: string[]
  limitations: string[]
  confidence: number
  caveats: string[]
}

export interface MacroReport {
  report_id: string
  data_version: string
  generated_at: string
  report_type: 'weekly' | 'monthly' | 'trend' | 'quarterly' | 'topic'
  period_start: string
  period_end: string
  topic?: string | null
  title: string
  executive_summary: string
  data_health_summary?: string | null
  business_findings: MacroClaim[]
  technology_findings: MacroClaim[]
  social_findings: MacroClaim[]
  cross_perspective_findings: MacroClaim[]
  watch_signals: MacroClaim[]
  counterevidence: MacroClaim[]
  what_to_watch_next: string[]
  limitations: string[]
  validation_status: 'validated'
}

export interface MacroReportIndexPayload {
  schema_version: '1.0'
  data_version: string
  total: number
  reports: Array<{
    report_id: string
    report_type: MacroReport['report_type']
    title: string
    executive_summary: string
    period_start: string
    period_end: string
    generated_at: string
    claim_count: number
    evidence_grade_counts: Record<string, number>
  }>
}

export interface MacroReportDetailPayload {
  schema_version: '1.0'
  report: MacroReport
  evidence: {
    statistics: Array<{
      statistic_reference_id: string
      source_kind: string
      source_id: string
      field_path: string
      observed_value: string | number | boolean | null
    }>
    claims: Array<{
      claim_id: string
      statistic_reference_ids: string[]
      project_ids: string[]
    }>
  }
  run: {
    model: string
    reasoning_effort: string
    service_tier?: string | null
    prompt_version: string
    completed_at: string
  }
}

export interface AnalyticsChartModule {
  schema_version: '1.0'
  drilldown_shard_size: number
  full_row_count: number
  data_page_count: number
  spec: ResearchChartSpec
  dataset: ResearchChartDataset
}

export interface AnalyticsDrilldownPayload {
  schema_version: '1.0'
  dataset_id: string
  rows: Array<{ row_index: number; project_ids: string[] }>
}

const dataRoot = `${import.meta.env.BASE_URL}data`
const apiBaseUrl = import.meta.env.VITE_CID_API_BASE_URL?.trim().replace(/\/+$/, '')
let currentVersionPromise: Promise<CurrentServingVersion> | undefined
let currentVersionRefreshPromise: Promise<CurrentServingVersion> | undefined
let overviewPromise: Promise<OverviewPayload> | undefined
let projectCatalogPromise: Promise<ProjectCatalogPayload> | undefined
let projectSearchPromise: Promise<ProjectIndexPayload> | undefined
let projectReferencesPromise: Promise<ProjectReferencePayload> | undefined
const projectPagePromises = new Map<number, Promise<ProjectPagePayload>>()
const analyticsPromises = new Map<string, Promise<AnalyticsPayload>>()
const chartPromises = new Map<string, Promise<AnalyticsChartModule>>()
const drilldownPromises = new Map<string, Promise<AnalyticsDrilldownPayload>>()
let presentationPromise: Promise<PresentationPayload> | undefined
let presentationCoveragePromise: Promise<PresentationCoveragePayload> | undefined
let presentationCoverageSummaryPromise: Promise<PresentationCoverageSummaryPayload> | undefined
let signalIndexPromise: Promise<SignalIndexPayload> | undefined
let matrixIndexPromise: Promise<MatrixIndexPayload> | undefined
let associationIndexPromise: Promise<AssociationIndexPayload> | undefined
let researchCatalogPromise: Promise<ResearchCatalogPayload> | undefined
let chartIndexPromise: Promise<ChartIndexPayload> | undefined
let macroReportIndexPromise: Promise<MacroReportIndexPayload> | undefined
let reportsPromise: Promise<ReportsPayload> | undefined
let analysisHealthPromise: Promise<AnalysisHealthPayload> | undefined
let dataHealthPromise: Promise<DataHealthPayload> | undefined
let versionHistoryPromise: Promise<VersionHistoryPayload> | undefined

function cacheUntilRejected<T>(
  cachedRequest: Promise<T> | undefined,
  createRequest: () => Promise<T>,
  clearRequest: () => void,
): Promise<T> {
  if (cachedRequest) return cachedRequest
  const request = createRequest()
  void request.catch(clearRequest)
  return request
}

async function fetchJson<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await fetch(url, init)
  if (!response.ok) {
    throw new Error(`数据请求失败（${response.status}）：${url}`)
  }
  return (await response.json()) as T
}

async function fetchAdminJson<T>(relativePath: string, token = getAdminToken()): Promise<T> {
  if (!apiBaseUrl) {
    throw new Error('管理员页面只在连接受认证 API 时可用。')
  }
  if (token.length < 32) throw new Error('需要管理员令牌。')
  return fetchJson<T>(
    `${apiBaseUrl}/api/v1/admin/web-releases/current/documents/${relativePath}`,
    { headers: { Authorization: `Bearer ${token}` }, cache: 'no-store' },
  )
}

export async function verifyAdminToken(token: string): Promise<void> {
  await fetchAdminJson<AnalysisHealthPayload>('analysis-health.json', token)
}

async function loadCurrentVersion(): Promise<CurrentServingVersion> {
  currentVersionPromise = cacheUntilRejected(
    currentVersionPromise,
    async () => {
      if (!apiBaseUrl) return fetchJson<CurrentServingVersion>(`${dataRoot}/current.json`)
      const storageKey = 'cid-insights-current-release'
      const cachedText = localStorage.getItem(storageKey)
      let cached: CurrentServingVersion | undefined
      if (cachedText) {
        try {
          cached = JSON.parse(cachedText) as CurrentServingVersion
        } catch {
          localStorage.removeItem(storageKey)
        }
      }
      const refresh = async (): Promise<CurrentServingVersion> => {
        const current = await fetchJson<CurrentServingVersion>(
          `${apiBaseUrl}/api/v1/web-releases/current`,
        )
        localStorage.setItem(storageKey, JSON.stringify(current))
        if (
          cached?.release_id &&
          current.release_id &&
          cached.release_id !== current.release_id
        ) {
          window.location.reload()
        }
        return current
      }
      if (!cached?.release_id) return refresh()
      currentVersionRefreshPromise ??= refresh().finally(() => {
        currentVersionRefreshPromise = undefined
      })
      void currentVersionRefreshPromise.catch(() => undefined)
      return cached
    },
    () => {
      currentVersionPromise = undefined
    },
  )
  return currentVersionPromise
}

async function versionedDataUrl(relativePath: string): Promise<string> {
  if (apiBaseUrl) {
    const currentVersion = await loadCurrentVersion()
    const releaseId = currentVersion.release_id
    if (!releaseId) throw new Error('当前 Web Release 缺少版本标识。')
    return `${apiBaseUrl}/api/v1/web-releases/${encodeURIComponent(releaseId)}/documents/${relativePath}`
  }
  const currentVersion = await loadCurrentVersion()
  return `${dataRoot}/${currentVersion.data_version}/${relativePath}`
}

export async function loadOverview(): Promise<OverviewPayload> {
  overviewPromise = cacheUntilRejected(
    overviewPromise,
    () => versionedDataUrl('overview.json').then((url) => fetchJson<OverviewPayload>(url)),
    () => {
      overviewPromise = undefined
    },
  )
  return overviewPromise
}

export async function loadProjectCatalog(): Promise<ProjectCatalogPayload> {
  projectCatalogPromise = cacheUntilRejected(
    projectCatalogPromise,
    () =>
      versionedDataUrl('projects/index.json').then((url) =>
        fetchJson<ProjectCatalogPayload>(url),
      ),
    () => {
      projectCatalogPromise = undefined
    },
  )
  return projectCatalogPromise
}

export async function loadProjectPage(page: number): Promise<ProjectPagePayload> {
  const cached = projectPagePromises.get(page)
  if (cached) return cached
  const request = versionedDataUrl(`projects/pages/${String(page).padStart(3, '0')}.json`)
    .then((url) => fetchJson<ProjectPagePayload>(url))
    .catch((error) => {
      projectPagePromises.delete(page)
      throw error
    })
  projectPagePromises.set(page, request)
  return request
}

export async function loadProjects(): Promise<ProjectIndexPayload> {
  projectSearchPromise = cacheUntilRejected(
    projectSearchPromise,
    async () => {
      const catalog = await loadProjectCatalog()
      const projects: ServingProject[] = []
      for (let index = 0; index < catalog.search_shard_count; index += 1) {
        const shard = await versionedDataUrl(
          `projects/search/${String(index + 1).padStart(3, '0')}.json`,
        ).then((url) => fetchJson<{ projects: ServingProject[] }>(url))
        projects.push(...shard.projects)
      }
      return {
        schema_version: '1.0',
        meta: catalog.meta,
        projects,
      }
    },
    () => {
      projectSearchPromise = undefined
    },
  )
  return projectSearchPromise
}

export async function loadProjectReferences(): Promise<ProjectReferencePayload> {
  projectReferencesPromise = cacheUntilRejected(
    projectReferencesPromise,
    () =>
      versionedDataUrl('projects/references.json').then((url) =>
        fetchJson<ProjectReferencePayload>(url),
      ),
    () => {
      projectReferencesPromise = undefined
    },
  )
  return projectReferencesPromise
}

export async function loadPresentation(): Promise<PresentationPayload> {
  presentationPromise = cacheUntilRejected(
    presentationPromise,
    () =>
      versionedDataUrl('presentation.json').then((url) =>
        fetchJson<PresentationPayload>(url),
      ),
    () => {
      presentationPromise = undefined
    },
  )
  return presentationPromise
}

export async function loadPresentationCoverage(): Promise<PresentationCoveragePayload> {
  presentationCoveragePromise = cacheUntilRejected(
    presentationCoveragePromise,
    () =>
      versionedDataUrl('presentation-coverage.json').then((url) =>
        fetchJson<PresentationCoveragePayload>(url),
      ),
    () => {
      presentationCoveragePromise = undefined
    },
  )
  return presentationCoveragePromise
}

export async function loadSignalIndex(): Promise<SignalIndexPayload> {
  signalIndexPromise = cacheUntilRejected(
    signalIndexPromise,
    () =>
      versionedDataUrl('analytics/signals/index.json').then((url) =>
        fetchJson<SignalIndexPayload>(url),
      ),
    () => {
      signalIndexPromise = undefined
    },
  )
  return signalIndexPromise
}

export async function loadSignal(insightId: string): Promise<SignalDetailPayload> {
  const url = await versionedDataUrl(
    `analytics/signals/${encodeURIComponent(insightId)}.json`,
  )
  return fetchJson<SignalDetailPayload>(url)
}

export async function loadMatrixIndex(): Promise<MatrixIndexPayload> {
  matrixIndexPromise = cacheUntilRejected(
    matrixIndexPromise,
    () =>
      versionedDataUrl('analytics/matrices/index.json').then((url) =>
        fetchJson<MatrixIndexPayload>(url),
      ),
    () => {
      matrixIndexPromise = undefined
    },
  )
  return matrixIndexPromise
}

export async function loadMatrixPage(
  matrixId: string,
  page: number,
): Promise<ResearchResultPage> {
  const url = await versionedDataUrl(
    `analytics/matrices/${encodeURIComponent(matrixId)}/pages/${String(page).padStart(3, '0')}.json`,
  )
  return fetchJson<ResearchResultPage>(url)
}

export async function loadAssociationIndex(): Promise<AssociationIndexPayload> {
  associationIndexPromise = cacheUntilRejected(
    associationIndexPromise,
    () =>
      versionedDataUrl('analytics/associations/index.json').then((url) =>
        fetchJson<AssociationIndexPayload>(url),
      ),
    () => {
      associationIndexPromise = undefined
    },
  )
  return associationIndexPromise
}

export async function loadResearchCatalog(): Promise<ResearchCatalogPayload> {
  researchCatalogPromise = cacheUntilRejected(
    researchCatalogPromise,
    () =>
      versionedDataUrl('research/index.json').then((url) =>
        fetchJson<ResearchCatalogPayload>(url),
      ),
    () => {
      researchCatalogPromise = undefined
    },
  )
  return researchCatalogPromise
}

export async function loadResearchPage(
  collection: string,
  page: number,
): Promise<ResearchResultPage> {
  if (!/^[a-z-]+$/.test(collection)) throw new Error('研究目录名称无效。')
  const url = await versionedDataUrl(
    `research/${collection}/pages/${String(page).padStart(3, '0')}.json`,
  )
  return fetchJson<ResearchResultPage>(url)
}

export async function loadChartIndex(): Promise<ChartIndexPayload> {
  chartIndexPromise = cacheUntilRejected(
    chartIndexPromise,
    () =>
      versionedDataUrl('analytics/charts/index.json').then((url) =>
        fetchJson<ChartIndexPayload>(url),
      ),
    () => {
      chartIndexPromise = undefined
    },
  )
  return chartIndexPromise
}

export async function loadChartDatasetPage(
  datasetId: string,
  page: number,
): Promise<ResearchResultPage> {
  const url = await versionedDataUrl(
    `analytics/chart-datasets/${encodeURIComponent(datasetId)}/pages/${String(page).padStart(3, '0')}.json`,
  )
  return fetchJson<ResearchResultPage>(url)
}

export async function loadMacroReportIndex(): Promise<MacroReportIndexPayload> {
  macroReportIndexPromise = cacheUntilRejected(
    macroReportIndexPromise,
    () =>
      versionedDataUrl('macro-reports/index.json').then((url) =>
        fetchJson<MacroReportIndexPayload>(url),
      ),
    () => {
      macroReportIndexPromise = undefined
    },
  )
  return macroReportIndexPromise
}

export async function loadMacroReport(
  reportId: string,
): Promise<MacroReportDetailPayload> {
  const url = await versionedDataUrl(
    `macro-reports/${encodeURIComponent(reportId)}.json`,
  )
  return fetchJson<MacroReportDetailPayload>(url)
}

async function loadAnalyticsProjection(name: string): Promise<AnalyticsPayload> {
  const cached = analyticsPromises.get(name)
  if (cached) return cached
  const request = versionedDataUrl(`analytics/${name}.json`)
    .then((url) => fetchJson<AnalyticsPayload>(url))
    .catch((error) => {
      analyticsPromises.delete(name)
      throw error
    })
  analyticsPromises.set(name, request)
  return request
}

export function loadOverviewAnalytics(): Promise<AnalyticsPayload> {
  return loadAnalyticsProjection('overview')
}

export function loadTrendsAnalytics(): Promise<AnalyticsPayload> {
  return loadAnalyticsProjection('trends')
}

export function loadLandscapeAnalytics(): Promise<AnalyticsPayload> {
  return loadAnalyticsProjection('landscape')
}

export async function loadAnalyticsChart(chartId: string): Promise<AnalyticsChartModule> {
  const cached = chartPromises.get(chartId)
  if (cached) return cached
  const request = versionedDataUrl(`analytics/charts/${encodeURIComponent(chartId)}.json`)
    .then((url) => fetchJson<AnalyticsChartModule>(url))
    .catch((error) => {
      chartPromises.delete(chartId)
      throw error
    })
  chartPromises.set(chartId, request)
  return request
}

export async function loadAnalyticsDrilldown(
  datasetId: string,
  rowIndex: number,
  shardSize: number,
): Promise<AnalyticsDrilldownPayload> {
  const shardNumber = Math.floor(rowIndex / shardSize) + 1
  const cacheKey = `${datasetId}:${shardNumber}`
  const cached = drilldownPromises.get(cacheKey)
  if (cached) return cached
  const request = versionedDataUrl(
    `analytics/drilldowns/${encodeURIComponent(datasetId)}/${String(shardNumber).padStart(3, '0')}.json`,
  )
    .then((url) => fetchJson<AnalyticsDrilldownPayload>(url))
    .catch((error) => {
      drilldownPromises.delete(cacheKey)
      throw error
    })
  drilldownPromises.set(cacheKey, request)
  return request
}

export async function loadReports(): Promise<ReportsPayload> {
  reportsPromise = cacheUntilRejected(
    reportsPromise,
    () => versionedDataUrl('reports.json').then((url) => fetchJson<ReportsPayload>(url)),
    () => {
      reportsPromise = undefined
    },
  )
  return reportsPromise
}

export async function loadAnalysisHealth(): Promise<AnalysisHealthPayload> {
  analysisHealthPromise = cacheUntilRejected(
    analysisHealthPromise,
    () =>
      versionedDataUrl('analysis-health.json').then((url) =>
        fetchJson<AnalysisHealthPayload>(url),
      ),
    () => {
      analysisHealthPromise = undefined
    },
  )
  return analysisHealthPromise
}

export async function loadPresentationCoverageSummary(): Promise<PresentationCoverageSummaryPayload> {
  presentationCoverageSummaryPromise = cacheUntilRejected(
    presentationCoverageSummaryPromise,
    async () => {
      try {
        const url = await versionedDataUrl('presentation-coverage-summary.json')
        return await fetchJson<PresentationCoverageSummaryPayload>(url)
      } catch (error) {
        if (apiBaseUrl) throw error
        const legacy = await loadPresentationCoverage()
        return {
          schema_version: '1.0',
          data_version: legacy.data_version,
          generated_at: legacy.generated_at,
          complete: legacy.complete,
          result_type_count: legacy.entries.length,
          total: legacy.entries.reduce((sum, entry) => sum + entry.total, 0),
          surfaced: legacy.entries.reduce((sum, entry) => sum + entry.surfaced, 0),
        }
      }
    },
    () => {
      presentationCoverageSummaryPromise = undefined
    },
  )
  return presentationCoverageSummaryPromise
}

export async function loadAdminPresentationCoverage(): Promise<PresentationCoveragePayload> {
  return fetchAdminJson<PresentationCoveragePayload>('presentation-coverage.json')
}

export function loadAdminAnalysisHealth(): Promise<AnalysisHealthPayload> {
  return fetchAdminJson<AnalysisHealthPayload>('analysis-health.json')
}

export async function loadDataHealth(): Promise<DataHealthPayload> {
  dataHealthPromise = cacheUntilRejected(
    dataHealthPromise,
    () =>
      versionedDataUrl('data-health.json').then((url) => fetchJson<DataHealthPayload>(url)),
    () => {
      dataHealthPromise = undefined
    },
  )
  return dataHealthPromise
}

export function loadAdminDataHealth(): Promise<DataHealthPayload> {
  return fetchAdminJson<DataHealthPayload>('data-health.json')
}

export async function loadVersionHistory(): Promise<VersionHistoryPayload> {
  versionHistoryPromise = cacheUntilRejected(
    versionHistoryPromise,
    () =>
      versionedDataUrl('version-history.json').then((url) =>
        fetchJson<VersionHistoryPayload>(url),
      ),
    () => {
      versionHistoryPromise = undefined
    },
  )
  return versionHistoryPromise
}

export function loadAdminVersionHistory(): Promise<VersionHistoryPayload> {
  return fetchAdminJson<VersionHistoryPayload>('version-history.json')
}

export async function loadProject(projectId: string): Promise<ProjectDetailPayload> {
  const url = await versionedDataUrl(`projects/${encodeURIComponent(projectId)}.json`)
  return fetchJson<ProjectDetailPayload>(url)
}

export function toProjectSummary(project: ServingProject): ProjectSummary {
  return {
    id: project.project_id,
    name: project.project_name,
    summary: project.one_sentence,
    whyItMatters: project.why_it_matters ?? '该项目尚未完成证据约束的 Agent 分析。',
    domain: project.primary_domain
      ? labelDimensionValue('primary_domain', project.primary_domain)
      : '待分析',
    form: project.product_forms[0]
      ? labelDimensionValue('product_form', project.product_forms[0])
      : '待分析',
    aiRole: project.ai_role
      ? labelDimensionValue('ai_role', project.ai_role)
      : '待分析',
    status: labelDimensionValue('status', project.status),
    analysisState:
      project.analysis_status === 'approved'
        ? 'verified'
        : project.analysis_status === 'stale'
          ? 'review'
          : 'pending',
    collectedOn: project.collected_on ?? '未知',
    mechanisms: project.capability_tags
      .slice(0, 4)
      .map((capability) => labelDimensionValue('capability', capability)),
    takeaways: project.key_takeaways,
    evidenceCount: project.evidence_count,
    inferenceCount: project.inference_count,
    analysisAgent: project.analysis_agent ?? undefined,
    analysisModel: project.analysis_model ?? undefined,
    analysisPromptVersion: project.analysis_prompt_version ?? undefined,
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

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
  groups?: Record<'both' | 'left' | 'right' | 'neither', number>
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

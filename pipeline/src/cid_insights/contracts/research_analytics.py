from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal

from pydantic import Field, model_validator

from cid_insights.contracts.base import ContractModel

PeriodGrain = Literal["snapshot", "iso_week", "calendar_month"]
PeriodStatus = Literal["closed", "partial"]
EvidenceGrade = Literal["strong", "moderate", "watch", "insufficient"]
TrendDirection = Literal["increasing", "decreasing", "stable", "indeterminate"]


class InterpretationBoundary(ContractModel):
    represents: str
    does_not_represent: list[str] = Field(min_length=1)


class NumeratorDefinition(ContractModel):
    taxonomy_dimension: str
    taxonomy_value: str
    matching_rule: Literal["project_has_dimension_value"] = "project_has_dimension_value"


class DenominatorDefinition(ContractModel):
    population_rule: Literal["approved_project_insights"] = "approved_project_insights"
    policy: Literal["all_eligible_projects"] = "all_eligible_projects"


class MinimumPrecision(ContractModel):
    minimum_denominator: int = Field(ge=1)
    maximum_interval_width_pp: float = Field(gt=0, le=100)


class MetricDefinition(ContractModel):
    metric_id: str
    metric_version: int = Field(ge=1)
    public_name: str
    public_description: str
    entity_grain: Literal["project"] = "project"
    population_rule: Literal["approved_project_insights"] = "approved_project_insights"
    time_basis: Literal["upstream_added_at"] = "upstream_added_at"
    period_grain: PeriodGrain
    dimension: str | None = None
    dimension_value: str | None = None
    numerator_definition: NumeratorDefinition
    denominator_definition: DenominatorDefinition
    multi_value_policy: Literal["exclusive", "multi_label", "not_applicable"]
    denominator_policy: Literal["all_eligible_projects"] = "all_eligible_projects"
    unknown_policy: Literal["include_in_denominator"] = "include_in_denominator"
    weighting_policy: Literal["project"] = "project"
    taxonomy_version: str
    estimator: Literal["count", "proportion"]
    uncertainty_method: Literal["none", "wilson"]
    confidence_level: float = Field(gt=0, lt=1)
    minimum_precision: MinimumPrecision
    minimum_material_effect_pp: float = Field(ge=0)
    interpretation_boundary: InterpretationBoundary

    @model_validator(mode="after")
    def dimension_is_complete(self) -> MetricDefinition:
        if (self.dimension is None) != (self.dimension_value is None):
            raise ValueError("dimension and dimension_value must be provided together")
        if self.dimension != self.numerator_definition.taxonomy_dimension:
            raise ValueError("metric dimension must match numerator_definition")
        if self.dimension_value != self.numerator_definition.taxonomy_value:
            raise ValueError("metric dimension_value must match numerator_definition")
        if self.population_rule != self.denominator_definition.population_rule:
            raise ValueError("metric population_rule must match denominator_definition")
        if self.denominator_policy != self.denominator_definition.policy:
            raise ValueError("metric denominator_policy must match denominator_definition")
        return self


class TemporalSemantics(ContractModel):
    reporting_timezone: Literal["Asia/Shanghai"] = "Asia/Shanghai"
    primary_time_basis: Literal["upstream_added_at"] = "upstream_added_at"
    observed_at_semantics: str
    change_detected_at_semantics: str
    project_event_at_semantics: str
    public_interpretation: str


class AnalyticsRunIdentity(ContractModel):
    analytics_run_id: str = Field(pattern=r"^analytics-[a-zA-Z0-9._-]+$")
    run_type: Literal["snapshot", "weekly", "monthly", "trend", "topic", "rebuild"]
    source_revision: str
    project_dataset_version: str
    insight_dataset_version: str
    taxonomy_version: str
    metric_registry_version: str
    statistical_method_version: str
    quality_policy_version: str
    code_revision: str
    generated_at: datetime
    restates_run_id: str | None = None
    restatement_reason: str | None = None


class Period(ContractModel):
    period_id: str
    grain: PeriodGrain
    start: date
    end: date
    status: PeriodStatus
    observed_days: int = Field(ge=1)
    total_days: int = Field(ge=1)

    @model_validator(mode="after")
    def valid_period(self) -> Period:
        if self.end < self.start:
            raise ValueError("period end must not precede start")
        if self.observed_days > self.total_days:
            raise ValueError("observed_days cannot exceed total_days")
        if self.status == "closed" and self.observed_days != self.total_days:
            raise ValueError("closed periods must be fully observed")
        return self


class PeriodPopulation(ContractModel):
    period: Period
    denominator: int = Field(ge=0)
    total_project_count: int = Field(ge=0)
    analyzed_project_count: int = Field(ge=0)
    analysis_coverage: float = Field(ge=0, le=1)
    developer_count: int = Field(ge=0)
    repeat_developer_count: int = Field(ge=0)
    repeat_developer_share: float = Field(ge=0, le=1)
    source_board_project_counts: dict[str, int] = Field(default_factory=dict)
    project_ids: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def population_reconciles(self) -> PeriodPopulation:
        if self.denominator != self.analyzed_project_count:
            raise ValueError("period denominator must equal analyzed_project_count")
        if self.analyzed_project_count > self.total_project_count:
            raise ValueError("analyzed_project_count cannot exceed total_project_count")
        expected_coverage = (
            self.analyzed_project_count / self.total_project_count
            if self.total_project_count
            else 0.0
        )
        if abs(self.analysis_coverage - expected_coverage) > 1e-12:
            raise ValueError("period analysis_coverage must reconcile to project counts")
        if self.repeat_developer_count > self.developer_count:
            raise ValueError("repeat_developer_count cannot exceed developer_count")
        expected_repeat_share = (
            self.repeat_developer_count / self.developer_count if self.developer_count else 0.0
        )
        if abs(self.repeat_developer_share - expected_repeat_share) > 1e-12:
            raise ValueError("repeat_developer_share must reconcile to developer counts")
        if len(self.project_ids) != self.total_project_count:
            raise ValueError("period project_ids must reconcile to total_project_count")
        if any(count < 0 for count in self.source_board_project_counts.values()):
            raise ValueError("source board counts cannot be negative")
        return self


class Uncertainty(ContractModel):
    method: Literal["none", "wilson", "newcombe", "theil_sen"]
    confidence_level: float = Field(gt=0, lt=1)
    low: float | None = None
    high: float | None = None

    @model_validator(mode="after")
    def ordered_interval(self) -> Uncertainty:
        if (self.low is None) != (self.high is None):
            raise ValueError("uncertainty bounds must be both present or both absent")
        if self.low is not None and self.high is not None and self.low > self.high:
            raise ValueError("uncertainty low cannot exceed high")
        return self


class MetricObservation(ContractModel):
    observation_id: str
    analytics_run_id: str
    metric_id: str
    period: Period
    value: float = Field(ge=0)
    count: int = Field(ge=0)
    denominator: int = Field(ge=0)
    unknown_count: int = Field(ge=0)
    coverage: float = Field(ge=0, le=1)
    known_only_value: float | None = Field(default=None, ge=0)
    uncertainty: Uncertainty
    project_ids: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def observation_reconciles(self) -> MetricObservation:
        if self.count > self.denominator:
            raise ValueError("metric count cannot exceed denominator")
        if self.unknown_count > self.denominator:
            raise ValueError("unknown_count cannot exceed denominator")
        if len(self.project_ids) != self.count:
            raise ValueError("project_ids must reconcile to count")
        expected = self.count / self.denominator if self.denominator else 0.0
        if abs(self.value - expected) > 1e-12:
            raise ValueError("metric value must reconcile to count / denominator")
        return self


class MetricSeries(ContractModel):
    series_id: str
    metric_id: str
    grain: Literal["iso_week", "calendar_month"]
    observation_ids: list[str]


class RollingWindowObservation(ContractModel):
    rolling_window_id: str
    analytics_run_id: str
    metric_id: str
    grain: Literal["iso_week", "calendar_month"]
    window_size: int = Field(ge=1)
    period_ids: list[str] = Field(min_length=1)
    end_period_id: str
    count: int = Field(ge=0)
    denominator: int = Field(ge=0)
    value: float = Field(ge=0, le=1)
    unknown_count: int = Field(ge=0)
    coverage: float = Field(ge=0, le=1)
    uncertainty: Uncertainty
    project_ids: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def rolling_window_reconciles(self) -> RollingWindowObservation:
        if len(self.period_ids) != self.window_size:
            raise ValueError("rolling window period_ids must match window_size")
        if self.end_period_id != self.period_ids[-1]:
            raise ValueError("rolling window end_period_id must be the final period")
        if self.count > self.denominator or self.unknown_count > self.denominator:
            raise ValueError("rolling window counts cannot exceed denominator")
        expected_value = self.count / self.denominator if self.denominator else 0.0
        if abs(self.value - expected_value) > 1e-12:
            raise ValueError("rolling window value must reconcile to count / denominator")
        expected_coverage = (
            (self.denominator - self.unknown_count) / self.denominator if self.denominator else 0.0
        )
        if abs(self.coverage - expected_coverage) > 1e-12:
            raise ValueError("rolling window coverage must reconcile to unknown_count")
        return self


class ComparisonResult(ContractModel):
    comparison_id: str
    analytics_run_id: str
    metric_id: str
    recent_period_ids: list[str] = Field(min_length=1)
    baseline_period_ids: list[str] = Field(min_length=1)
    recent_count: int = Field(ge=0)
    baseline_count: int = Field(ge=0)
    recent_denominator: int = Field(ge=0)
    baseline_denominator: int = Field(ge=0)
    recent_share: float = Field(ge=0, le=1)
    baseline_share: float = Field(ge=0, le=1)
    recent_coverage: float = Field(ge=0, le=1)
    baseline_coverage: float = Field(ge=0, le=1)
    absolute_count_change: int
    share_change_pp: float
    relative_share_change: float | None = None
    difference_uncertainty: Uncertainty
    p_value: float | None = Field(default=None, ge=0, le=1)
    q_value: float | None = Field(default=None, ge=0, le=1)
    precision_met: bool
    coverage_met: bool
    material_effect: bool
    comparable: bool
    limitations: list[str]


class TrendModelResult(ContractModel):
    trend_id: str
    analytics_run_id: str
    metric_id: str
    comparison_id: str
    grain: Literal["iso_week", "calendar_month"]
    period_ids: list[str]
    direction: TrendDirection
    model: Literal["binomial_gee"]
    coefficient: float | None = None
    standard_error: float | None = Field(default=None, ge=0)
    p_value: float | None = Field(default=None, ge=0, le=1)
    q_value: float | None = Field(default=None, ge=0, le=1)
    unadjusted_coefficient: float | None = None
    unadjusted_p_value: float | None = Field(default=None, ge=0, le=1)
    source_adjusted_coefficient: float | None = None
    source_adjusted_p_value: float | None = Field(default=None, ge=0, le=1)
    robust_slope: float | None = None
    robust_slope_low: float | None = None
    robust_slope_high: float | None = None
    source_adjusted_direction: TrendDirection
    developer_normalized_direction: TrendDirection
    sensitivity_conflict: bool
    confounding_warning: bool
    evidence_grade: EvidenceGrade
    limitations: list[str]


class ResearchMatrixCell(ContractModel):
    x_value: str
    y_value: str
    count: int = Field(ge=1)
    row_denominator: int = Field(ge=1)
    column_denominator: int = Field(ge=1)
    overall_denominator: int = Field(ge=1)
    row_share: float = Field(ge=0, le=1)
    column_share: float = Field(ge=0, le=1)
    support: float = Field(ge=0, le=1)
    lift: float = Field(ge=0)
    project_ids: list[str] = Field(min_length=1)


class ResearchMatrix(ContractModel):
    matrix_id: str
    question: str
    x_dimension: str
    y_dimension: str
    sample_size: int = Field(ge=0)
    cells: list[ResearchMatrixCell]


class ResearchInsightCandidate(ContractModel):
    insight_id: str
    analytics_run_id: str
    metric_id: str
    question: str
    comparison_id: str
    trend_id: str | None = None
    direction: TrendDirection
    evidence_grade: EvidenceGrade
    representative_project_ids: list[str]
    limitations: list[str]


class ChartDataset(ContractModel):
    dataset_id: str
    analytics_run_id: str
    columns: list[str] = Field(min_length=1)
    rows: list[dict[str, Any]]
    metric_ids: list[str]
    generated_at: datetime

    @model_validator(mode="after")
    def rows_follow_declared_columns(self) -> ChartDataset:
        if len(self.columns) != len(set(self.columns)):
            raise ValueError("chart dataset columns must be unique")
        missing = [column for row in self.rows for column in self.columns if column not in row]
        if missing:
            raise ValueError(f"chart dataset row is missing declared column: {missing[0]}")
        return self


class ChartEncoding(ContractModel):
    field: str
    type: Literal["category", "time", "quantitative"]
    unit: Literal["count", "ratio", "percent", "percentage_point", "none"] = "none"


class ChartProvenance(ContractModel):
    analytics_run_id: str
    metric_versions: dict[str, int]
    taxonomy_versions: list[str]


class ChartSpec(ContractModel):
    chart_id: str
    dataset_id: str
    family: Literal["kpi", "bar", "trend", "comparison", "forest", "matrix"]
    variant: str
    question: str
    title: str
    subtitle: str
    renderer: Literal["svg", "canvas"]
    x: ChartEncoding | None = None
    y: ChartEncoding | None = None
    series_field: str | None = None
    uncertainty_low_field: str | None = None
    uncertainty_high_field: str | None = None
    zoom: bool = False
    drilldown: bool = True
    accessibility_summary: str
    table_fallback: bool = True
    methodology: str
    denominator_description: str
    time_basis: str
    provenance: ChartProvenance
    analytics_run_id: str
    metric_ids: list[str]
    limitations: list[str]

    @model_validator(mode="after")
    def provenance_reconciles(self) -> ChartSpec:
        if self.provenance.analytics_run_id != self.analytics_run_id:
            raise ValueError("chart provenance analytics_run_id must match chart")
        if set(self.provenance.metric_versions) != set(self.metric_ids):
            raise ValueError("chart provenance metric_versions must match metric_ids")
        return self


class ResearchAnalyticsPayload(ContractModel):
    schema_version: Literal["2.0"] = "2.0"
    run: AnalyticsRunIdentity
    temporal_semantics: TemporalSemantics
    period_populations: list[PeriodPopulation]
    metric_definitions: list[MetricDefinition]
    observations: list[MetricObservation]
    series: list[MetricSeries]
    rolling_windows: list[RollingWindowObservation]
    comparisons: list[ComparisonResult]
    trends: list[TrendModelResult]
    matrices: list[ResearchMatrix]
    insight_candidates: list[ResearchInsightCandidate]
    chart_datasets: list[ChartDataset]
    chart_specs: list[ChartSpec]
    known_limitations: list[str]

    @model_validator(mode="after")
    def references_resolve(self) -> ResearchAnalyticsPayload:
        metric_ids = {item.metric_id for item in self.metric_definitions}
        observation_ids = {item.observation_id for item in self.observations}
        comparison_ids = {item.comparison_id for item in self.comparisons}
        trend_ids = {item.trend_id for item in self.trends}
        dataset_ids = {item.dataset_id for item in self.chart_datasets}
        if len(metric_ids) != len(self.metric_definitions):
            raise ValueError("metric definition IDs must be unique")
        period_ids = [item.period.period_id for item in self.period_populations]
        if len(period_ids) != len(set(period_ids)):
            raise ValueError("period population IDs must be unique")
        if any(not set(series.observation_ids) <= observation_ids for series in self.series):
            raise ValueError("metric series references an unknown observation")
        if any(item.metric_id not in metric_ids for item in self.rolling_windows):
            raise ValueError("rolling window references an undefined metric")
        if any(
            candidate.comparison_id not in comparison_ids for candidate in self.insight_candidates
        ):
            raise ValueError("Insight candidate references an unknown comparison")
        if any(
            candidate.trend_id is not None and candidate.trend_id not in trend_ids
            for candidate in self.insight_candidates
        ):
            raise ValueError("Insight candidate references an unknown trend")
        if any(spec.dataset_id not in dataset_ids for spec in self.chart_specs):
            raise ValueError("chart spec references an unknown dataset")
        datasets_by_id = {item.dataset_id: item for item in self.chart_datasets}
        for spec in self.chart_specs:
            dataset = datasets_by_id[spec.dataset_id]
            columns = set(dataset.columns)
            if spec.drilldown and "project_ids" not in columns:
                raise ValueError("drilldown charts must expose project_ids")
            for field in (spec.uncertainty_low_field, spec.uncertainty_high_field):
                if field is not None and field not in columns:
                    raise ValueError("chart uncertainty field is absent from its dataset")
        referenced_metrics = {
            *[item.metric_id for item in self.observations],
            *[item.metric_id for item in self.comparisons],
            *[item.metric_id for item in self.trends],
        }
        if not referenced_metrics <= metric_ids:
            raise ValueError("research analytics references an undefined metric")
        return self

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import Field

from cid_insights.contracts.base import ContractModel
from cid_insights.contracts.research_analytics import ResearchAnalyticsPayload


class AnalyticsGuardrails(ContractModel):
    minimum_projects_per_cell: int = Field(ge=1)
    minimum_periods_for_line_chart: int = Field(ge=2)
    recent_window_days: int = Field(ge=1)
    comparison_window_days: int = Field(ge=1)
    minimum_projects_per_period: int = Field(ge=1)
    minimum_analysis_coverage_per_period: float = Field(ge=0, le=1)
    balance_segment_days: int = Field(ge=1)


class TrendCoverageSegment(ContractModel):
    start: date
    end: date
    total_project_count: int = Field(ge=0)
    analyzed_project_count: int = Field(ge=0)
    analysis_coverage: float = Field(ge=0, le=1)
    minimum_analysis_coverage_met: bool


class TrendWindowCoverage(ContractModel):
    window: Literal["recent", "comparison"]
    start: date
    end: date
    total_project_count: int = Field(ge=0)
    analyzed_project_count: int = Field(ge=0)
    analysis_coverage: float = Field(ge=0, le=1)
    minimum_project_count_met: bool
    minimum_analysis_coverage_met: bool
    temporal_balance_met: bool
    segments: list[TrendCoverageSegment] = Field(min_length=1)
    eligible_for_comparison: bool


class CrossTabCell(ContractModel):
    x_value: str
    y_value: str
    count: int = Field(ge=1)
    share_of_x: float = Field(ge=0, le=1)
    eligible_for_insight: bool
    project_ids: list[str] = Field(min_length=1)


class CrossTabulation(ContractModel):
    matrix_id: str
    x_dimension: str
    y_dimension: str
    sample_size: int = Field(ge=0)
    eligible_cell_count: int = Field(ge=0)
    suppressed_cell_count: int = Field(ge=0)
    cells: list[CrossTabCell]


class AssociationRule(ContractModel):
    antecedent_dimension: str
    antecedent_value: str
    consequent_dimension: str
    consequent_value: str
    support_count: int = Field(ge=1)
    support: float = Field(ge=0, le=1)
    confidence: float = Field(ge=0, le=1)
    lift: float = Field(ge=0)
    project_ids: list[str] = Field(min_length=1)


class SimilarProject(ContractModel):
    project_id: str
    similar_project_id: str
    score: float = Field(ge=0, le=1)
    shared_signals: list[str] = Field(min_length=1)


class InsightPeriodMetrics(ContractModel):
    recent_count: int = Field(ge=0)
    previous_count: int = Field(ge=0)
    recent_sample_size: int = Field(ge=0)
    previous_sample_size: int = Field(ge=0)
    recent_share: float = Field(ge=0, le=1)
    previous_share: float = Field(ge=0, le=1)
    absolute_change: int
    share_change: float = Field(ge=-1, le=1)


class InsightCandidate(ContractModel):
    insight_id: str
    insight_type: Literal["share_change"]
    dimension: str
    value: str
    direction: Literal["increasing", "decreasing"]
    recent_start: date
    recent_end: date
    comparison_start: date
    comparison_end: date
    metrics: InsightPeriodMetrics
    strength: Literal["weak", "moderate"]
    representative_project_ids: list[str]
    limitations: list[str] = Field(min_length=1)


class AnalyticsMeta(ContractModel):
    generated_at: datetime
    source_snapshot_id: str
    source_revision: str
    data_version: str
    taxonomy_version: str
    quality_policy_version: str
    sample_size: int = Field(ge=0)
    analyzed_sample_size: int = Field(ge=0)
    limitations: list[str]


class AnalyticsPayload(ContractModel):
    schema_version: Literal["2.0"] = "2.0"
    meta: AnalyticsMeta
    guardrails: AnalyticsGuardrails
    trend_windows: list[TrendWindowCoverage]
    matrices: list[CrossTabulation]
    association_rules: list[AssociationRule]
    similar_projects: list[SimilarProject]
    insight_candidates: list[InsightCandidate]
    research: ResearchAnalyticsPayload

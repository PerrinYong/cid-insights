from __future__ import annotations

from datetime import date, datetime
from math import isclose
from typing import Literal

from pydantic import Field, model_validator

from cid_insights.contracts.analysis import AgentRun, EvidenceCollection, ProjectAnalysis
from cid_insights.contracts.base import ContractModel
from cid_insights.contracts.link_health import LinkHealthEventKind, LinkHealthStatus
from cid_insights.contracts.metrics import SimilarProject
from cid_insights.contracts.review import ReviewDisposition, ReviewResolutionKind
from cid_insights.contracts.source import IssueSeverity, ProjectStatus, SourceRecord

UsageStatus = Literal["reported", "estimated", "partial", "unavailable"]
PrimaryLinkHealthStatus = Literal[
    "not_checked",
    "reachable",
    "restricted",
    "pending_recheck",
    "confirmed_unreachable",
    "unsafe",
]
ReviewStatus = Literal[
    "not_reviewed",
    "reviewed_corrected",
    "reviewed_unchanged",
    "reviewed_unknown",
    "metadata_corrected",
]


def _validate_ratio_components(
    *,
    value: int | float,
    unit: str,
    numerator: int | None,
    denominator: int | None,
) -> None:
    if unit != "ratio":
        return
    if numerator is None or denominator is None:
        raise ValueError("ratio metrics require numerator and denominator")
    if numerator > denominator:
        raise ValueError("ratio metric numerator cannot exceed denominator")
    if denominator == 0:
        if float(value) not in {0.0, 1.0}:
            raise ValueError("empty ratio value must be zero or one")
        return
    expected_value = numerator / denominator
    if not isclose(float(value), expected_value, rel_tol=0, abs_tol=1e-12):
        raise ValueError("ratio value must reconcile numerator and denominator")


class PrimaryLinkHealth(ContractModel):
    status: PrimaryLinkHealthStatus = "not_checked"
    checked_at: datetime | None = None
    status_code: int | None = Field(default=None, ge=100, le=599)


class AnalysisReviewAudit(ContractModel):
    resolution: ReviewResolutionKind
    initial_disposition: ReviewDisposition
    resolved_at: datetime
    content_changed: bool | None = None


class CanonicalProject(ContractModel):
    project_id: str
    project_name: str
    developer_id: str
    developer_name: str
    primary_url: str
    canonical_url: str
    status: ProjectStatus
    primary_link_health: PrimaryLinkHealth = Field(default_factory=PrimaryLinkHealth)
    first_collected_on: date | None = None
    last_collected_on: date | None = None
    source_boards: list[str]
    source_records: list[SourceRecord]
    analysis_status: Literal["approved", "stale", "not_analyzed"]
    latest_analysis: ProjectAnalysis | None = None
    evidence: EvidenceCollection | None = None
    analysis_run: AgentRun | None = None
    review_audit: AnalysisReviewAudit | None = None


class CanonicalDataset(ContractModel):
    schema_version: Literal["1.0"] = "1.0"
    data_version: str
    source_snapshot_id: str
    source_revision: str
    taxonomy_version: str
    quality_policy_version: str
    link_health_snapshot_id: str | None = None
    source_snapshot_generated_at: datetime
    generated_at: datetime
    projects: list[CanonicalProject]


class ServingMeta(ContractModel):
    generated_at: datetime
    source_snapshot_generated_at: datetime | None = None
    source_snapshot_id: str
    source_revision: str
    data_version: str
    taxonomy_version: str
    quality_policy_version: str
    sample_size: int = Field(ge=0)
    analyzed_sample_size: int = Field(ge=0)
    limitations: list[str]


class ProjectListItem(ContractModel):
    project_id: str
    project_name: str
    developer_name: str
    primary_url: str
    status: ProjectStatus
    collected_on: date | None = None
    source_boards: list[str]
    one_sentence: str
    why_it_matters: str | None = None
    analysis_status: Literal["approved", "stale", "not_analyzed"]
    primary_domain: str | None = None
    primary_jtbd: str | None = None
    user_tags: list[str] = Field(default_factory=list)
    usage_contexts: list[str] = Field(default_factory=list)
    product_forms: list[str] = Field(default_factory=list)
    ai_role: str | None = None
    delivery_modes: list[str] = Field(default_factory=list)
    human_need_tags: list[str] = Field(default_factory=list)
    technical_domain_tags: list[str] = Field(default_factory=list)
    technical_layer_tags: list[str] = Field(default_factory=list)
    technology_tags: list[str] = Field(default_factory=list)
    pricing_models: list[str] = Field(default_factory=list)
    monetization_status: str | None = None
    open_source: str | None = None
    evidence_coverage: float | None = Field(default=None, ge=0, le=1)
    capability_tags: list[str] = Field(default_factory=list)
    key_takeaways: list[str] = Field(default_factory=list)
    evidence_count: int = Field(default=0, ge=0)
    inference_count: int = Field(default=0, ge=0)
    analysis_agent: str | None = None
    analysis_model: str | None = None
    analysis_prompt_version: str | None = None


class CountMetric(ContractModel):
    metric_id: str
    label: str
    value: int | float = Field(ge=0)
    numerator: int = Field(ge=0)
    denominator: int | None = Field(default=None, ge=0)
    unit: Literal["count", "ratio", "days"]

    @model_validator(mode="after")
    def ratio_matches_fraction(self) -> CountMetric:
        _validate_ratio_components(
            value=self.value,
            unit=self.unit,
            numerator=self.numerator,
            denominator=self.denominator,
        )
        return self


class DistributionItem(ContractModel):
    value: str
    label: str
    count: int = Field(ge=0)
    share: float = Field(ge=0, le=1)


class Distribution(ContractModel):
    dimension: str
    sample_size: int = Field(ge=0)
    items: list[DistributionItem]


class MonthlyCollectionPoint(ContractModel):
    month: str = Field(pattern=r"^\d{4}-\d{2}$")
    count: int = Field(ge=0)


class OverviewPayload(ContractModel):
    schema_version: Literal["1.0"] = "1.0"
    meta: ServingMeta
    metrics: list[CountMetric]
    latest_projects: list[ProjectListItem]
    highlighted_analyses: list[ProjectListItem]
    distributions: list[Distribution]
    monthly_collection: list[MonthlyCollectionPoint]


class ProjectIndexPayload(ContractModel):
    schema_version: Literal["1.0"] = "1.0"
    meta: ServingMeta
    projects: list[ProjectListItem]


class ProjectDetailSimilarity(SimilarProject):
    similar_project_name: str


class ProjectDetailPayload(ContractModel):
    schema_version: Literal["1.0"] = "1.0"
    meta: ServingMeta
    project: CanonicalProject
    similar_projects: list[ProjectDetailSimilarity] = Field(default_factory=list)


class ProjectObservationReport(ContractModel):
    report_id: str
    report_type: Literal["recent_analysis_digest"] = "recent_analysis_digest"
    title: str
    summary: str
    selection_note: str
    period_start: date | None = None
    period_end: date | None = None
    project_count: int = Field(ge=0)
    claim_count: int = Field(ge=0)
    supported_claim_count: int = Field(ge=0)
    evidence_coverage: float = Field(ge=0, le=1)
    domain_distribution: Distribution
    ai_role_distribution: Distribution
    projects: list[ProjectListItem]
    limitations: list[str]


class ReportsPayload(ContractModel):
    schema_version: Literal["1.0"] = "1.0"
    meta: ServingMeta
    minimum_projects_per_report: int = Field(ge=1)
    reports: list[ProjectObservationReport]


class AnalysisHealthMetric(ContractModel):
    metric_id: str
    label: str
    value: int | float = Field(ge=0)
    unit: Literal["count", "ratio", "seconds"]
    numerator: int | None = Field(default=None, ge=0)
    denominator: int | None = Field(default=None, ge=0)

    @model_validator(mode="after")
    def ratio_matches_fraction(self) -> AnalysisHealthMetric:
        _validate_ratio_components(
            value=self.value,
            unit=self.unit,
            numerator=self.numerator,
            denominator=self.denominator,
        )
        return self


class AnalysisRunRecord(ContractModel):
    project_id: str
    project_name: str
    completed_at: datetime
    duration_seconds: int = Field(ge=0)
    source_count: int = Field(ge=0)
    claim_count: int = Field(ge=0)
    evidence_count: int = Field(ge=0)
    snapshot_evidence_count: int | None = Field(default=None, ge=0)
    evidence_coverage: float = Field(ge=0, le=1)
    model: str
    reasoning_effort: str | None = None
    service_tier: str | None = None
    prompt_version: str
    attempt_history_available: bool = False
    attempt_count: int = Field(default=0, ge=0)
    failed_attempt_count: int = Field(default=0, ge=0)
    interrupted_attempt_count: int = Field(default=0, ge=0)
    retry_authorization_count: int = Field(default=0, ge=0)
    total_tokens: int | None = Field(default=None, ge=0)
    cost_usd: float | None = Field(default=None, ge=0)
    usage_status: UsageStatus
    review_status: ReviewStatus


class AnalysisHealthPayload(ContractModel):
    schema_version: Literal["1.0", "1.1", "1.2", "1.3"] = "1.3"
    meta: ServingMeta
    metrics: list[AnalysisHealthMetric]
    distributions: list[Distribution]
    recent_runs: list[AnalysisRunRecord]
    limitations: list[str]


class LinkHealthEventSummary(ContractModel):
    event_id: str
    kind: LinkHealthEventKind
    project_id: str
    project_name: str
    url: str
    occurred_at: datetime
    current_status: LinkHealthStatus
    consecutive_failures: int = Field(ge=0)


class ProjectLinkHealthSummary(ContractModel):
    project_id: str
    status: PrimaryLinkHealthStatus
    checked_at: datetime


class UnstructuredSourceEntry(ContractModel):
    issue_id: str
    source_id: str
    source_path: str
    line_number: int = Field(ge=1)
    severity: IssueSeverity
    code: str
    message: str = Field(max_length=1000)
    raw_markdown: str = Field(max_length=4000)
    raw_markdown_truncated: bool = False


class DataHealthPayload(ContractModel):
    schema_version: Literal["1.0", "1.1"] = "1.1"
    meta: ServingMeta
    link_health_snapshot_id: str | None = None
    metrics: list[AnalysisHealthMetric]
    project_links: list[ProjectLinkHealthSummary] = Field(default_factory=list)
    recent_link_events: list[LinkHealthEventSummary]
    unstructured_source_entries: list[UnstructuredSourceEntry] = Field(
        default_factory=list,
        max_length=50,
    )
    unstructured_source_entries_truncated: bool = False
    limitations: list[str]


class ServingVersionSnapshot(ContractModel):
    data_version: str
    generated_at: datetime
    source_snapshot_generated_at: datetime | None = None
    source_revision: str
    taxonomy_version: str
    quality_policy_version: str
    project_count: int = Field(ge=0)
    analyzed_project_count: int = Field(ge=0)
    analysis_coverage: float = Field(ge=0, le=1)
    claim_count: int = Field(ge=0)
    evidence_count: int = Field(ge=0)
    claim_evidence_coverage: float = Field(ge=0, le=1)
    evidence_snapshot_coverage: float | None = Field(default=None, ge=0, le=1)
    human_review_rate: float = Field(ge=0, le=1)
    link_check_coverage: float = Field(ge=0, le=1)


class VersionHistoryPayload(ContractModel):
    schema_version: Literal["1.0", "1.1"] = "1.1"
    current_data_version: str
    versions: list[ServingVersionSnapshot] = Field(min_length=1)
    limitations: list[str]


class PresentationModule(ContractModel):
    module_id: Literal["overview", "projects", "analytics", "reports"]
    label: str = Field(min_length=1, max_length=40)
    summary: str = Field(min_length=1, max_length=240)
    route: str = Field(pattern=r"^/")
    tasks: list[str] = Field(min_length=1, max_length=8)


class PresentationReadingLevel(ContractModel):
    level_id: Literal["quick", "deep", "research"]
    label: str = Field(min_length=1, max_length=40)
    summary: str = Field(min_length=1, max_length=240)


class PresentationPayload(ContractModel):
    schema_version: Literal["1.0"] = "1.0"
    data_version: str
    generated_at: datetime
    modules: list[PresentationModule] = Field(min_length=4, max_length=4)
    reading_levels: list[PresentationReadingLevel] = Field(min_length=3, max_length=3)
    dimension_names: dict[str, str]
    value_labels: dict[str, dict[str, str]]
    evidence_grades: dict[str, str]


class PresentationCoverageEntry(ContractModel):
    result_type: str = Field(min_length=1)
    label: str = Field(min_length=1)
    total: int = Field(ge=0)
    surfaced: int = Field(ge=0)
    surface_route: str = Field(pattern=r"^/")
    presentation: Literal["main", "deep", "research"]
    note: str = Field(min_length=1)

    @model_validator(mode="after")
    def surfaced_does_not_exceed_total(self) -> PresentationCoverageEntry:
        if self.surfaced > self.total:
            raise ValueError("presentation coverage surfaced count cannot exceed total")
        return self


class PresentationCoverageManifest(ContractModel):
    schema_version: Literal["1.0"] = "1.0"
    data_version: str
    generated_at: datetime
    complete: bool
    entries: list[PresentationCoverageEntry] = Field(min_length=1)

    @model_validator(mode="after")
    def completeness_matches_entries(self) -> PresentationCoverageManifest:
        expected = all(entry.surfaced == entry.total for entry in self.entries)
        if self.complete != expected:
            raise ValueError("presentation coverage completeness does not match entries")
        return self


class PresentationCoverageSummary(ContractModel):
    schema_version: Literal["1.0"] = "1.0"
    data_version: str
    generated_at: datetime
    complete: bool
    result_type_count: int = Field(ge=0)
    total: int = Field(ge=0)
    surfaced: int = Field(ge=0)

    @model_validator(mode="after")
    def completeness_matches_totals(self) -> PresentationCoverageSummary:
        if self.surfaced > self.total:
            raise ValueError("presentation coverage surfaced count cannot exceed total")
        if self.complete != (self.surfaced == self.total):
            raise ValueError("presentation coverage summary completeness does not match totals")
        return self


class ServingFile(ContractModel):
    path: str
    sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    byte_count: int = Field(ge=0)


class ServingManifest(ContractModel):
    schema_version: Literal["1.0"] = "1.0"
    data_version: str
    generated_at: datetime
    files: list[ServingFile]


class CurrentServingVersion(ContractModel):
    schema_version: Literal["1.0"] = "1.0"
    data_version: str
    manifest_path: str

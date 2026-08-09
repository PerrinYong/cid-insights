from __future__ import annotations

from datetime import date
from pathlib import PurePosixPath
from typing import Literal

from pydantic import AwareDatetime, Field, model_validator

from cid_insights.contracts.analysis import AgentUsage
from cid_insights.contracts.base import ContractModel

MacroReportType = Literal["weekly", "monthly", "trend", "quarterly", "topic"]
MacroPerspective = Literal[
    "business",
    "commercial",
    "social",
    "technology",
    "technology_stack",
    "cross_perspective",
]
JsonScalar = str | int | float | bool | None


class MacroInputDocument(ContractModel):
    document_type: Literal["analytics", "overview", "reports"]
    relative_path: str
    sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    byte_count: int = Field(ge=1)

    @model_validator(mode="after")
    def safe_relative_path(self) -> MacroInputDocument:
        path = PurePosixPath(self.relative_path)
        if path.is_absolute() or ".." in path.parts:
            raise ValueError("macro input document path must be a safe relative path")
        return self


class MacroInsightJob(ContractModel):
    schema_version: Literal["1.0", "1.1", "2.0"] = "1.0"
    macro_job_id: str = Field(pattern=r"^macro-job-[a-zA-Z0-9._-]+$")
    report_id: str = Field(pattern=r"^macro-report-[a-zA-Z0-9._-]+$")
    report_type: MacroReportType
    data_version: str = Field(min_length=1)
    period_start: date
    period_end: date
    topic: str | None = Field(default=None, min_length=1, max_length=160)
    prompt_version: Literal[
        "macro-insight-1.0",
        "macro-insight-1.1",
        "macro-insight-1.2",
        "macro-insight-2.0",
        "macro-insight-2.1",
        "macro-insight-2.2",
        "macro-insight-2.3",
        "macro-insight-2.4",
        "macro-insight-2.5",
    ] = "macro-insight-1.1"
    report_schema_version: Literal["1.0", "2.0"] = "1.0"
    taxonomy_version: str = Field(min_length=1)
    quality_policy_version: str = Field(min_length=1)
    input_documents: list[MacroInputDocument] = Field(min_length=2, max_length=3)
    allowed_metric_ids: list[str]
    allowed_matrix_ids: list[str]
    allowed_insight_candidate_ids: list[str]
    allowed_project_ids: list[str]
    analytics_run_id: str | None = None
    allowed_comparison_ids: list[str] = Field(default_factory=list)
    allowed_rolling_window_ids: list[str] = Field(default_factory=list)
    allowed_trend_ids: list[str] = Field(default_factory=list)
    allowed_chart_ids: list[str] = Field(default_factory=list)
    representative_project_sets: list[dict[str, JsonScalar | list[str]]] = Field(
        default_factory=list
    )
    quality_summary: dict[str, JsonScalar] = Field(default_factory=dict)
    methodology: dict[str, JsonScalar | list[str]] = Field(default_factory=dict)
    known_limitations: list[str] = Field(default_factory=list)
    output_directory: str
    triggered_via: Literal["pipeline_cli", "owner_control", "scheduled_task"]
    requested_at: AwareDatetime
    required_model: str | None = Field(default=None, min_length=1)
    required_reasoning_effort: Literal["medium"] | None = None
    required_service_tier: Literal["standard"] | None = None

    @model_validator(mode="after")
    def validate_job(self) -> MacroInsightJob:
        if self.period_end < self.period_start:
            raise ValueError("macro report period_end must not precede period_start")
        if self.report_type == "topic" and not self.topic:
            raise ValueError("topic reports require a topic")
        if self.report_type != "topic" and self.topic is not None:
            raise ValueError("only topic reports may specify a topic")
        if self.schema_version in {"1.1", "2.0"} and (
            self.required_model is None
            or self.required_reasoning_effort is None
            or self.required_service_tier is None
        ):
            raise ValueError("Macro Insight Job 1.1 requires model policy")
        if self.schema_version == "2.0":
            if self.report_schema_version != "2.0" or self.prompt_version not in {
                "macro-insight-2.0",
                "macro-insight-2.1",
                "macro-insight-2.2",
                "macro-insight-2.3",
                "macro-insight-2.4",
                "macro-insight-2.5",
            }:
                raise ValueError("Macro Insight Job 2.0 requires the V2 Prompt and report schema")
            if self.analytics_run_id is None:
                raise ValueError("Macro Insight Job 2.0 requires analytics_run_id")
            if not self.methodology or not self.known_limitations:
                raise ValueError("Macro Insight Job 2.0 requires methodology and limitations")
        if len(self.input_documents) != len(
            {document.document_type for document in self.input_documents}
        ):
            raise ValueError("macro input document types must be unique")
        for values, name in (
            (self.allowed_metric_ids, "allowed_metric_ids"),
            (self.allowed_matrix_ids, "allowed_matrix_ids"),
            (self.allowed_insight_candidate_ids, "allowed_insight_candidate_ids"),
            (self.allowed_comparison_ids, "allowed_comparison_ids"),
            (self.allowed_rolling_window_ids, "allowed_rolling_window_ids"),
            (self.allowed_trend_ids, "allowed_trend_ids"),
            (self.allowed_chart_ids, "allowed_chart_ids"),
            (self.allowed_project_ids, "allowed_project_ids"),
        ):
            if len(values) != len(set(values)):
                raise ValueError(f"{name} must be unique")
        output_path = PurePosixPath(self.output_directory)
        if output_path.is_absolute() or ".." in output_path.parts:
            raise ValueError("macro output_directory must be a safe relative path")
        return self


class MacroClaim(ContractModel):
    claim_id: str = Field(pattern=r"^macro-claim-[a-zA-Z0-9._-]+$")
    perspective: MacroPerspective
    claim_type: Literal[
        "observed_structure",
        "trend",
        "interpretation",
        "implication",
        "watch_signal",
    ]
    kind: (
        Literal["statistical_observation", "interpretation", "hypothesis", "implication"] | None
    ) = None
    headline: str = Field(min_length=4, max_length=160)
    statement: str | None = Field(default=None, min_length=20, max_length=1_200)
    statement_template: str | None = Field(default=None, min_length=20, max_length=2_000)
    metric_ids: list[str] = Field(default_factory=list)
    matrix_ids: list[str] = Field(default_factory=list)
    insight_candidate_ids: list[str] = Field(default_factory=list)
    comparison_ids: list[str] = Field(default_factory=list)
    rolling_window_ids: list[str] = Field(default_factory=list)
    trend_ids: list[str] = Field(default_factory=list)
    chart_ids: list[str] = Field(default_factory=list)
    project_ids: list[str] = Field(default_factory=list, max_length=12)
    external_evidence_ids: list[str] = Field(default_factory=list)
    evidence_grade: Literal["strong", "moderate", "watch", "insufficient"] | None = None
    alternative_explanations: list[str] = Field(default_factory=list, max_length=6)
    limitations: list[str] = Field(default_factory=list, max_length=6)
    confidence: float = Field(ge=0, le=1)
    caveats: list[str] = Field(default_factory=list, max_length=6)

    @model_validator(mode="after")
    def claim_has_statistical_support(self) -> MacroClaim:
        if not any(
            (
                self.metric_ids,
                self.matrix_ids,
                self.insight_candidate_ids,
                self.comparison_ids,
                self.rolling_window_ids,
                self.trend_ids,
            )
        ):
            raise ValueError("every macro claim requires deterministic statistical support")
        if self.statement is None and self.statement_template is None:
            raise ValueError("macro claim requires a statement or statement_template")
        return self


class MacroInsightReport(ContractModel):
    schema_version: Literal["1.0", "2.0"] = "1.0"
    report_id: str = Field(pattern=r"^macro-report-[a-zA-Z0-9._-]+$")
    macro_job_id: str = Field(pattern=r"^macro-job-[a-zA-Z0-9._-]+$")
    data_version: str = Field(min_length=1)
    generated_at: AwareDatetime
    report_type: MacroReportType
    period_start: date
    period_end: date
    topic: str | None = Field(default=None, min_length=1, max_length=160)
    title: str = Field(min_length=4, max_length=180)
    executive_summary: str = Field(min_length=40, max_length=2_000)
    data_health_summary: str | None = Field(default=None, min_length=20, max_length=1_200)
    business_findings: list[MacroClaim] = Field(min_length=1, max_length=12)
    technology_findings: list[MacroClaim] = Field(min_length=1, max_length=12)
    social_findings: list[MacroClaim] = Field(default_factory=list, max_length=8)
    cross_perspective_findings: list[MacroClaim] = Field(default_factory=list, max_length=8)
    watch_signals: list[MacroClaim] = Field(default_factory=list, max_length=8)
    counterevidence: list[MacroClaim] = Field(default_factory=list, max_length=8)
    what_to_watch_next: list[str] = Field(default_factory=list, max_length=8)
    limitations: list[str] = Field(min_length=1, max_length=12)
    review_status: Literal["needs_review", "approved", "rejected"] = "needs_review"

    @model_validator(mode="after")
    def validate_report(self) -> MacroInsightReport:
        if self.period_end < self.period_start:
            raise ValueError("macro report period_end must not precede period_start")
        claims = [
            *self.business_findings,
            *self.technology_findings,
            *self.social_findings,
            *self.cross_perspective_findings,
            *self.watch_signals,
            *self.counterevidence,
        ]
        claim_ids = [claim.claim_id for claim in claims]
        if len(claim_ids) != len(set(claim_ids)):
            raise ValueError("macro claim_id must be unique within a report")
        business_perspectives = {"business", "commercial"}
        if not any(claim.perspective in business_perspectives for claim in self.business_findings):
            raise ValueError("business findings require a business or commercial perspective")
        technology_perspectives = {"technology", "technology_stack"}
        if not any(
            claim.perspective in technology_perspectives for claim in self.technology_findings
        ):
            raise ValueError("technology findings require a technology perspective")
        if self.schema_version == "2.0":
            if self.data_health_summary is None or not self.what_to_watch_next:
                raise ValueError("Macro Insight Report 2.0 requires data health and watch items")
            for claim in claims:
                if (
                    claim.kind is None
                    or claim.statement_template is None
                    or claim.evidence_grade is None
                ):
                    raise ValueError(
                        "Macro Insight Report 2.0 requires typed claims, templates, "
                        "and evidence grades"
                    )
        return self


class MacroInsightReview(ContractModel):
    """Immutable Owner decision for one exact promoted macro report bundle."""

    schema_version: Literal["1.0"] = "1.0"
    report_id: str = Field(pattern=r"^macro-report-[a-zA-Z0-9._-]+$")
    decision: Literal["approved", "rejected"]
    reviewer: str = Field(min_length=1, max_length=160)
    decided_at: AwareDatetime
    report_bundle_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    note: str | None = Field(default=None, max_length=2_000)


class MacroStatisticReference(ContractModel):
    statistic_reference_id: str = Field(pattern=r"^stat-ref-[a-zA-Z0-9._-]+$")
    source_document_type: Literal["analytics", "overview", "reports"]
    source_kind: Literal[
        "metric",
        "matrix",
        "insight_candidate",
        "comparison",
        "rolling_window",
        "trend",
        "chart",
    ]
    source_id: str
    field_path: str = Field(min_length=1, max_length=240)
    observed_value: JsonScalar


class MacroClaimEvidence(ContractModel):
    claim_id: str = Field(pattern=r"^macro-claim-[a-zA-Z0-9._-]+$")
    statistic_reference_ids: list[str] = Field(min_length=1)
    project_ids: list[str] = Field(default_factory=list, max_length=12)


class MacroEvidenceMap(ContractModel):
    schema_version: Literal["1.0"] = "1.0"
    report_id: str = Field(pattern=r"^macro-report-[a-zA-Z0-9._-]+$")
    statistics: list[MacroStatisticReference] = Field(min_length=1)
    claims: list[MacroClaimEvidence] = Field(min_length=1)

    @model_validator(mode="after")
    def references_are_unique_and_resolved(self) -> MacroEvidenceMap:
        statistic_ids = [item.statistic_reference_id for item in self.statistics]
        if len(statistic_ids) != len(set(statistic_ids)):
            raise ValueError("statistic_reference_id must be unique")
        claim_ids = [item.claim_id for item in self.claims]
        if len(claim_ids) != len(set(claim_ids)):
            raise ValueError("claim evidence entries must be unique")
        known_statistics = set(statistic_ids)
        referenced_statistics = {
            reference_id for claim in self.claims for reference_id in claim.statistic_reference_ids
        }
        missing = sorted(referenced_statistics - known_statistics)
        if missing:
            raise ValueError(f"unresolved statistic references: {', '.join(missing)}")
        return self


class MacroAgentRun(ContractModel):
    schema_version: Literal["1.0", "1.1", "2.0"] = "1.0"
    macro_job_id: str = Field(pattern=r"^macro-job-[a-zA-Z0-9._-]+$")
    report_id: str = Field(pattern=r"^macro-report-[a-zA-Z0-9._-]+$")
    data_version: str = Field(min_length=1)
    agent: Literal["codex", "chatgpt"]
    model: str = Field(min_length=1)
    execution_surface: Literal[
        "codex_cli",
        "chatgpt_desktop_session",
        "chatgpt_desktop_scheduled_task",
    ]
    reasoning_effort: Literal[
        "none",
        "minimal",
        "low",
        "medium",
        "high",
        "xhigh",
        "max",
        "ultra",
    ]
    service_tier: Literal["standard", "fast"] | None = None
    orchestration_prompt: str = Field(min_length=1)
    prompt_version: Literal[
        "macro-insight-1.0",
        "macro-insight-1.1",
        "macro-insight-1.2",
        "macro-insight-2.0",
        "macro-insight-2.1",
        "macro-insight-2.2",
        "macro-insight-2.3",
        "macro-insight-2.4",
        "macro-insight-2.5",
    ] = "macro-insight-1.1"
    report_schema_version: Literal["1.0", "2.0"] = "1.0"
    started_at: AwareDatetime
    completed_at: AwareDatetime
    status: Literal["success", "needs_review", "failed"]
    usage: AgentUsage = Field(default_factory=AgentUsage)

    @model_validator(mode="after")
    def completion_follows_start(self) -> MacroAgentRun:
        if self.completed_at < self.started_at:
            raise ValueError("completed_at must not precede started_at")
        if self.schema_version in {"1.1", "2.0"} and self.service_tier is None:
            raise ValueError("Macro Agent Run 1.1 requires service_tier")
        return self


class MacroInsightBundle(ContractModel):
    job: MacroInsightJob
    report: MacroInsightReport
    evidence: MacroEvidenceMap
    run: MacroAgentRun

    @model_validator(mode="after")
    def validate_relations(self) -> MacroInsightBundle:
        if (
            len(
                {
                    self.job.macro_job_id,
                    self.report.macro_job_id,
                    self.run.macro_job_id,
                }
            )
            != 1
        ):
            raise ValueError("macro_job_id must match across the macro bundle")
        if (
            len(
                {
                    self.job.report_id,
                    self.report.report_id,
                    self.evidence.report_id,
                    self.run.report_id,
                }
            )
            != 1
        ):
            raise ValueError("report_id must match across the macro bundle")
        if self.job.schema_version in {"1.1", "2.0"} and (
            self.run.model != self.job.required_model
            or self.run.reasoning_effort != self.job.required_reasoning_effort
            or self.run.service_tier != self.job.required_service_tier
        ):
            raise ValueError("macro Agent run must match the Job model policy")
        if (
            len(
                {
                    self.job.data_version,
                    self.report.data_version,
                    self.run.data_version,
                }
            )
            != 1
        ):
            raise ValueError("data_version must match across the macro bundle")
        if (
            self.job.report_type != self.report.report_type
            or self.job.period_start != self.report.period_start
            or self.job.period_end != self.report.period_end
            or self.job.topic != self.report.topic
        ):
            raise ValueError("macro report scope must match the job")
        if (
            self.run.prompt_version != self.job.prompt_version
            or self.run.report_schema_version != self.job.report_schema_version
        ):
            raise ValueError("macro Agent run versions must match the job")

        claims = [
            *self.report.business_findings,
            *self.report.technology_findings,
            *self.report.social_findings,
            *self.report.cross_perspective_findings,
            *self.report.watch_signals,
            *self.report.counterevidence,
        ]
        claim_ids = {claim.claim_id for claim in claims}
        evidence_claim_ids = {claim.claim_id for claim in self.evidence.claims}
        if claim_ids != evidence_claim_ids:
            raise ValueError("every macro claim requires exactly one evidence mapping")

        metric_ids = {metric_id for claim in claims for metric_id in claim.metric_ids}
        matrix_ids = {matrix_id for claim in claims for matrix_id in claim.matrix_ids}
        candidate_ids = {
            candidate_id for claim in claims for candidate_id in claim.insight_candidate_ids
        }
        comparison_ids = {
            comparison_id for claim in claims for comparison_id in claim.comparison_ids
        }
        rolling_window_ids = {
            rolling_window_id for claim in claims for rolling_window_id in claim.rolling_window_ids
        }
        trend_ids = {trend_id for claim in claims for trend_id in claim.trend_ids}
        chart_ids = {chart_id for claim in claims for chart_id in claim.chart_ids}
        project_ids = {project_id for claim in claims for project_id in claim.project_ids}
        project_ids.update(
            project_id for evidence in self.evidence.claims for project_id in evidence.project_ids
        )
        if not metric_ids <= set(self.job.allowed_metric_ids):
            raise ValueError("macro report references a metric outside the job input")
        if not matrix_ids <= set(self.job.allowed_matrix_ids):
            raise ValueError("macro report references a matrix outside the job input")
        if not candidate_ids <= set(self.job.allowed_insight_candidate_ids):
            raise ValueError("macro report references an insight candidate outside the job input")
        if not comparison_ids <= set(self.job.allowed_comparison_ids):
            raise ValueError("macro report references a comparison outside the job input")
        if not rolling_window_ids <= set(self.job.allowed_rolling_window_ids):
            raise ValueError("macro report references a rolling window outside the job input")
        if not trend_ids <= set(self.job.allowed_trend_ids):
            raise ValueError("macro report references a trend outside the job input")
        if not chart_ids <= set(self.job.allowed_chart_ids):
            raise ValueError("macro report references a chart outside the job input")
        if not project_ids <= set(self.job.allowed_project_ids):
            raise ValueError("macro report references a project outside the job input")
        return self

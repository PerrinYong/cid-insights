from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Literal

from pydantic import Field, model_validator

from cid_insights.contracts.base import ContractModel


class QualityBlockingRules(ContractModel):
    schema_valid: bool
    project_identity_matches: bool
    all_claim_evidence_resolves: bool
    primary_domain_is_controlled: bool


class ReviewThresholds(ContractModel):
    analysis_confidence_below: float = Field(ge=0, le=1)
    evidence_coverage_below: float = Field(ge=0, le=1)
    homepage_feature_requires_review: bool
    conflicting_official_sources_require_review: bool


class TrendGuardrails(ContractModel):
    minimum_projects_per_cell: int = Field(ge=1)
    minimum_periods_for_line_chart: int = Field(ge=2)
    default_recent_window_days: int = Field(ge=1)
    default_comparison_window_days: int = Field(ge=1)
    minimum_analysis_coverage_per_period: float = Field(default=0.1, ge=0, le=1)
    balance_segment_days: int = Field(default=30, ge=1)
    formal_analysis_coverage: float = Field(default=0.9, ge=0, le=1)
    confidence_level: float = Field(default=0.95, gt=0, lt=1)
    false_discovery_rate: float = Field(default=0.05, gt=0, lt=1)
    minimum_complete_periods: int = Field(default=8, ge=3)
    minimum_material_effect_pp: float = Field(default=5.0, ge=0)


class PublicationGuardrails(ContractModel):
    minimum_projects_per_digest: int = Field(ge=1)
    maximum_projects_per_digest: int = Field(ge=1)

    @model_validator(mode="after")
    def maximum_covers_minimum(self) -> PublicationGuardrails:
        if self.maximum_projects_per_digest < self.minimum_projects_per_digest:
            raise ValueError(
                "maximum_projects_per_digest must be greater than or equal to "
                "minimum_projects_per_digest"
            )
        return self


class AnalysisProvenancePolicy(ContractModel):
    eligible_agents: list[Literal["codex", "chatgpt"]] = Field(min_length=1)
    minimum_model_family: str = Field(min_length=1)
    minimum_analysis_schema_version: Literal["2.0", "2.1", "2.2"] = "2.0"


class QualityPolicy(ContractModel):
    version: str
    blocking: QualityBlockingRules
    review_thresholds: ReviewThresholds
    trend_guardrails: TrendGuardrails
    publication_guardrails: PublicationGuardrails
    analysis_provenance: AnalysisProvenancePolicy


class TaxonomyRules(ContractModel):
    primary_domain_count: int = Field(ge=1)
    secondary_domain_max: int = Field(ge=0)
    capability_tags_min: int = Field(ge=0)
    capability_tags_max: int = Field(ge=1)
    new_terms_require_review: bool


class Taxonomy(ContractModel):
    version: str
    status: str
    dimensions: dict[str, list[str]]
    rules: TaxonomyRules


class CheckStatus(str, Enum):
    PASSED = "passed"
    REVIEW = "review"
    FAILED = "failed"


class QualityCheck(ContractModel):
    check_id: str
    status: CheckStatus
    message: str


class ReviewDisposition(str, Enum):
    APPROVED = "approved"
    REVIEW_REQUIRED = "review_required"
    REJECTED = "rejected"


ReviewResolutionKind = Literal["requeue_after_review", "metadata_correction"]


class AutomatedReviewDecision(ContractModel):
    schema_version: Literal["1.0"] = "1.0"
    job_id: str
    run_id: str
    project_id: str
    disposition: ReviewDisposition
    created_at: datetime
    checks: list[QualityCheck] = Field(min_length=1)
    reasons: list[str] = Field(default_factory=list)
    bundle_sha256: str | None = Field(default=None, pattern=r"^[a-f0-9]{64}$")


class HumanReviewResolution(ContractModel):
    schema_version: Literal["1.0"] = "1.0"
    job_id: str
    run_id: str
    project_id: str
    resolution: ReviewResolutionKind = "requeue_after_review"
    reviewer_note: str = Field(min_length=1)
    initial_disposition: ReviewDisposition
    initial_reasons: list[str] = Field(default_factory=list)
    initial_bundle_sha256: str | None = Field(default=None, pattern=r"^[a-f0-9]{64}$")
    resolved_bundle_sha256: str | None = Field(default=None, pattern=r"^[a-f0-9]{64}$")
    content_changed: bool | None = None
    resolved_at: datetime

    @model_validator(mode="after")
    def resolution_matches_initial_disposition(self) -> HumanReviewResolution:
        if (
            self.resolution == "requeue_after_review"
            and self.initial_disposition is ReviewDisposition.APPROVED
        ):
            raise ValueError(
                "requeue_after_review requires an initial review_required or rejected disposition"
            )
        if (
            self.resolution == "metadata_correction"
            and self.initial_disposition is not ReviewDisposition.APPROVED
        ):
            raise ValueError("metadata_correction requires an initial approved disposition")
        return self


class AnalysisProcessingSummary(ContractModel):
    schema_version: Literal["1.0"] = "1.0"
    run_id: str
    processed_at: datetime
    approved_count: int = Field(ge=0)
    classification_only_count: int = Field(default=0, ge=0)
    review_required_count: int = Field(ge=0)
    rejected_count: int = Field(ge=0)
    pending_count: int = Field(ge=0)

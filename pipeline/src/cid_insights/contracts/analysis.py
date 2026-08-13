from __future__ import annotations

from datetime import date, datetime
from enum import Enum
from pathlib import Path, PurePosixPath
from typing import Literal

from pydantic import AwareDatetime, Field, HttpUrl, model_validator

from cid_insights.contracts.base import ContractModel
from cid_insights.contracts.research import ResearchAttemptLedger
from cid_insights.contracts.review import HumanReviewResolution


class EvidenceStrength(str, Enum):
    EXPLICIT = "explicit"
    STRONG = "strong"
    SUPPORTING = "supporting"


class ClaimKind(str, Enum):
    SOURCE_FACT = "source_fact"
    CODE_FACT = "code_fact"
    STRUCTURED_EXTRACTION = "structured_extraction"
    REASONED_INFERENCE = "reasoned_inference"
    EDITORIAL_INTERPRETATION = "editorial_interpretation"


class AIRole(str, Enum):
    NONE = "none"
    ASSISTIVE = "assistive"
    CORE = "core"
    AGENTIC = "agentic"
    UNKNOWN = "unknown"


class ConfidenceValue(ContractModel):
    value: float = Field(ge=0, le=1)
    rationale: str = Field(min_length=1, max_length=300)


class SourceRecordInput(ContractModel):
    name: str = Field(min_length=1)
    description: str
    developer: str = Field(min_length=1)
    project_url: HttpUrl | None = None
    github_url: HttpUrl | None = None
    source_board: str
    collected_on: date | None = None


class PriorAnalysisReference(ContractModel):
    analysis_id: str = Field(pattern=r"^analysis-[a-zA-Z0-9._-]+$")
    schema_version: Literal["2.0", "2.1", "2.2"]
    bundle_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    input_directory: Literal["input/prior-analysis"] = "input/prior-analysis"


class PriorSemanticAnchor(ContractModel):
    anchor_id: str = Field(pattern=r"^anchor-[a-f0-9]{16}$")
    prior_path: str = Field(min_length=1, max_length=300)
    statement_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")


class AnalysisJob(ContractModel):
    schema_version: Literal["1.0", "1.1", "1.2", "1.3", "1.4", "1.5", "1.6", "1.7", "1.8"] = "1.1"
    job_id: str = Field(pattern=r"^[a-zA-Z0-9._-]+$")
    run_id: str = Field(pattern=r"^[a-zA-Z0-9._-]+$")
    project_id: str = Field(pattern=r"^project-[a-zA-Z0-9._-]+$")
    required_analysis_id: str | None = Field(default=None, pattern=r"^analysis-[a-zA-Z0-9._-]+$")
    source_fingerprint: str = Field(pattern=r"^[a-f0-9]{64}$")
    reason: Literal[
        "project_added",
        "material_description_changed",
        "status_changed",
        "primary_url_changed",
        "link_unreachable",
        "manual_review",
        "historical_backfill",
        "perspective_upgrade",
        "content_quality_refresh",
    ]
    source_record: SourceRecordInput
    research_targets: list[
        Literal[
            "upstream_record",
            "project_homepage",
            "github_readme",
            "official_documentation",
            "app_store",
            "developer_blog",
            "repository_metadata",
        ]
    ] = Field(min_length=1)
    required_schema: Literal[
        "project-analysis-2.0",
        "project-analysis-2.1",
        "project-analysis-2.2",
    ] = "project-analysis-2.0"
    prompt_version: str = "project-research-2.0"
    evidence_snapshot_requirement: Literal["optional", "required"] = "optional"
    taxonomy_version: str
    output_directory: str
    trigger_mode: (
        Literal[
            "incremental_change",
            "incremental_queue",
            "specified_projects",
            "content_quality_refresh",
        ]
        | None
    ) = None
    triggered_via: Literal["pipeline_cli", "owner_control", "scheduled_task"] | None = None
    requested_at: AwareDatetime | None = None
    required_model: str | None = Field(default=None, min_length=1)
    required_reasoning_effort: Literal["medium"] | None = None
    required_service_tier: Literal["standard"] | None = None
    analysis_mode: (
        Literal["full_research", "perspective_upgrade", "content_quality_refresh"] | None
    ) = None
    prior_analysis: PriorAnalysisReference | None = None
    prior_semantic_anchors: list[PriorSemanticAnchor] = Field(default_factory=list)
    required_content_quality_policy: Literal["content-quality-refresh-1.7"] | None = None

    @model_validator(mode="after")
    def versioned_trigger_metadata(self) -> AnalysisJob:
        if self.schema_version == "1.2" and (
            self.trigger_mode is None or self.triggered_via is None or self.requested_at is None
        ):
            raise ValueError("Analysis Job 1.2 requires complete trigger metadata")
        if self.schema_version in {"1.3", "1.4", "1.5", "1.6", "1.7", "1.8"} and (
            self.trigger_mode is None
            or self.triggered_via is None
            or self.requested_at is None
            or self.required_model is None
            or self.required_reasoning_effort is None
            or self.required_service_tier is None
        ):
            raise ValueError("Analysis Job 1.3+ requires trigger metadata and model policy")
        if self.schema_version in {"1.4", "1.5", "1.6", "1.7", "1.8"}:
            if self.analysis_mode is None:
                raise ValueError("Analysis Job 1.4+ requires analysis_mode")
            if self.analysis_mode == "perspective_upgrade" and self.prior_analysis is None:
                raise ValueError("perspective upgrade requires a prior analysis reference")
            if self.analysis_mode == "content_quality_refresh" and self.prior_analysis is None:
                raise ValueError("content quality refresh requires a prior analysis reference")
            if self.analysis_mode == "full_research" and self.prior_analysis is not None:
                raise ValueError("full research must not reference a prior analysis")
        if self.schema_version in {"1.6", "1.7", "1.8"} and self.required_analysis_id is None:
            raise ValueError("Analysis Job 1.6+ requires required_analysis_id")
        if (
            self.schema_version in {"1.7", "1.8"}
            and self.analysis_mode == "content_quality_refresh"
        ):
            if not self.prior_semantic_anchors:
                raise ValueError("Analysis Job 1.7 content refresh requires prior semantic anchors")
            anchor_ids = [anchor.anchor_id for anchor in self.prior_semantic_anchors]
            if len(anchor_ids) != len(set(anchor_ids)):
                raise ValueError("prior semantic anchor IDs must be unique")
        if (
            self.schema_version == "1.8"
            and self.analysis_mode == "content_quality_refresh"
            and self.required_content_quality_policy is None
        ):
            raise ValueError("Analysis Job 1.8 content refresh requires a content quality policy")
        return self


class ProjectIdentity(ContractModel):
    project_name: str
    developer_name: str
    primary_url: HttpUrl | None = None
    repository_url: HttpUrl | None = None


class EditorialContent(ContractModel):
    one_sentence: str = Field(min_length=20, max_length=180)
    short_summary: str = Field(min_length=40, max_length=500)
    why_it_matters: str = Field(min_length=20, max_length=500)
    key_takeaways: list[str] = Field(min_length=1, max_length=4)


class ProblemModel(ContractModel):
    target_users: list[str] = Field(min_length=1, max_length=4)
    usage_contexts: list[str] = Field(min_length=1, max_length=5)
    jobs_to_be_done: list[str] = Field(min_length=1, max_length=4)
    pain_points: list[str] = Field(min_length=1, max_length=5)
    existing_alternatives: list[str] = Field(default_factory=list, max_length=5)


class ProductModel(ContractModel):
    product_forms: list[str] = Field(min_length=1, max_length=4)
    platforms: list[str] = Field(default_factory=list, max_length=6)
    core_capabilities: list[str] = Field(min_length=1, max_length=6)
    workflow: list[str] = Field(min_length=1, max_length=8)
    ai_role: AIRole
    delivery_mode: list[str] = Field(default_factory=list, max_length=4)
    privacy_characteristics: list[str] = Field(default_factory=list, max_length=4)


class Differentiation(ContractModel):
    distinctive_points: list[str] = Field(default_factory=list, max_length=5)
    tradeoffs: list[str] = Field(default_factory=list, max_length=5)
    limitations: list[str] = Field(default_factory=list, max_length=5)
    comparable_projects: list[str] = Field(default_factory=list, max_length=5)


class TechnologyFact(ContractModel):
    name: str
    category: str
    evidence_ids: list[str] = Field(min_length=1)


class TechnologyInference(ContractModel):
    name: str
    category: str
    confidence: ConfidenceValue
    evidence_ids: list[str] = Field(min_length=1)


class BusinessPerspective(ContractModel):
    value_proposition: str = Field(min_length=1, max_length=500)
    real_world_problem: str | None = Field(default=None, min_length=1, max_length=500)
    demand_origins: list[str] = Field(default_factory=list, max_length=5)
    adoption_drivers: list[str] = Field(default_factory=list, max_length=5)
    retention_mechanisms: list[str] = Field(default_factory=list, max_length=5)
    distribution_channels: list[str] = Field(default_factory=list, max_length=5)
    business_risks: list[str] = Field(default_factory=list, max_length=5)


class CommercialModel(ContractModel):
    monetization_status: Literal[
        "commercial",
        "pre_commercial",
        "non_commercial",
        "unknown",
    ]
    revenue_logic: list[str] = Field(default_factory=list, max_length=4)
    pricing_strategy: list[str] = Field(default_factory=list, max_length=4)
    cost_drivers: list[str] = Field(default_factory=list, max_length=5)
    scalability_constraints: list[str] = Field(default_factory=list, max_length=5)


class TechnicalImplementation(ContractModel):
    architecture_summary: str = Field(min_length=1, max_length=500)
    technical_problem: str | None = Field(default=None, min_length=1, max_length=500)
    system_components: list[str] = Field(default_factory=list, max_length=8)
    data_and_storage: list[str] = Field(default_factory=list, max_length=6)
    ai_implementation: list[str] = Field(default_factory=list, max_length=6)
    deployment_and_infrastructure: list[str] = Field(default_factory=list, max_length=6)
    integrations: list[str] = Field(default_factory=list, max_length=6)
    implementation_constraints: list[str] = Field(default_factory=list, max_length=5)


class BusinessAndTechnology(ContractModel):
    open_source: Literal["yes", "no", "partial", "unknown"]
    pricing_model: list[str] = Field(default_factory=list, max_length=4)
    technology_facts: list[TechnologyFact] = Field(default_factory=list)
    technology_inferences: list[TechnologyInference] = Field(default_factory=list)
    business_perspective: BusinessPerspective | None = None
    commercial_model: CommercialModel | None = None
    technical_implementation: TechnicalImplementation | None = None


class TaxonomySelection(ContractModel):
    primary_domain: str
    secondary_domains: list[str] = Field(default_factory=list, max_length=2)
    primary_jtbd: str
    capability_tags: list[str] = Field(min_length=1, max_length=6)
    user_tags: list[str] = Field(min_length=1, max_length=4)
    technology_tags: list[str] = Field(default_factory=list, max_length=8)
    human_need_tags: list[str] = Field(default_factory=list, max_length=4)
    technical_domain_tags: list[str] = Field(default_factory=list, max_length=4)
    technical_layer_tags: list[str] = Field(default_factory=list, max_length=4)
    taxonomy_suggestions: list[str] = Field(default_factory=list, max_length=4)


class Claim(ContractModel):
    claim_id: str = Field(pattern=r"^claim-[a-zA-Z0-9._-]+$")
    kind: ClaimKind
    statement: str = Field(min_length=4, max_length=500)
    evidence_ids: list[str] = Field(default_factory=list)
    confidence: float = Field(ge=0, le=1)

    @model_validator(mode="after")
    def facts_require_evidence(self) -> Claim:
        if (
            self.kind
            in {
                ClaimKind.SOURCE_FACT,
                ClaimKind.CODE_FACT,
                ClaimKind.STRUCTURED_EXTRACTION,
            }
            and not self.evidence_ids
        ):
            raise ValueError("fact claims require at least one evidence_id")
        return self


class AnalysisQuality(ContractModel):
    analysis_confidence: float = Field(ge=0, le=1)
    evidence_coverage: float = Field(ge=0, le=1)
    unknown_fields: list[str] = Field(default_factory=list)
    review_required: bool
    review_reasons: list[str] = Field(default_factory=list)


class ContentQualityFact(ContractModel):
    statement: str = Field(min_length=4, max_length=500)
    evidence_ids: list[str] = Field(min_length=1)


class AtomicEvidenceSupport(ContractModel):
    evidence_id: str
    excerpt_quote: str = Field(min_length=2, max_length=300)


class ClaimAtomicFact(ContractModel):
    statement: str = Field(min_length=4, max_length=500)
    supports: list[AtomicEvidenceSupport] = Field(min_length=1)


class ClaimEvidenceResolution(ContractModel):
    claim_id: str = Field(pattern=r"^claim-[a-zA-Z0-9._-]+$")
    atomic_facts: list[ContentQualityFact | ClaimAtomicFact] = Field(min_length=1)


class UserVisibleFactCoverage(ContractModel):
    path: str = Field(min_length=4, max_length=300)
    statement: str = Field(min_length=4, max_length=500)
    claim_ids: list[str] = Field(min_length=1)


class PriorSemanticAnchorResolution(ContractModel):
    anchor_id: str = Field(pattern=r"^anchor-[a-f0-9]{16}$")
    disposition: Literal["preserved", "removed"]
    new_paths: list[str] = Field(default_factory=list)
    removal_reason: Literal["evidence_conflict", "source_changed", "prior_error"] | None = None
    note: str | None = Field(default=None, min_length=4, max_length=500)

    @model_validator(mode="after")
    def disposition_has_required_details(self) -> PriorSemanticAnchorResolution:
        if self.disposition == "preserved" and not self.new_paths:
            raise ValueError("preserved prior semantic anchors require new_paths")
        if self.disposition == "removed" and (
            self.removal_reason is None or self.note is None or self.new_paths
        ):
            raise ValueError("removed prior semantic anchors require a reason and note only")
        return self


class ContentQualitySemanticChecks(ContractModel):
    project_identity_consistent: bool
    source_description_preserved: bool
    specific_user_task_or_scenario: bool
    specific_product_capability_or_workflow: bool
    specific_problem_or_outcome: bool
    no_cross_project_content: bool
    no_unsupported_fact: bool
    no_generic_filler: bool
    one_sentence_syntax_is_natural: bool
    brief_consistent_with_analysis: bool
    # These declarations were added after the initial policy. They remain optional
    # only so immutable historical self-reviews can still be read; the validator
    # below requires the fields selected by the review's recorded policy.
    free_text_uses_natural_project_specific_language: bool | None = None
    free_text_has_no_taxonomy_placeholders: bool | None = None
    user_visible_conclusions_use_natural_chinese: bool | None = None
    free_text_has_no_internal_status_literals: bool | None = None
    one_sentence_does_not_default_to_audience_template: bool | None = None
    prior_supported_semantic_concepts_preserved: bool | None = None
    one_sentence_uses_assigned_editorial_angle: bool | None = None
    one_sentence_avoids_project_name_ba_jiang_default: bool | None = None


class ContentQualitySelfReview(ContractModel):
    """Agent-authored semantic self-review; its truth is not inferred by the program."""

    schema_version: Literal["1.0", "1.1", "1.2", "1.3"] = "1.0"
    policy_version: Literal[
        "content-quality-refresh-1.0",
        "content-quality-refresh-1.1",
        "content-quality-refresh-1.2",
        "content-quality-refresh-1.3",
        "content-quality-refresh-1.4",
        "content-quality-refresh-1.5",
        "content-quality-refresh-1.6",
        "content-quality-refresh-1.7",
    ] = "content-quality-refresh-1.3"
    project_id: str = Field(pattern=r"^project-[a-zA-Z0-9._-]+$")
    prior_analysis_id: str = Field(pattern=r"^analysis-[a-zA-Z0-9._-]+$")
    new_analysis_id: str = Field(pattern=r"^analysis-[a-zA-Z0-9._-]+$")
    fact_inventory: list[ContentQualityFact] = Field(min_length=1)
    claim_evidence_resolutions: list[ClaimEvidenceResolution] = Field(default_factory=list)
    user_visible_fact_coverage: list[UserVisibleFactCoverage] = Field(default_factory=list)
    prior_anchor_resolutions: list[PriorSemanticAnchorResolution] = Field(default_factory=list)
    rewritten_fields: list[str] = Field(default_factory=list)
    preserved_fields: list[str] = Field(default_factory=list)
    unknown_boundaries: list[str] = Field(default_factory=list)
    checks: ContentQualitySemanticChecks
    decision: Literal["pass", "needs_repair"]
    notes: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def decision_matches_agent_declarations(self) -> ContentQualitySelfReview:
        if self.policy_version in {
            "content-quality-refresh-1.4",
            "content-quality-refresh-1.5",
        } and self.schema_version not in {"1.1", "1.2"}:
            raise ValueError("content quality policy 1.4+ requires self-review schema 1.1")
        if self.policy_version == "content-quality-refresh-1.6" and self.schema_version != "1.2":
            raise ValueError("content quality policy 1.6 requires self-review schema 1.2")
        if self.policy_version == "content-quality-refresh-1.7" and self.schema_version != "1.3":
            raise ValueError("content quality policy 1.7 requires self-review schema 1.3")
        if self.policy_version in {
            "content-quality-refresh-1.6",
            "content-quality-refresh-1.7",
        } and (not self.claim_evidence_resolutions or not self.user_visible_fact_coverage):
            raise ValueError(
                "content quality policy 1.6 requires structured claim and "
                "user-visible fact coverage"
            )
        required_fields = [
            "project_identity_consistent",
            "source_description_preserved",
            "specific_user_task_or_scenario",
            "specific_product_capability_or_workflow",
            "specific_problem_or_outcome",
            "no_cross_project_content",
            "no_unsupported_fact",
            "no_generic_filler",
            "one_sentence_syntax_is_natural",
            "brief_consistent_with_analysis",
        ]
        if self.policy_version in {
            "content-quality-refresh-1.1",
            "content-quality-refresh-1.2",
            "content-quality-refresh-1.3",
            "content-quality-refresh-1.4",
            "content-quality-refresh-1.5",
            "content-quality-refresh-1.6",
            "content-quality-refresh-1.7",
        }:
            required_fields.extend(
                [
                    "free_text_uses_natural_project_specific_language",
                    "free_text_has_no_taxonomy_placeholders",
                    "one_sentence_does_not_default_to_audience_template",
                    "prior_supported_semantic_concepts_preserved",
                ]
            )
        if self.policy_version in {
            "content-quality-refresh-1.2",
            "content-quality-refresh-1.3",
            "content-quality-refresh-1.4",
            "content-quality-refresh-1.5",
            "content-quality-refresh-1.6",
            "content-quality-refresh-1.7",
        }:
            required_fields.extend(
                [
                    "one_sentence_uses_assigned_editorial_angle",
                    "one_sentence_avoids_project_name_ba_jiang_default",
                ]
            )
        if self.policy_version in {
            "content-quality-refresh-1.3",
            "content-quality-refresh-1.4",
            "content-quality-refresh-1.5",
            "content-quality-refresh-1.6",
            "content-quality-refresh-1.7",
        }:
            required_fields.extend(
                [
                    "user_visible_conclusions_use_natural_chinese",
                    "free_text_has_no_internal_status_literals",
                ]
            )
        missing_fields = [
            field_name for field_name in required_fields if getattr(self.checks, field_name) is None
        ]
        if missing_fields:
            raise ValueError(
                "content quality policy requires semantic declarations: "
                + ", ".join(missing_fields)
            )
        declared_checks = [getattr(self.checks, field_name) for field_name in required_fields]
        if self.decision == "pass" and not all(declared_checks):
            raise ValueError("a passing content quality self-review requires all declarations")
        return self


class ProjectAnalysis(ContractModel):
    schema_version: Literal["2.0", "2.1", "2.2"] = "2.0"
    analysis_id: str = Field(pattern=r"^analysis-[a-zA-Z0-9._-]+$")
    project_id: str = Field(pattern=r"^project-[a-zA-Z0-9._-]+$")
    analyzed_at: datetime
    identity: ProjectIdentity
    editorial: EditorialContent
    problem_model: ProblemModel
    product_model: ProductModel
    differentiation: Differentiation
    business_and_technology: BusinessAndTechnology
    taxonomy: TaxonomySelection
    claims: list[Claim] = Field(min_length=1)
    quality: AnalysisQuality

    @model_validator(mode="after")
    def versioned_perspectives(self) -> ProjectAnalysis:
        if self.schema_version in {"2.1", "2.2"}:
            perspectives = self.business_and_technology
            if (
                perspectives.business_perspective is None
                or perspectives.commercial_model is None
                or perspectives.technical_implementation is None
            ):
                raise ValueError(
                    "Project Analysis 2.1 requires business, commercial, and "
                    "technical implementation perspectives"
                )
        if self.schema_version == "2.2":
            business = self.business_and_technology.business_perspective
            technical = self.business_and_technology.technical_implementation
            if business is None or technical is None:
                raise ValueError(
                    "Project Analysis 2.2 requires business and technical perspectives"
                )
            if business.real_world_problem is None or not business.demand_origins:
                raise ValueError(
                    "Project Analysis 2.2 requires a real-world problem and demand origins"
                )
            if technical.technical_problem is None:
                raise ValueError("Project Analysis 2.2 requires a technical problem")
            taxonomy = self.taxonomy
            if (
                not taxonomy.human_need_tags
                or not taxonomy.technical_domain_tags
                or not taxonomy.technical_layer_tags
            ):
                raise ValueError(
                    "Project Analysis 2.2 requires human-need, technical-domain, "
                    "and technical-layer classifications"
                )
            if not taxonomy.technology_tags:
                raise ValueError("Project Analysis 2.2 requires a technology-stack classification")
            technology = self.business_and_technology
            if (
                not technology.technology_facts
                and not technology.technology_inferences
                and "unknown" not in taxonomy.technology_tags
            ):
                raise ValueError(
                    "Project Analysis 2.2 without technology facts or inferences must "
                    "classify the technology stack as unknown"
                )
        return self


class EvidenceItem(ContractModel):
    evidence_id: str = Field(pattern=r"^ev-[a-zA-Z0-9._-]+$")
    source_type: Literal[
        "upstream_record",
        "official_homepage",
        "official_readme",
        "official_documentation",
        "app_store",
        "developer_blog",
        "repository_code",
        "repository_metadata",
    ]
    source_url: HttpUrl
    source_snapshot_id: str | None = Field(
        default=None,
        pattern=r"^source-[a-zA-Z0-9._-]+$",
    )
    accessed_at: datetime
    supports: list[str] = Field(min_length=1)
    excerpt: str = Field(min_length=1, max_length=500)
    strength: EvidenceStrength


class EvidenceCollection(ContractModel):
    schema_version: Literal["1.0", "1.1"] = "1.1"
    project_id: str
    evidence: list[EvidenceItem] = Field(min_length=1)


class ResearchSourceSnapshot(ContractModel):
    snapshot_id: str = Field(pattern=r"^source-[a-zA-Z0-9._-]+$")
    source_url: HttpUrl
    captured_at: datetime
    content_path: str = Field(pattern=r"^source-snapshots/[a-zA-Z0-9._-]+\.(txt|md|json)$")
    content_format: Literal["plain_text", "markdown", "json"]
    content_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    byte_count: int = Field(ge=1, le=262_144)
    truncated: bool


class ResearchSourceSnapshotCollection(ContractModel):
    schema_version: Literal["1.0"] = "1.0"
    project_id: str = Field(pattern=r"^project-[a-zA-Z0-9._-]+$")
    snapshots: list[ResearchSourceSnapshot] = Field(min_length=1, max_length=12)

    @model_validator(mode="after")
    def snapshot_identifiers_and_paths_are_unique(
        self,
    ) -> ResearchSourceSnapshotCollection:
        snapshot_ids = [snapshot.snapshot_id for snapshot in self.snapshots]
        if len(snapshot_ids) != len(set(snapshot_ids)):
            raise ValueError("snapshot_id must be unique within a source snapshot manifest")
        content_paths = [snapshot.content_path for snapshot in self.snapshots]
        if len(content_paths) != len(set(content_paths)):
            raise ValueError("content_path must be unique within a source snapshot manifest")
        return self


class ValidationSummary(ContractModel):
    json_valid: bool
    required_fields_complete: bool
    unsupported_claims: int = Field(ge=0)


class AgentUsage(ContractModel):
    token_measurement: Literal["reported", "estimated", "unavailable"] = "unavailable"
    input_tokens: int | None = Field(default=None, ge=0)
    cached_input_tokens: int | None = Field(default=None, ge=0)
    output_tokens: int | None = Field(default=None, ge=0)
    total_tokens: int | None = Field(default=None, ge=0)
    cost_measurement: Literal["reported", "estimated", "unavailable"] = "unavailable"
    cost_usd: float | None = Field(default=None, ge=0)
    note: str | None = Field(default=None, max_length=300)

    @model_validator(mode="after")
    def measurements_match_values(self) -> AgentUsage:
        token_values = (
            self.input_tokens,
            self.cached_input_tokens,
            self.output_tokens,
            self.total_tokens,
        )
        if self.token_measurement == "unavailable" and any(
            value is not None for value in token_values
        ):
            raise ValueError("unavailable token measurement cannot contain token values")
        if self.token_measurement != "unavailable" and all(value is None for value in token_values):
            raise ValueError("available token measurement requires at least one token value")
        if self.cost_measurement == "unavailable" and self.cost_usd is not None:
            raise ValueError("unavailable cost measurement cannot contain cost_usd")
        if self.cost_measurement != "unavailable" and self.cost_usd is None:
            raise ValueError("available cost measurement requires cost_usd")
        if "estimated" in {self.token_measurement, self.cost_measurement} and not self.note:
            raise ValueError("estimated usage requires a measurement note")
        return self


class AgentRun(ContractModel):
    schema_version: Literal["1.0", "1.1", "1.2"] = "1.1"
    job_id: str
    project_id: str
    source_fingerprint: str = Field(pattern=r"^[a-f0-9]{64}$")
    agent: Literal["codex", "chatgpt"]
    model: str = Field(min_length=1)
    execution_surface: (
        Literal[
            "codex_cli",
            "chatgpt_desktop_session",
            "chatgpt_desktop_scheduled_task",
        ]
        | None
    ) = None
    orchestration_prompt: str | None = Field(default=None, min_length=1)
    reasoning_effort: (
        Literal[
            "none",
            "minimal",
            "low",
            "medium",
            "high",
            "xhigh",
            "max",
            "ultra",
        ]
        | None
    ) = None
    service_tier: Literal["standard", "fast"] | None = None
    prompt_version: str = Field(min_length=1)
    analysis_schema_version: str = Field(min_length=1)
    taxonomy_version: str = Field(min_length=1)
    started_at: datetime
    completed_at: datetime
    status: Literal["success", "needs_review", "failed"]
    sources_visited: list[HttpUrl] = Field(default_factory=list)
    validation_summary: ValidationSummary
    usage: AgentUsage = Field(default_factory=AgentUsage)

    @model_validator(mode="after")
    def completion_follows_start(self) -> AgentRun:
        if self.completed_at < self.started_at:
            raise ValueError("completed_at must not precede started_at")
        if self.schema_version == "1.1" and self.reasoning_effort is None:
            raise ValueError("Agent Run 1.1 requires reasoning_effort")
        if self.schema_version == "1.2" and (
            self.reasoning_effort is None or self.service_tier is None
        ):
            raise ValueError("Agent Run 1.2 requires reasoning_effort and service_tier")
        return self


class AnalysisExecutionRecord(ContractModel):
    schema_version: Literal["1.0", "1.1"] = "1.0"
    analysis_id: str
    project_id: str
    job_id: str
    run_id: str
    source_fingerprint: str = Field(pattern=r"^[a-f0-9]{64}$")
    trigger_mode: Literal[
        "incremental_change",
        "incremental_queue",
        "specified_projects",
        "content_quality_refresh",
        "legacy_unknown",
    ]
    triggered_via: Literal[
        "pipeline_cli",
        "owner_control",
        "scheduled_task",
        "legacy_unknown",
    ]
    requested_at: AwareDatetime
    reason: str
    agent: Literal["codex", "chatgpt"]
    model: str = Field(min_length=1)
    execution_surface: Literal[
        "codex_cli",
        "chatgpt_desktop_session",
        "chatgpt_desktop_scheduled_task",
        "legacy_unknown",
    ]
    orchestration_prompt: str
    reasoning_effort: str | None = None
    service_tier: Literal["standard", "fast"] | None = None
    prompt_version: str = Field(min_length=1)
    started_at: AwareDatetime
    completed_at: AwareDatetime
    artifact_directory: str
    result_files: list[str] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_execution_record(self) -> AnalysisExecutionRecord:
        if self.started_at > self.completed_at:
            raise ValueError("execution completed_at must not precede started_at")
        if self.requested_at > self.completed_at:
            raise ValueError("execution completed_at must not precede requested_at")
        if len(self.result_files) != len(set(self.result_files)):
            raise ValueError("execution result_files must be unique")
        if self.schema_version == "1.1" and self.service_tier is None:
            raise ValueError("Analysis Execution 1.1 requires service_tier")
        for value in [self.artifact_directory, *self.result_files]:
            path = PurePosixPath(value)
            if path.is_absolute() or ".." in path.parts or not value.strip():
                raise ValueError("execution paths must be non-empty safe relative paths")
        return self


class AnalysisBundle(ContractModel):
    analysis: ProjectAnalysis
    evidence: EvidenceCollection
    run: AgentRun
    job: AnalysisJob | None = None
    execution: AnalysisExecutionRecord | None = None
    source_snapshots: ResearchSourceSnapshotCollection | None = None
    research_attempts: ResearchAttemptLedger | None = None
    content_quality_self_review: ContentQualitySelfReview | None = None
    review_resolution: HumanReviewResolution | None = None
    brief_path: Path | None = None

    @model_validator(mode="after")
    def validate_relations(self) -> AnalysisBundle:
        project_ids = {
            self.analysis.project_id,
            self.evidence.project_id,
            self.run.project_id,
        }
        if self.source_snapshots is not None:
            project_ids.add(self.source_snapshots.project_id)
        if self.review_resolution is not None:
            project_ids.add(self.review_resolution.project_id)
        if self.research_attempts is not None:
            project_ids.add(self.research_attempts.project_id)
        if self.content_quality_self_review is not None:
            project_ids.add(self.content_quality_self_review.project_id)
        if self.job is not None:
            project_ids.add(self.job.project_id)
        if self.execution is not None:
            project_ids.add(self.execution.project_id)
        if len(project_ids) != 1:
            raise ValueError("project_id must match across the analysis bundle")
        if (
            self.job is not None
            and self.job.required_analysis_id is not None
            and self.analysis.analysis_id != self.job.required_analysis_id
        ):
            raise ValueError("analysis_id must match the Analysis Job required_analysis_id")
        if self.content_quality_self_review is not None:
            if self.content_quality_self_review.new_analysis_id != self.analysis.analysis_id:
                raise ValueError("content quality self-review must reference the new analysis_id")
            if (
                self.job is not None
                and self.job.prior_analysis is not None
                and self.content_quality_self_review.prior_analysis_id
                != self.job.prior_analysis.analysis_id
            ):
                raise ValueError("content quality self-review must reference the prior analysis_id")
            evidence_ids = {item.evidence_id for item in self.evidence.evidence}
            referenced_evidence_ids = {
                evidence_id
                for fact in self.content_quality_self_review.fact_inventory
                for evidence_id in fact.evidence_ids
            }
            if not referenced_evidence_ids <= evidence_ids:
                raise ValueError("content quality fact inventory references unknown evidence_ids")
            if self.content_quality_self_review.policy_version in {
                "content-quality-refresh-1.6",
                "content-quality-refresh-1.7",
            }:
                claims_by_id = {claim.claim_id: claim for claim in self.analysis.claims}
                resolutions = self.content_quality_self_review.claim_evidence_resolutions
                resolved_claim_ids = [resolution.claim_id for resolution in resolutions]
                if len(resolved_claim_ids) != len(set(resolved_claim_ids)):
                    raise ValueError("claim evidence resolutions must be unique")
                if set(resolved_claim_ids) != set(claims_by_id):
                    missing = sorted(set(claims_by_id) - set(resolved_claim_ids))
                    extra = sorted(set(resolved_claim_ids) - set(claims_by_id))
                    raise ValueError(
                        "claim evidence resolutions must exactly cover analysis claims; "
                        f"missing={missing}, extra={extra}"
                    )
                for resolution in resolutions:
                    claim_evidence_ids = set(claims_by_id[resolution.claim_id].evidence_ids)
                    atom_evidence_ids = {
                        evidence_id
                        for fact in resolution.atomic_facts
                        for evidence_id in (
                            fact.evidence_ids
                            if isinstance(fact, ContentQualityFact)
                            else [support.evidence_id for support in fact.supports]
                        )
                    }
                    if not atom_evidence_ids <= claim_evidence_ids:
                        raise ValueError(
                            "claim evidence atoms must use evidence_ids bound to their claim"
                        )
                if self.content_quality_self_review.policy_version == "content-quality-refresh-1.7":
                    evidence_by_id = {item.evidence_id: item for item in self.evidence.evidence}
                    for resolution in resolutions:
                        for fact in resolution.atomic_facts:
                            if not isinstance(fact, ClaimAtomicFact):
                                raise ValueError(
                                    "content quality policy 1.7 requires quoted atomic evidence "
                                    "supports"
                                )
                            for support in fact.supports:
                                evidence = evidence_by_id[support.evidence_id]
                                if support.excerpt_quote not in evidence.excerpt:
                                    raise ValueError(
                                        "claim atomic evidence quote must occur verbatim in "
                                        f"evidence excerpt: claim={resolution.claim_id}, "
                                        f"evidence={support.evidence_id}"
                                    )
                covered_claim_ids = {
                    claim_id
                    for coverage in self.content_quality_self_review.user_visible_fact_coverage
                    for claim_id in coverage.claim_ids
                }
                if not covered_claim_ids <= set(claims_by_id):
                    raise ValueError("user-visible fact coverage references unknown claim_ids")
            if self.job is not None and self.job.schema_version in {"1.7", "1.8"}:
                expected_anchor_ids = {
                    anchor.anchor_id for anchor in self.job.prior_semantic_anchors
                }
                resolutions = self.content_quality_self_review.prior_anchor_resolutions
                resolved_anchor_ids = [resolution.anchor_id for resolution in resolutions]
                if len(resolved_anchor_ids) != len(set(resolved_anchor_ids)):
                    raise ValueError("prior semantic anchor resolutions must be unique")
                if set(resolved_anchor_ids) != expected_anchor_ids:
                    missing = sorted(expected_anchor_ids - set(resolved_anchor_ids))
                    extra = sorted(set(resolved_anchor_ids) - expected_anchor_ids)
                    raise ValueError(
                        "prior semantic anchor resolutions must exactly cover the Job anchors; "
                        f"missing={missing}, extra={extra}"
                    )
        if self.job is not None and self.job.job_id != self.run.job_id:
            raise ValueError("Analysis Job job_id must match the Agent run")
        if (
            self.job is not None
            and self.job.schema_version in {"1.3", "1.4"}
            and (
                self.run.model != self.job.required_model
                or self.run.reasoning_effort != self.job.required_reasoning_effort
                or self.run.service_tier != self.job.required_service_tier
            )
        ):
            raise ValueError("Agent run must match the Analysis Job model policy")
        if self.execution is not None:
            if self.execution.analysis_id != self.analysis.analysis_id:
                raise ValueError("execution record analysis_id must match the analysis")
            if self.execution.job_id != self.run.job_id:
                raise ValueError("execution record job_id must match the Agent run")
            if self.execution.source_fingerprint != self.run.source_fingerprint:
                raise ValueError("execution source_fingerprint must match the Agent run")
            if self.execution.agent != self.run.agent:
                raise ValueError("execution record agent must match the Agent run")
            if self.execution.model != self.run.model:
                raise ValueError("execution record model must match the Agent run")
            if self.execution.execution_surface != (self.run.execution_surface or "legacy_unknown"):
                raise ValueError("execution surface must match the Agent run")
            if self.execution.orchestration_prompt != (
                self.run.orchestration_prompt or "legacy_unknown"
            ):
                raise ValueError("execution orchestration prompt must match the Agent run")
            if self.execution.reasoning_effort != self.run.reasoning_effort:
                raise ValueError("execution reasoning_effort must match the Agent run")
            if self.execution.service_tier != self.run.service_tier:
                raise ValueError("execution service_tier must match the Agent run")
            if self.execution.prompt_version != self.run.prompt_version:
                raise ValueError("execution prompt_version must match the Agent run")
            if self.execution.started_at != self.run.started_at:
                raise ValueError("execution started_at must match the Agent run")
            if self.execution.completed_at != self.run.completed_at:
                raise ValueError("execution completed_at must match the Agent run")
            if self.job is not None:
                if self.execution.run_id != self.job.run_id:
                    raise ValueError("execution run_id must match the Analysis Job")
                if self.execution.trigger_mode != (self.job.trigger_mode or "legacy_unknown"):
                    raise ValueError("execution trigger_mode must match the Analysis Job")
                if self.execution.triggered_via != (self.job.triggered_via or "legacy_unknown"):
                    raise ValueError("execution triggered_via must match the Analysis Job")
                if self.execution.reason != self.job.reason:
                    raise ValueError("execution reason must match the Analysis Job")
        if self.review_resolution is not None and self.review_resolution.job_id != self.run.job_id:
            raise ValueError("review resolution job_id must match the Agent run")
        if self.research_attempts is not None:
            if self.research_attempts.job_id != self.run.job_id:
                raise ValueError("research attempt ledger job_id must match the Agent run")
            if not self.research_attempts.succeeded:
                raise ValueError("formal analysis requires a successful research attempt ledger")

        if not self.run.started_at <= self.analysis.analyzed_at <= self.run.completed_at:
            raise ValueError("analyzed_at must fall within the Agent run interval")

        evidence_ids = [evidence_item.evidence_id for evidence_item in self.evidence.evidence]
        if len(evidence_ids) != len(set(evidence_ids)):
            raise ValueError("evidence_id must be unique within an analysis bundle")
        resolved_evidence_ids = set(evidence_ids)
        referenced_ids = {
            evidence_id for claim in self.analysis.claims for evidence_id in claim.evidence_ids
        }
        for fact in self.analysis.business_and_technology.technology_facts:
            referenced_ids.update(fact.evidence_ids)
        for inference in self.analysis.business_and_technology.technology_inferences:
            referenced_ids.update(inference.evidence_ids)

        missing = sorted(referenced_ids - resolved_evidence_ids)
        if missing:
            raise ValueError(f"unresolved evidence references: {', '.join(missing)}")

        referenced_snapshot_ids = {
            evidence_item.source_snapshot_id
            for evidence_item in self.evidence.evidence
            if evidence_item.source_snapshot_id is not None
        }
        if self.source_snapshots is None:
            if referenced_snapshot_ids:
                raise ValueError("evidence references source snapshots without a snapshot manifest")
            return self

        snapshot_ids = [snapshot.snapshot_id for snapshot in self.source_snapshots.snapshots]
        if len(snapshot_ids) != len(set(snapshot_ids)):
            raise ValueError("snapshot_id must be unique within an analysis bundle")
        snapshots_by_id = {
            snapshot.snapshot_id: snapshot for snapshot in self.source_snapshots.snapshots
        }
        unresolved_snapshot_ids = sorted(referenced_snapshot_ids - snapshots_by_id.keys())
        if unresolved_snapshot_ids:
            raise ValueError(
                "unresolved source snapshot references: " + ", ".join(unresolved_snapshot_ids)
            )
        for evidence_item in self.evidence.evidence:
            if evidence_item.source_snapshot_id is None:
                continue
            snapshot = snapshots_by_id[evidence_item.source_snapshot_id]
            if str(snapshot.source_url).rstrip("/") != str(evidence_item.source_url).rstrip("/"):
                raise ValueError(
                    f"{evidence_item.evidence_id} source URL differs from its source snapshot"
                )
            if not self.run.started_at <= snapshot.captured_at <= self.run.completed_at:
                raise ValueError(
                    f"{snapshot.snapshot_id} captured_at must fall within the Agent run"
                )
        return self

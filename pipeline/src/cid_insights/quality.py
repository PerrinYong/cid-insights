from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

from pydantic import ValidationError

from cid_insights.analysis_provenance import analysis_bundle_meets_publication_policy
from cid_insights.contracts.analysis import AnalysisBundle, AnalysisJob
from cid_insights.contracts.files import (
    analysis_bundle_sha256,
    bind_analysis_job,
    load_analysis_bundle,
)
from cid_insights.contracts.review import (
    AutomatedReviewDecision,
    CheckStatus,
    QualityCheck,
    QualityPolicy,
    ReviewDisposition,
    Taxonomy,
)
from cid_insights.identity import normalize_name
from cid_insights.project_brief import (
    ProjectBrief,
    expected_project_brief_section_titles,
    first_paragraph,
    normalize_brief_text,
    parse_project_brief,
)


def load_quality_policy(path: Path) -> QualityPolicy:
    return QualityPolicy.model_validate_json(path.read_text(encoding="utf-8"))


def load_taxonomy(path: Path) -> Taxonomy:
    return Taxonomy.model_validate_json(path.read_text(encoding="utf-8"))


def load_analysis_job(path: Path) -> AnalysisJob:
    return AnalysisJob.model_validate_json(path.read_text(encoding="utf-8"))


def _check(
    check_id: str,
    condition: bool,
    passed_message: str,
    failed_message: str,
    *,
    failed_status: CheckStatus = CheckStatus.FAILED,
) -> QualityCheck:
    return QualityCheck(
        check_id=check_id,
        status=CheckStatus.PASSED if condition else failed_status,
        message=passed_message if condition else failed_message,
    )


def _controlled_values(
    *,
    taxonomy: Taxonomy,
    dimension: str,
    selected_values: list[str],
) -> tuple[bool, list[str]]:
    controlled_values = set(taxonomy.dimensions.get(dimension, []))
    unknown_values = sorted(set(selected_values) - controlled_values)
    return not unknown_values, unknown_values


def _normalize_source_text(value: str) -> str:
    return " ".join(value.split()).casefold()


def _flatten_text(value: object) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        return [text for item in value.values() for text in _flatten_text(item)]
    if isinstance(value, list):
        return [text for item in value for text in _flatten_text(item)]
    return []


def _user_facing_analysis_text(
    bundle: AnalysisBundle,
    *,
    include_quality_boundaries: bool = True,
) -> list[str]:
    """Return narrative fields without treating controlled schema fields as prose."""
    analysis = bundle.analysis
    business_and_technology = analysis.business_and_technology
    narrative_values: list[object] = [
        analysis.editorial.model_dump(mode="json"),
        analysis.problem_model.model_dump(mode="json"),
        {
            "core_capabilities": analysis.product_model.core_capabilities,
            "workflow": analysis.product_model.workflow,
            "privacy_characteristics": analysis.product_model.privacy_characteristics,
        },
        analysis.differentiation.model_dump(mode="json"),
        business_and_technology.pricing_model,
        [fact.model_dump(mode="json") for fact in business_and_technology.technology_facts],
        [
            inference.model_dump(mode="json")
            for inference in business_and_technology.technology_inferences
        ],
        (
            business_and_technology.business_perspective.model_dump(mode="json")
            if business_and_technology.business_perspective is not None
            else {}
        ),
        (
            {
                key: value
                for key, value in business_and_technology.commercial_model.model_dump(
                    mode="json"
                ).items()
                if key != "monetization_status"
            }
            if business_and_technology.commercial_model is not None
            else {}
        ),
        (
            business_and_technology.technical_implementation.model_dump(mode="json")
            if business_and_technology.technical_implementation is not None
            else {}
        ),
        [claim.statement for claim in analysis.claims],
    ]
    if include_quality_boundaries:
        narrative_values.extend([analysis.quality.unknown_fields, analysis.quality.review_reasons])
    texts = [text for value in narrative_values for text in _flatten_text(value)]
    if bundle.brief_path is not None:
        texts.append(bundle.brief_path.read_text(encoding="utf-8"))
    return texts


def _free_text_taxonomy_ids(
    bundle: AnalysisBundle,
    taxonomy: Taxonomy,
    *,
    detect_plain_narrative_ids: bool,
) -> list[str]:
    """Detect deterministic internal-ID leakage; this does not judge prose semantics."""
    controlled_ids = {
        value.casefold() for values in taxonomy.dimensions.values() for value in values
    }
    snake_case_ids = {
        taxonomy_id
        for taxonomy_id in controlled_ids
        if "_" in taxonomy_id and taxonomy_id != "unknown"
    }
    plain_narrative_ids = {
        value.casefold()
        for dimension in ("target_user", "job_to_be_done", "capability")
        for value in taxonomy.dimensions.get(dimension, [])
        if value != "unknown"
    }
    user_facing_text = _user_facing_analysis_text(bundle)
    combined_text = "\n".join(user_facing_text).casefold()
    leaked_ids = {
        taxonomy_id
        for taxonomy_id in snake_case_ids
        if re.search(
            rf"(?<![a-z0-9_]){re.escape(taxonomy_id)}(?![a-z0-9_])",
            combined_text,
        )
    }
    if detect_plain_narrative_ids:
        natural_language_text = _user_facing_analysis_text(
            bundle,
            include_quality_boundaries=False,
        )
        leaked_ids.update(
            text.strip().casefold()
            for text in natural_language_text
            if text.strip().casefold() in plain_narrative_ids
        )
    leaked_ids.update(
        job.strip().casefold()
        for job in bundle.analysis.problem_model.jobs_to_be_done
        if job.strip().casefold() in controlled_ids
    )
    return sorted(leaked_ids)


def _free_text_internal_status_literals(bundle: AnalysisBundle) -> list[str]:
    """Detect exact machine labels where the schema requires natural-language boundaries."""
    boundary_candidates = [
        *bundle.analysis.quality.unknown_fields,
        *bundle.analysis.quality.review_reasons,
    ]
    literals = {
        value.strip()
        for value in boundary_candidates
        if re.fullmatch(r"[a-z][a-z0-9]*(?:_[a-z0-9]+)+", value.strip())
    }
    if any(
        re.search(r"(?<![a-z0-9_])unknown(?![a-z0-9_])", text.casefold())
        for text in _user_facing_analysis_text(bundle)
    ):
        literals.add("unknown")
    return sorted(literals)


def _uses_prompt_contract(prompt_version: str, *, major: int, minor: int) -> bool:
    match = re.fullmatch(r"project-research-(\d+)\.(\d+)", prompt_version)
    return match is not None and (int(match.group(1)), int(match.group(2))) >= (major, minor)


def _source_snapshot_content_checks(bundle: AnalysisBundle) -> list[QualityCheck]:
    if bundle.source_snapshots is None:
        return []

    snapshots_by_id = {
        snapshot.snapshot_id: snapshot for snapshot in bundle.source_snapshots.snapshots
    }
    referenced_snapshot_ids = {
        evidence.source_snapshot_id
        for evidence in bundle.evidence.evidence
        if evidence.source_snapshot_id is not None
    }
    checks = [
        _check(
            "source_snapshots_are_referenced",
            set(snapshots_by_id) == referenced_snapshot_ids,
            "Every research source snapshot is referenced by evidence.",
            "Research source snapshots and evidence references differ.",
        )
    ]
    if bundle.brief_path is None:
        return checks

    excerpts_match = True
    for evidence in bundle.evidence.evidence:
        if evidence.source_snapshot_id is None:
            continue
        snapshot = snapshots_by_id[evidence.source_snapshot_id]
        snapshot_text = (bundle.brief_path.parent / snapshot.content_path).read_text(
            encoding="utf-8"
        )
        if _normalize_source_text(evidence.excerpt) not in _normalize_source_text(snapshot_text):
            excerpts_match = False
            break
    checks.append(
        _check(
            "evidence_excerpts_match_source_snapshots",
            excerpts_match,
            "Every evidence excerpt can be reproduced from its source snapshot.",
            "At least one evidence excerpt is absent from its referenced source snapshot.",
        )
    )
    return checks


def check_analysis_content_consistency(bundle: AnalysisBundle) -> list[QualityCheck]:
    checks: list[QualityCheck] = []
    project_brief = (
        parse_project_brief(bundle.brief_path)
        if bundle.brief_path is not None
        else ProjectBrief(title=None, section_titles=(), sections={})
    )

    checks.append(
        _check(
            "brief_sections_match_contract",
            project_brief.section_titles
            == expected_project_brief_section_titles(bundle.analysis.schema_version),
            "Project brief contains the required sections in contract order.",
            "Project brief sections are missing, duplicated, added, or out of order.",
        )
    )
    checks.append(
        _check(
            "brief_title_matches_analysis",
            project_brief.title is not None
            and normalize_name(project_brief.title)
            == normalize_name(bundle.analysis.identity.project_name),
            "Project brief title matches the structured analysis.",
            "Project brief title differs from the structured analysis.",
        )
    )
    brief_one_sentence = first_paragraph(project_brief.section("一句话说明"))
    checks.append(
        _check(
            "brief_one_sentence_matches_analysis",
            normalize_brief_text(brief_one_sentence)
            == normalize_brief_text(bundle.analysis.editorial.one_sentence),
            "Project brief one-sentence summary matches the structured analysis.",
            "Project brief one-sentence summary differs from the structured analysis.",
        )
    )
    resolved_evidence_ids = {item.evidence_id for item in bundle.evidence.evidence}
    evidence_covered_claims = sum(
        bool(set(claim.evidence_ids) & resolved_evidence_ids) for claim in bundle.analysis.claims
    )
    calculated_evidence_coverage = evidence_covered_claims / len(bundle.analysis.claims)
    checks.append(
        _check(
            "evidence_coverage_is_reproducible",
            abs(calculated_evidence_coverage - bundle.analysis.quality.evidence_coverage) <= 0.01,
            "Reported evidence coverage matches the independently calculated value.",
            (
                "Reported evidence coverage differs from the independently calculated "
                f"value ({calculated_evidence_coverage:.3f})."
            ),
        )
    )
    checks.append(
        _check(
            "evidence_access_times_within_agent_run",
            all(
                bundle.run.started_at <= evidence.accessed_at <= bundle.run.completed_at
                for evidence in bundle.evidence.evidence
            ),
            "Every evidence access time falls within the Agent run.",
            "At least one evidence access time falls outside the Agent run.",
        )
    )
    checks.append(
        _check(
            "analysis_time_within_agent_run",
            bundle.run.started_at <= bundle.analysis.analyzed_at <= bundle.run.completed_at,
            "Structured analysis time falls within the Agent run.",
            "Structured analysis time falls outside the Agent run.",
        )
    )
    checks.append(
        _check(
            "agent_run_not_in_future",
            bundle.run.completed_at <= datetime.now(timezone.utc) + timedelta(minutes=5),
            "Agent run completion is not in the future.",
            (
                "Agent run completion is in the future; verify UTC conversion "
                "instead of appending Z to local wall time."
            ),
        )
    )
    checks.extend(_source_snapshot_content_checks(bundle))
    return checks


def review_analysis_bundle(
    *,
    job: AnalysisJob,
    bundle: AnalysisBundle,
    policy: QualityPolicy,
    taxonomy: Taxonomy,
    enforce_current_refresh_contract: bool = False,
) -> AutomatedReviewDecision:
    checks = check_analysis_content_consistency(bundle)
    checks.append(
        _check(
            "content_quality_self_review_recorded",
            job.analysis_mode != "content_quality_refresh"
            or (
                bundle.content_quality_self_review is not None
                and bundle.content_quality_self_review.decision == "pass"
            ),
            "The refresh bundle includes the Agent's passing semantic self-review declaration.",
            (
                "Content quality refresh requires a passing Agent-authored self-review; "
                "the program validates only its format and relations, not semantic truth."
            ),
        )
    )
    checks.append(
        _check(
            "content_quality_policy_current",
            job.required_content_quality_policy is None
            or (
                bundle.content_quality_self_review is not None
                and bundle.content_quality_self_review.policy_version
                == job.required_content_quality_policy
            ),
            "Content quality refresh uses the current versioned policy.",
            (
                "Content quality refresh must use Job policy "
                f"{job.required_content_quality_policy}; received "
                f"{getattr(bundle.content_quality_self_review, 'policy_version', None)}."
            ),
        )
    )
    leaked_taxonomy_ids = (
        _free_text_taxonomy_ids(
            bundle,
            taxonomy,
            detect_plain_narrative_ids=enforce_current_refresh_contract,
        )
        if _uses_prompt_contract(job.prompt_version, major=2, minor=14)
        else []
    )
    checks.append(
        _check(
            "free_text_excludes_taxonomy_ids",
            not leaked_taxonomy_ids,
            "User-facing free text does not contain snake_case Taxonomy IDs.",
            (
                "User-facing free text contains internal Taxonomy IDs: "
                + ", ".join(leaked_taxonomy_ids)
            ),
        )
    )
    internal_status_literals = (
        _free_text_internal_status_literals(bundle)
        if bundle.content_quality_self_review is not None
        and bundle.content_quality_self_review.policy_version
        in {
            "content-quality-refresh-1.5",
            "content-quality-refresh-1.6",
            "content-quality-refresh-1.7",
        }
        else []
    )
    checks.append(
        _check(
            "quality_boundaries_use_natural_language",
            not internal_status_literals,
            "Unknown and review boundaries use natural-language descriptions.",
            (
                "Unknown or review boundaries contain internal snake_case labels: "
                + ", ".join(internal_status_literals)
            ),
        )
    )
    checks.append(
        _check(
            "project_identity_matches",
            bundle.analysis.project_id == job.project_id
            and bundle.run.project_id == job.project_id,
            "Project identity matches the Analysis Job.",
            "Project identity differs between the job and output bundle.",
        )
    )
    checks.append(
        _check(
            "upgrade_analysis_id_is_new",
            job.prior_analysis is None
            or bundle.analysis.analysis_id != job.prior_analysis.analysis_id,
            "Analysis version identity is distinct from its upgrade input.",
            "Perspective upgrades must create a new analysis_id.",
        )
    )
    checks.append(
        _check(
            "source_fingerprint_matches_job",
            bundle.run.source_fingerprint == job.source_fingerprint,
            "Agent Run references the exact Analysis Job source input.",
            "Agent Run source fingerprint does not match the Analysis Job.",
        )
    )
    checks.append(
        _check(
            "agent_run_matches_job",
            bundle.run.job_id == job.job_id,
            "Agent Run references the Analysis Job.",
            "Agent Run job_id does not match the Analysis Job.",
        )
    )
    checks.append(
        _check(
            "agent_run_completion_follows_job_request",
            job.requested_at is None or bundle.run.completed_at >= job.requested_at,
            "Agent run completes at or after the Analysis Job request.",
            "Agent run completes before the Analysis Job was requested.",
        )
    )
    checks.append(
        _check(
            "execution_context_recorded",
            job.schema_version != "1.2"
            or (
                bundle.run.execution_surface is not None
                and bundle.run.orchestration_prompt is not None
            ),
            "Agent Run records the actual execution surface and orchestration Prompt.",
            "Analysis Job 1.2 requires the execution surface and orchestration Prompt.",
        )
    )
    checks.append(
        _check(
            "contract_versions_match_job",
            bundle.run.analysis_schema_version
            == job.required_schema.removeprefix("project-analysis-")
            and bundle.analysis.schema_version
            == job.required_schema.removeprefix("project-analysis-")
            and bundle.run.taxonomy_version == job.taxonomy_version
            and bundle.run.prompt_version == job.prompt_version
            and job.taxonomy_version == taxonomy.version,
            "Analysis, Prompt, and taxonomy versions match the job.",
            "Analysis, Prompt, or taxonomy version differs from the job.",
        )
    )
    checks.append(
        _check(
            "analysis_model_meets_publication_policy",
            analysis_bundle_meets_publication_policy(
                bundle.run,
                bundle.analysis.schema_version,
                policy.analysis_provenance,
            ),
            (
                f"Agent and model meet the publication policy "
                f"({bundle.run.agent} / {bundle.run.model})."
            ),
            (
                f"Agent or model is ineligible for publication "
                f"({bundle.run.agent} / {bundle.run.model}); minimum model family is "
                f"{policy.analysis_provenance.minimum_model_family}."
            ),
        )
    )
    snapshots_required = job.evidence_snapshot_requirement == "required"
    all_evidence_has_snapshot = all(
        evidence.source_snapshot_id is not None for evidence in bundle.evidence.evidence
    )
    checks.append(
        _check(
            "required_source_snapshots_present",
            not snapshots_required
            or (
                bundle.source_snapshots is not None
                and bundle.evidence.schema_version == "1.1"
                and all_evidence_has_snapshot
            ),
            "Required research source snapshots cover every evidence item.",
            (
                "Analysis Job requires Evidence 1.1 and a source snapshot reference "
                "for every evidence item."
            ),
        )
    )
    referenced_evidence_ids = {
        evidence_id for claim in bundle.analysis.claims for evidence_id in claim.evidence_ids
    }
    resolved_evidence_ids = {item.evidence_id for item in bundle.evidence.evidence}
    checks.append(
        _check(
            "claim_evidence_resolves",
            referenced_evidence_ids <= resolved_evidence_ids,
            "Every claim evidence reference resolves.",
            "At least one claim evidence reference does not resolve.",
        )
    )

    domain_values = [
        bundle.analysis.taxonomy.primary_domain,
        *bundle.analysis.taxonomy.secondary_domains,
    ]
    domains_controlled, unknown_domains = _controlled_values(
        taxonomy=taxonomy,
        dimension="domain",
        selected_values=domain_values,
    )
    checks.append(
        _check(
            "domains_are_controlled",
            domains_controlled,
            "Primary and secondary domains use the controlled taxonomy.",
            f"Uncontrolled domain values: {', '.join(unknown_domains)}.",
        )
    )
    users_controlled, unknown_users = _controlled_values(
        taxonomy=taxonomy,
        dimension="target_user",
        selected_values=bundle.analysis.taxonomy.user_tags,
    )
    checks.append(
        _check(
            "users_are_controlled",
            users_controlled,
            "Target users use the controlled taxonomy.",
            f"Uncontrolled target user values: {', '.join(unknown_users)}.",
        )
    )
    product_forms_controlled, unknown_product_forms = _controlled_values(
        taxonomy=taxonomy,
        dimension="product_form",
        selected_values=bundle.analysis.product_model.product_forms,
    )
    jtbd_controlled, unknown_jtbd = _controlled_values(
        taxonomy=taxonomy,
        dimension="job_to_be_done",
        selected_values=[bundle.analysis.taxonomy.primary_jtbd],
    )
    checks.append(
        _check(
            "primary_jtbd_is_controlled",
            jtbd_controlled,
            "Primary Job To Be Done uses the controlled taxonomy.",
            f"Uncontrolled Job To Be Done: {', '.join(unknown_jtbd)}.",
        )
    )
    capabilities_controlled, unknown_capabilities = _controlled_values(
        taxonomy=taxonomy,
        dimension="capability",
        selected_values=bundle.analysis.taxonomy.capability_tags,
    )
    checks.append(
        _check(
            "capabilities_are_controlled",
            capabilities_controlled,
            "Capabilities use the controlled taxonomy.",
            f"Uncontrolled capability values: {', '.join(unknown_capabilities)}.",
        )
    )
    checks.append(
        _check(
            "product_forms_are_controlled",
            product_forms_controlled,
            "Product forms use the controlled taxonomy.",
            f"Uncontrolled product form values: {', '.join(unknown_product_forms)}.",
        )
    )
    technologies_controlled, unknown_technologies = _controlled_values(
        taxonomy=taxonomy,
        dimension="technology",
        selected_values=bundle.analysis.taxonomy.technology_tags,
    )
    checks.append(
        _check(
            "technologies_are_controlled",
            technologies_controlled,
            "Technology tags use the controlled taxonomy.",
            f"Uncontrolled technology values: {', '.join(unknown_technologies)}.",
            failed_status=CheckStatus.REVIEW,
        )
    )
    for dimension, selected_values, check_id, label in (
        (
            "human_need",
            bundle.analysis.taxonomy.human_need_tags,
            "human_needs_are_controlled",
            "Human-need tags",
        ),
        (
            "technical_domain",
            bundle.analysis.taxonomy.technical_domain_tags,
            "technical_domains_are_controlled",
            "Technical-domain tags",
        ),
        (
            "technical_layer",
            bundle.analysis.taxonomy.technical_layer_tags,
            "technical_layers_are_controlled",
            "Technical-layer tags",
        ),
    ):
        values_are_controlled, unknown_values = _controlled_values(
            taxonomy=taxonomy,
            dimension=dimension,
            selected_values=selected_values,
        )
        checks.append(
            _check(
                check_id,
                values_are_controlled,
                f"{label} use the controlled taxonomy.",
                f"Uncontrolled {dimension} values: {', '.join(unknown_values)}.",
            )
        )
    delivery_modes_controlled, unknown_delivery_modes = _controlled_values(
        taxonomy=taxonomy,
        dimension="delivery_mode",
        selected_values=bundle.analysis.product_model.delivery_mode,
    )
    checks.append(
        _check(
            "delivery_modes_are_controlled",
            delivery_modes_controlled,
            "Delivery modes use the controlled taxonomy.",
            f"Uncontrolled delivery mode values: {', '.join(unknown_delivery_modes)}.",
        )
    )
    ai_roles_controlled, unknown_ai_roles = _controlled_values(
        taxonomy=taxonomy,
        dimension="ai_role",
        selected_values=[bundle.analysis.product_model.ai_role.value],
    )
    checks.append(
        _check(
            "ai_role_is_controlled",
            ai_roles_controlled,
            "AI role uses the controlled taxonomy.",
            f"Uncontrolled AI role: {', '.join(unknown_ai_roles)}.",
        )
    )

    source_urls = {str(source_url).rstrip("/") for source_url in bundle.run.sources_visited}
    evidence_urls = {str(evidence.source_url).rstrip("/") for evidence in bundle.evidence.evidence}
    checks.append(
        _check(
            "evidence_sources_were_visited",
            evidence_urls <= source_urls,
            "Every evidence source appears in the Agent Run visit log.",
            "At least one evidence source is absent from the Agent Run visit log.",
        )
    )
    unsupported_claims = sum(not claim.evidence_ids for claim in bundle.analysis.claims)
    checks.append(
        _check(
            "unsupported_claim_count_is_consistent",
            unsupported_claims == bundle.run.validation_summary.unsupported_claims,
            "Unsupported claim count matches the output claims.",
            "Agent Run unsupported claim count does not match the output claims.",
        )
    )
    checks.append(
        _check(
            "agent_self_validation_passed",
            bundle.run.validation_summary.json_valid
            and bundle.run.validation_summary.required_fields_complete,
            "Agent self-validation reports complete, valid output.",
            "Agent self-validation reports invalid or incomplete output.",
        )
    )
    checks.append(
        _check(
            "project_name_is_consistent",
            normalize_name(bundle.analysis.identity.project_name)
            == normalize_name(job.source_record.name),
            "Project name is consistent with the source record.",
            "Project name differs from the source record and requires identity review.",
            failed_status=CheckStatus.REVIEW,
        )
    )
    checks.append(
        _check(
            "analysis_confidence_meets_threshold",
            bundle.analysis.quality.analysis_confidence
            >= policy.review_thresholds.analysis_confidence_below,
            "Analysis confidence meets the review threshold.",
            "Analysis confidence is below the review threshold.",
            failed_status=CheckStatus.REVIEW,
        )
    )
    checks.append(
        _check(
            "evidence_coverage_meets_threshold",
            bundle.analysis.quality.evidence_coverage
            >= policy.review_thresholds.evidence_coverage_below,
            "Evidence coverage meets the review threshold.",
            "Evidence coverage is below the review threshold.",
            failed_status=CheckStatus.REVIEW,
        )
    )
    suggestions_are_allowed = (
        not taxonomy.rules.new_terms_require_review
        or not bundle.analysis.taxonomy.taxonomy_suggestions
    )
    checks.append(
        _check(
            "taxonomy_suggestions_reviewed",
            suggestions_are_allowed,
            "No unreviewed taxonomy suggestions are present.",
            "New taxonomy suggestions require human review.",
            failed_status=CheckStatus.REVIEW,
        )
    )
    agent_requests_review = (
        bundle.analysis.quality.review_required or bundle.run.status == "needs_review"
    )
    checks.append(
        _check(
            "agent_does_not_request_review",
            not agent_requests_review,
            "Agent does not request human review.",
            "Agent marked the analysis as requiring human review.",
            failed_status=CheckStatus.REVIEW,
        )
    )

    if any(check.status is CheckStatus.FAILED for check in checks):
        disposition = ReviewDisposition.REJECTED
    elif any(check.status is CheckStatus.REVIEW for check in checks):
        disposition = ReviewDisposition.REVIEW_REQUIRED
    else:
        disposition = ReviewDisposition.APPROVED
    reasons = [check.message for check in checks if check.status is not CheckStatus.PASSED]
    if (
        disposition is ReviewDisposition.REVIEW_REQUIRED
        and bundle.review_resolution is not None
        and set(reasons).issubset(bundle.review_resolution.initial_reasons)
    ):
        disposition = ReviewDisposition.APPROVED
        reasons = []
    return AutomatedReviewDecision(
        job_id=job.job_id,
        run_id=job.run_id,
        project_id=job.project_id,
        disposition=disposition,
        created_at=datetime.now(timezone.utc),
        checks=checks,
        reasons=reasons,
    )


def _schema_failure_decision(
    *,
    job: AnalysisJob,
    error: ValidationError | ValueError | FileNotFoundError,
) -> AutomatedReviewDecision:
    return AutomatedReviewDecision(
        job_id=job.job_id,
        run_id=job.run_id,
        project_id=job.project_id,
        disposition=ReviewDisposition.REJECTED,
        created_at=datetime.now(timezone.utc),
        checks=[
            QualityCheck(
                check_id="bundle_schema_valid",
                status=CheckStatus.FAILED,
                message=str(error),
            )
        ],
        reasons=["Analysis bundle did not satisfy its structural contract."],
    )


def validate_analysis_job_output(
    *,
    job: AnalysisJob,
    output_directory: Path,
    policy: QualityPolicy,
    taxonomy: Taxonomy,
) -> tuple[AutomatedReviewDecision, AnalysisBundle | None]:
    try:
        bundle = load_analysis_bundle(output_directory)
        bundle = bind_analysis_job(bundle, job)
    except (ValidationError, ValueError, FileNotFoundError) as error:
        return _schema_failure_decision(job=job, error=error), None
    decision = review_analysis_bundle(
        job=job,
        bundle=bundle,
        policy=policy,
        taxonomy=taxonomy,
        enforce_current_refresh_contract=True,
    )
    decision.bundle_sha256 = analysis_bundle_sha256(output_directory)
    return decision, bundle

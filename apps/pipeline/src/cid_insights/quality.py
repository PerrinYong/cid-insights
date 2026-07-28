from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from pydantic import ValidationError

from cid_insights.contracts.analysis import AnalysisBundle, AnalysisJob
from cid_insights.contracts.files import load_analysis_bundle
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
    PROJECT_BRIEF_SECTION_TITLES,
    ProjectBrief,
    first_paragraph,
    follows_one_sentence_contract,
    normalize_brief_text,
    parse_project_brief,
)

ANALYSIS_BUNDLE_FILENAMES = (
    "project-analysis.json",
    "project-brief.md",
    "evidence.json",
    "agent-run.json",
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
            project_brief.section_titles == PROJECT_BRIEF_SECTION_TITLES,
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
    checks.append(
        _check(
            "one_sentence_expresses_audience_and_mechanism",
            follows_one_sentence_contract(bundle.analysis.editorial.one_sentence),
            "One-sentence summary identifies an audience and solution mechanism.",
            "One-sentence summary may be a generic feature restatement; review audience, "
            "mechanism, and problem framing.",
            failed_status=CheckStatus.REVIEW,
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
    return checks


def review_analysis_bundle(
    *,
    job: AnalysisJob,
    bundle: AnalysisBundle,
    policy: QualityPolicy,
    taxonomy: Taxonomy,
) -> AutomatedReviewDecision:
    checks = check_analysis_content_consistency(bundle)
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
            "contract_versions_match_job",
            bundle.run.analysis_schema_version == "2.0"
            and bundle.run.taxonomy_version == job.taxonomy_version
            and job.taxonomy_version == taxonomy.version,
            "Analysis and taxonomy versions match the job.",
            "Analysis or taxonomy version differs from the job.",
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
    return AutomatedReviewDecision(
        job_id=job.job_id,
        run_id=job.run_id,
        project_id=job.project_id,
        disposition=disposition,
        created_at=datetime.now(timezone.utc),
        checks=checks,
        reasons=[check.message for check in checks if check.status is not CheckStatus.PASSED],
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
    except (ValidationError, ValueError, FileNotFoundError) as error:
        return _schema_failure_decision(job=job, error=error), None
    return (
        review_analysis_bundle(
            job=job,
            bundle=bundle,
            policy=policy,
            taxonomy=taxonomy,
        ),
        bundle,
    )

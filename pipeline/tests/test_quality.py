import json
import shutil
from datetime import datetime, timezone
from pathlib import Path

import pytest
from cid_insights.analysis_catalog import (
    semantic_audit_allows_bundle,
    semantic_audit_allows_directory,
)
from cid_insights.analysis_provenance import analysis_bundle_meets_publication_policy
from cid_insights.contracts.analysis import (
    AnalysisJob,
    ContentQualitySelfReview,
    PriorAnalysisReference,
    PriorSemanticAnchor,
    SourceRecordInput,
)
from cid_insights.contracts.files import bind_analysis_job, load_analysis_bundle
from cid_insights.contracts.review import AnalysisProcessingSummary, ReviewDisposition
from cid_insights.quality import (
    load_analysis_job,
    load_quality_policy,
    load_taxonomy,
    review_analysis_bundle,
    validate_analysis_job_output,
)
from cid_insights.research_attempts import begin_research_attempt, finish_research_attempt
from cid_insights.workflows.daily import DailyPhase, DailyRunState, create_daily_run_workspace
from cid_insights.workflows.review import process_analysis_outputs, resume_review_job
from pydantic import ValidationError

ANALYSIS_BUNDLE_FIXTURE = Path("tests/fixtures/analysis-bundle")
QUALITY_POLICY = Path("config/quality/defaults.json")
TAXONOMY = Path("config/taxonomy/2026.2.json")
DAILY_SCHEDULE = Path("config/schedules/daily.json")
REAL_ANALYSIS_JOB = Path("tests/fixtures/opentypeless-analysis-job.json")
LEGACY_ANALYSIS_ARTIFACT = Path(
    "data/quarantine/analysis-artifacts/"
    "project-31c289066f0b7a4c2552/analysis-opentypeless-20260729-b0062ac"
)
FORMAL_ANALYSIS_ARTIFACTS = Path("data/analysis-artifacts")


def _content_quality_review(policy_version: str, checks: dict[str, bool]) -> dict:
    return {
        "schema_version": "1.0",
        "policy_version": policy_version,
        "project_id": "project-deadbeef",
        "prior_analysis_id": "analysis-prior",
        "new_analysis_id": "analysis-new",
        "fact_inventory": [{"statement": "当前项目提供具体能力", "evidence_ids": ["ev-1"]}],
        "rewritten_fields": ["editorial.one_sentence"],
        "preserved_fields": [],
        "unknown_boundaries": [],
        "checks": checks,
        "decision": "pass",
        "notes": [],
    }


def test_content_quality_review_policies_require_their_semantic_declarations() -> None:
    base_checks = {
        "project_identity_consistent": True,
        "source_description_preserved": True,
        "specific_user_task_or_scenario": True,
        "specific_product_capability_or_workflow": True,
        "specific_problem_or_outcome": True,
        "no_cross_project_content": True,
        "no_unsupported_fact": True,
        "no_generic_filler": True,
        "one_sentence_syntax_is_natural": True,
        "brief_consistent_with_analysis": True,
    }

    base_review = ContentQualitySelfReview.model_validate(
        _content_quality_review("content-quality-refresh-1.0", base_checks)
    )
    assert base_review.policy_version == "content-quality-refresh-1.0"

    with pytest.raises(ValidationError, match="requires semantic declarations"):
        ContentQualitySelfReview.model_validate(
            _content_quality_review("content-quality-refresh-1.1", base_checks)
        )

    expanded_checks = {
        **base_checks,
        "free_text_uses_natural_project_specific_language": True,
        "free_text_has_no_taxonomy_placeholders": True,
        "one_sentence_does_not_default_to_audience_template": True,
        "prior_supported_semantic_concepts_preserved": True,
    }
    expanded_review = ContentQualitySelfReview.model_validate(
        _content_quality_review("content-quality-refresh-1.1", expanded_checks)
    )
    assert expanded_review.policy_version == "content-quality-refresh-1.1"

    with pytest.raises(ValidationError, match="requires semantic declarations"):
        ContentQualitySelfReview.model_validate(
            _content_quality_review("content-quality-refresh-1.2", expanded_checks)
        )

    latest_checks = {
        **expanded_checks,
        "one_sentence_uses_assigned_editorial_angle": True,
        "one_sentence_avoids_project_name_ba_jiang_default": True,
    }
    latest_review = ContentQualitySelfReview.model_validate(
        _content_quality_review("content-quality-refresh-1.2", latest_checks)
    )
    assert latest_review.policy_version == "content-quality-refresh-1.2"

    with pytest.raises(ValidationError, match="requires semantic declarations"):
        ContentQualitySelfReview.model_validate(
            _content_quality_review("content-quality-refresh-1.3", latest_checks)
        )

    current_checks = {
        **latest_checks,
        "user_visible_conclusions_use_natural_chinese": True,
        "free_text_has_no_internal_status_literals": True,
    }
    current_review = ContentQualitySelfReview.model_validate(
        _content_quality_review("content-quality-refresh-1.3", current_checks)
    )
    assert current_review.policy_version == "content-quality-refresh-1.3"


def test_content_quality_policy_14_requires_anchor_coverage_schema() -> None:
    checks = {
        "project_identity_consistent": True,
        "source_description_preserved": True,
        "specific_user_task_or_scenario": True,
        "specific_product_capability_or_workflow": True,
        "specific_problem_or_outcome": True,
        "no_cross_project_content": True,
        "no_unsupported_fact": True,
        "no_generic_filler": True,
        "one_sentence_syntax_is_natural": True,
        "brief_consistent_with_analysis": True,
        "free_text_uses_natural_project_specific_language": True,
        "free_text_has_no_taxonomy_placeholders": True,
        "one_sentence_does_not_default_to_audience_template": True,
        "prior_supported_semantic_concepts_preserved": True,
        "one_sentence_uses_assigned_editorial_angle": True,
        "one_sentence_avoids_project_name_ba_jiang_default": True,
        "user_visible_conclusions_use_natural_chinese": True,
        "free_text_has_no_internal_status_literals": True,
    }
    payload = _content_quality_review("content-quality-refresh-1.4", checks)
    with pytest.raises(ValidationError, match="requires self-review schema 1.1"):
        ContentQualitySelfReview.model_validate(payload)

    payload["schema_version"] = "1.1"
    payload["prior_anchor_resolutions"] = [
        {
            "anchor_id": "anchor-0123456789abcdef",
            "disposition": "preserved",
            "new_paths": ["product_model.core_capabilities[0]"],
        }
    ]
    review = ContentQualitySelfReview.model_validate(payload)
    assert review.prior_anchor_resolutions[0].disposition == "preserved"

    payload["policy_version"] = "content-quality-refresh-1.5"
    review = ContentQualitySelfReview.model_validate(payload)
    assert review.policy_version == "content-quality-refresh-1.5"


def test_content_quality_policy_16_requires_complete_structured_evidence_audit() -> None:
    bundle = load_analysis_bundle(ANALYSIS_BUNDLE_FIXTURE)
    checks = {
        "project_identity_consistent": True,
        "source_description_preserved": True,
        "specific_user_task_or_scenario": True,
        "specific_product_capability_or_workflow": True,
        "specific_problem_or_outcome": True,
        "no_cross_project_content": True,
        "no_unsupported_fact": True,
        "no_generic_filler": True,
        "one_sentence_syntax_is_natural": True,
        "brief_consistent_with_analysis": True,
        "free_text_uses_natural_project_specific_language": True,
        "free_text_has_no_taxonomy_placeholders": True,
        "one_sentence_does_not_default_to_audience_template": True,
        "prior_supported_semantic_concepts_preserved": True,
        "one_sentence_uses_assigned_editorial_angle": True,
        "one_sentence_avoids_project_name_ba_jiang_default": True,
        "user_visible_conclusions_use_natural_chinese": True,
        "free_text_has_no_internal_status_literals": True,
    }
    review_payload = _content_quality_review("content-quality-refresh-1.6", checks)
    review_payload.update(
        {
            "schema_version": "1.2",
            "project_id": bundle.analysis.project_id,
            "new_analysis_id": bundle.analysis.analysis_id,
            "fact_inventory": [
                {
                    "statement": "当前项目提供具体能力",
                    "evidence_ids": [bundle.evidence.evidence[0].evidence_id],
                }
            ],
        }
    )
    with pytest.raises(ValidationError, match="requires structured claim"):
        ContentQualitySelfReview.model_validate(review_payload)

    first_claim = bundle.analysis.claims[0]
    review_payload["claim_evidence_resolutions"] = [
        {
            "claim_id": first_claim.claim_id,
            "atomic_facts": [
                {
                    "statement": first_claim.statement,
                    "evidence_ids": first_claim.evidence_ids,
                }
            ],
        }
    ]
    review_payload["user_visible_fact_coverage"] = [
        {
            "path": "editorial.short_summary",
            "statement": "摘要复述了当前项目的证据化事实。",
            "claim_ids": [first_claim.claim_id],
        }
    ]
    review = ContentQualitySelfReview.model_validate(review_payload)
    payload = bundle.model_dump(mode="json")
    payload["content_quality_self_review"] = review.model_dump(mode="json")
    with pytest.raises(ValidationError, match="must exactly cover analysis claims"):
        type(bundle).model_validate(payload)

    review_payload["claim_evidence_resolutions"] = [
        {
            "claim_id": claim.claim_id,
            "atomic_facts": [
                {
                    "statement": claim.statement,
                    "evidence_ids": claim.evidence_ids,
                }
            ],
        }
        for claim in bundle.analysis.claims
    ]
    payload["content_quality_self_review"] = ContentQualitySelfReview.model_validate(
        review_payload
    ).model_dump(mode="json")
    assert type(bundle).model_validate(payload).content_quality_self_review is not None


def test_content_quality_policy_17_requires_atomic_quote_in_evidence_excerpt() -> None:
    bundle = load_analysis_bundle(ANALYSIS_BUNDLE_FIXTURE)
    checks = {
        "project_identity_consistent": True,
        "source_description_preserved": True,
        "specific_user_task_or_scenario": True,
        "specific_product_capability_or_workflow": True,
        "specific_problem_or_outcome": True,
        "no_cross_project_content": True,
        "no_unsupported_fact": True,
        "no_generic_filler": True,
        "one_sentence_syntax_is_natural": True,
        "brief_consistent_with_analysis": True,
        "free_text_uses_natural_project_specific_language": True,
        "free_text_has_no_taxonomy_placeholders": True,
        "one_sentence_does_not_default_to_audience_template": True,
        "prior_supported_semantic_concepts_preserved": True,
        "one_sentence_uses_assigned_editorial_angle": True,
        "one_sentence_avoids_project_name_ba_jiang_default": True,
        "user_visible_conclusions_use_natural_chinese": True,
        "free_text_has_no_internal_status_literals": True,
    }
    review_payload = _content_quality_review("content-quality-refresh-1.7", checks)
    review_payload.update(
        {
            "schema_version": "1.3",
            "project_id": bundle.analysis.project_id,
            "new_analysis_id": bundle.analysis.analysis_id,
            "fact_inventory": [
                {
                    "statement": "当前项目提供具体能力",
                    "evidence_ids": [bundle.evidence.evidence[0].evidence_id],
                }
            ],
            "claim_evidence_resolutions": [
                {
                    "claim_id": claim.claim_id,
                    "atomic_facts": [
                        {
                            "statement": claim.statement,
                            "supports": [
                                {
                                    "evidence_id": claim.evidence_ids[0],
                                    "excerpt_quote": "不存在于摘录中的文字",
                                }
                            ],
                        }
                    ],
                }
                for claim in bundle.analysis.claims
            ],
            "user_visible_fact_coverage": [
                {
                    "path": "editorial.short_summary",
                    "statement": "摘要复述了当前项目的证据化事实。",
                    "claim_ids": [bundle.analysis.claims[0].claim_id],
                }
            ],
        }
    )
    payload = bundle.model_dump(mode="json")
    payload["content_quality_self_review"] = ContentQualitySelfReview.model_validate(
        review_payload
    ).model_dump(mode="json")
    with pytest.raises(ValidationError, match="quote must occur verbatim"):
        type(bundle).model_validate(payload)

    for resolution, claim in zip(
        review_payload["claim_evidence_resolutions"],
        bundle.analysis.claims,
        strict=True,
    ):
        evidence = next(
            item for item in bundle.evidence.evidence if item.evidence_id == claim.evidence_ids[0]
        )
        resolution["atomic_facts"][0]["supports"][0]["excerpt_quote"] = evidence.excerpt[:20]
    payload["content_quality_self_review"] = ContentQualitySelfReview.model_validate(
        review_payload
    ).model_dump(mode="json")
    assert type(bundle).model_validate(payload).content_quality_self_review is not None


def test_content_quality_refresh_rejects_older_self_review_policy(
    tmp_path: Path,
) -> None:
    run_directory = create_daily_run_workspace(tmp_path, "stale-content-policy-run")
    output_directory = _create_job(
        run_directory=run_directory,
        job_id="stale-content-policy-check",
    )
    bundle = load_analysis_bundle(output_directory)
    review_payload = _content_quality_review(
        "content-quality-refresh-1.5",
        {
            "project_identity_consistent": True,
            "source_description_preserved": True,
            "specific_user_task_or_scenario": True,
            "specific_product_capability_or_workflow": True,
            "specific_problem_or_outcome": True,
            "no_cross_project_content": True,
            "no_unsupported_fact": True,
            "no_generic_filler": True,
            "one_sentence_syntax_is_natural": True,
            "brief_consistent_with_analysis": True,
            "free_text_uses_natural_project_specific_language": True,
            "free_text_has_no_taxonomy_placeholders": True,
            "one_sentence_does_not_default_to_audience_template": True,
            "prior_supported_semantic_concepts_preserved": True,
            "one_sentence_uses_assigned_editorial_angle": True,
            "one_sentence_avoids_project_name_ba_jiang_default": True,
            "user_visible_conclusions_use_natural_chinese": True,
            "free_text_has_no_internal_status_literals": True,
        },
    )
    review_payload.update(
        {
            "schema_version": "1.1",
            "project_id": bundle.analysis.project_id,
            "new_analysis_id": bundle.analysis.analysis_id,
            "fact_inventory": [
                {
                    "statement": "当前项目提供具体能力",
                    "evidence_ids": [bundle.evidence.evidence[0].evidence_id],
                }
            ],
            "prior_anchor_resolutions": [
                {
                    "anchor_id": "anchor-0123456789abcdef",
                    "disposition": "preserved",
                    "new_paths": ["editorial.one_sentence"],
                }
            ],
        }
    )
    checked_bundle = bundle.model_copy(
        update={
            "content_quality_self_review": ContentQualitySelfReview.model_validate(review_payload)
        }
    )
    job = load_analysis_job(
        run_directory / "jobs/pending/stale-content-policy-check/analysis-job.json"
    )
    job = job.model_copy(update={"required_content_quality_policy": "content-quality-refresh-1.7"})
    decision = review_analysis_bundle(
        job=job,
        bundle=checked_bundle,
        policy=load_quality_policy(QUALITY_POLICY),
        taxonomy=load_taxonomy(TAXONOMY),
    )
    check = next(
        check for check in decision.checks if check.check_id == "content_quality_policy_current"
    )
    assert check.status.value == "failed"


@pytest.mark.parametrize("job_schema_version", ["1.7", "1.8"])
def test_job_binding_rejects_missing_prior_anchor_resolutions(
    job_schema_version: str,
) -> None:
    bundle = load_analysis_bundle(ANALYSIS_BUNDLE_FIXTURE)
    review_payload = _content_quality_review(
        "content-quality-refresh-1.5",
        {
            "project_identity_consistent": True,
            "source_description_preserved": True,
            "specific_user_task_or_scenario": True,
            "specific_product_capability_or_workflow": True,
            "specific_problem_or_outcome": True,
            "no_cross_project_content": True,
            "no_unsupported_fact": True,
            "no_generic_filler": True,
            "one_sentence_syntax_is_natural": True,
            "brief_consistent_with_analysis": True,
            "free_text_uses_natural_project_specific_language": True,
            "free_text_has_no_taxonomy_placeholders": True,
            "one_sentence_does_not_default_to_audience_template": True,
            "prior_supported_semantic_concepts_preserved": True,
            "one_sentence_uses_assigned_editorial_angle": True,
            "one_sentence_avoids_project_name_ba_jiang_default": True,
            "user_visible_conclusions_use_natural_chinese": True,
            "free_text_has_no_internal_status_literals": True,
        },
    )
    review_payload.update(
        {
            "schema_version": "1.1",
            "project_id": bundle.analysis.project_id,
            "prior_analysis_id": "analysis-prior",
            "new_analysis_id": bundle.analysis.analysis_id,
            "fact_inventory": [
                {
                    "statement": "当前项目提供具体能力",
                    "evidence_ids": [bundle.evidence.evidence[0].evidence_id],
                }
            ],
            "prior_anchor_resolutions": [],
        }
    )
    unchecked_bundle = bundle.model_copy(
        update={
            "content_quality_self_review": ContentQualitySelfReview.model_validate(review_payload)
        }
    )
    job = AnalysisJob(
        schema_version=job_schema_version,
        job_id=bundle.run.job_id,
        run_id="content-quality-refresh-test",
        project_id=bundle.analysis.project_id,
        required_analysis_id=bundle.analysis.analysis_id,
        source_fingerprint=bundle.run.source_fingerprint,
        reason="content_quality_refresh",
        source_record=SourceRecordInput(
            name=bundle.analysis.identity.project_name,
            description="用于验证 prior 语义锚点门禁。",
            developer=bundle.analysis.identity.developer_name,
            project_url=bundle.analysis.identity.primary_url,
            github_url=bundle.analysis.identity.repository_url,
            source_board="general",
            collected_on="2026-08-12",
        ),
        research_targets=["upstream_record"],
        required_schema=f"project-analysis-{bundle.analysis.schema_version}",
        prompt_version=bundle.run.prompt_version,
        evidence_snapshot_requirement="required",
        taxonomy_version=bundle.run.taxonomy_version,
        output_directory="output",
        trigger_mode="content_quality_refresh",
        triggered_via="owner_control",
        requested_at=datetime(2026, 8, 12, tzinfo=timezone.utc),
        required_model=bundle.run.model,
        required_reasoning_effort="medium",
        required_service_tier="standard",
        analysis_mode="content_quality_refresh",
        prior_analysis=PriorAnalysisReference(
            analysis_id="analysis-prior",
            schema_version="2.2",
            bundle_sha256="a" * 64,
        ),
        prior_semantic_anchors=[
            PriorSemanticAnchor(
                anchor_id="anchor-0123456789abcdef",
                prior_path="editorial.one_sentence",
                statement_sha256="b" * 64,
            )
        ],
        required_content_quality_policy=(
            "content-quality-refresh-1.7" if job_schema_version == "1.8" else None
        ),
    )

    with pytest.raises(ValueError, match="exactly cover the Job anchors"):
        bind_analysis_job(unchecked_bundle, job)


def _create_job(
    *,
    run_directory: Path,
    job_id: str,
    with_output: bool = True,
    schema_version: str = "1.1",
    execution_surface: str | None = None,
) -> Path:
    job_directory = run_directory / "jobs" / "pending" / job_id
    output_directory = job_directory / "output"
    output_directory.mkdir(parents=True)
    job = AnalysisJob(
        schema_version=schema_version,
        job_id=job_id,
        run_id=run_directory.name,
        project_id="project-demo",
        source_fingerprint="a" * 64,
        reason="project_added",
        source_record=SourceRecordInput(
            name="示例项目",
            description="用于测试的合成项目",
            developer="示例开发者",
            project_url="https://example.com",
            github_url="https://github.com/example/example",
            source_board="general",
            collected_on="2026-07-29",
        ),
        research_targets=["upstream_record", "project_homepage", "github_readme"],
        required_schema="project-analysis-2.2",
        evidence_snapshot_requirement="required",
        taxonomy_version="2026.2",
        output_directory=output_directory.as_posix(),
        trigger_mode=("specified_projects" if schema_version in {"1.2", "1.3"} else None),
        triggered_via="owner_control" if schema_version in {"1.2", "1.3"} else None,
        requested_at=(
            datetime(2026, 7, 29, tzinfo=timezone.utc) if schema_version in {"1.2", "1.3"} else None
        ),
        required_model="gpt-5.6-terra" if schema_version == "1.3" else None,
        required_reasoning_effort="medium" if schema_version == "1.3" else None,
        required_service_tier="standard" if schema_version == "1.3" else None,
    )
    (job_directory / "analysis-job.json").write_text(
        json.dumps(job.model_dump(mode="json"), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    if with_output:
        shutil.copytree(
            ANALYSIS_BUNDLE_FIXTURE,
            output_directory,
            dirs_exist_ok=True,
        )
        agent_run_path = output_directory / "agent-run.json"
        agent_run = json.loads(agent_run_path.read_text(encoding="utf-8"))
        agent_run["job_id"] = job_id
        if execution_surface is not None:
            agent_run["execution_surface"] = execution_surface
            agent_run["orchestration_prompt"] = "prompts/project-insight-run.md"
        if schema_version == "1.3":
            agent_run["schema_version"] = "1.2"
            agent_run["model"] = "gpt-5.6-terra"
            agent_run["reasoning_effort"] = "medium"
            agent_run["service_tier"] = "standard"
        agent_run_path.write_text(
            json.dumps(agent_run, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    return output_directory


def test_new_analysis_jobs_require_the_actual_execution_surface(tmp_path: Path) -> None:
    run_directory = create_daily_run_workspace(tmp_path, "execution-surface-run")
    output_directory = _create_job(
        run_directory=run_directory,
        job_id="missing-execution-surface",
        schema_version="1.2",
    )
    job = load_analysis_job(
        run_directory / "jobs/pending/missing-execution-surface/analysis-job.json"
    )

    decision, _ = validate_analysis_job_output(
        job=job,
        output_directory=output_directory,
        policy=load_quality_policy(QUALITY_POLICY),
        taxonomy=load_taxonomy(TAXONOMY),
    )

    assert decision.disposition is ReviewDisposition.REJECTED
    assert any(
        check.check_id == "execution_context_recorded" and check.status.value == "failed"
        for check in decision.checks
    )

    recorded_output = _create_job(
        run_directory=run_directory,
        job_id="recorded-execution-surface",
        schema_version="1.2",
        execution_surface="codex_cli",
    )
    recorded_job = load_analysis_job(
        run_directory / "jobs/pending/recorded-execution-surface/analysis-job.json"
    )
    recorded_decision, _ = validate_analysis_job_output(
        job=recorded_job,
        output_directory=recorded_output,
        policy=load_quality_policy(QUALITY_POLICY),
        taxonomy=load_taxonomy(TAXONOMY),
    )

    assert any(
        check.check_id == "execution_context_recorded" and check.status.value == "passed"
        for check in recorded_decision.checks
    )


def test_perspective_upgrade_rejects_reused_analysis_id() -> None:
    bundle = load_analysis_bundle(ANALYSIS_BUNDLE_FIXTURE)
    job = AnalysisJob(
        schema_version="1.4",
        job_id="upgrade-analysis",
        run_id="upgrade-run",
        project_id=bundle.analysis.project_id,
        source_fingerprint=bundle.run.source_fingerprint,
        reason="perspective_upgrade",
        source_record=SourceRecordInput(
            name=bundle.analysis.identity.project_name,
            description="Upgrade fixture",
            developer=bundle.analysis.identity.developer_name,
            project_url=bundle.analysis.identity.primary_url,
            github_url=bundle.analysis.identity.repository_url,
            source_board="general",
        ),
        research_targets=["upstream_record"],
        required_schema="project-analysis-2.2",
        prompt_version=bundle.run.prompt_version,
        evidence_snapshot_requirement="required",
        taxonomy_version="2026.2",
        output_directory="output",
        trigger_mode="incremental_queue",
        triggered_via="owner_control",
        requested_at=datetime(2026, 7, 29, tzinfo=timezone.utc),
        required_model="gpt-5.6-terra",
        required_reasoning_effort="medium",
        required_service_tier="standard",
        analysis_mode="perspective_upgrade",
        prior_analysis=PriorAnalysisReference(
            analysis_id=bundle.analysis.analysis_id,
            schema_version="2.1",
            bundle_sha256="b" * 64,
        ),
    )

    decision = review_analysis_bundle(
        job=job,
        bundle=bundle,
        policy=load_quality_policy(QUALITY_POLICY),
        taxonomy=load_taxonomy(TAXONOMY),
    )

    check = next(
        check for check in decision.checks if check.check_id == "upgrade_analysis_id_is_new"
    )
    assert check.status.value == "failed"


def test_processing_routes_approved_review_rejected_and_pending_jobs(
    tmp_path: Path,
) -> None:
    run_directory = create_daily_run_workspace(tmp_path, "quality-run")
    _create_job(run_directory=run_directory, job_id="approved")

    review_output = _create_job(run_directory=run_directory, job_id="review")
    review_analysis_path = review_output / "project-analysis.json"
    review_analysis = json.loads(review_analysis_path.read_text(encoding="utf-8"))
    review_analysis["quality"]["analysis_confidence"] = 0.5
    review_analysis_path.write_text(
        json.dumps(review_analysis, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    rejected_output = _create_job(run_directory=run_directory, job_id="rejected")
    rejected_evidence_path = rejected_output / "evidence.json"
    rejected_evidence = json.loads(rejected_evidence_path.read_text(encoding="utf-8"))
    rejected_evidence["project_id"] = "project-other"
    rejected_evidence_path.write_text(
        json.dumps(rejected_evidence, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    _create_job(run_directory=run_directory, job_id="pending", with_output=False)

    summary_path = process_analysis_outputs(
        run_directory=run_directory,
        quality_policy_path=QUALITY_POLICY,
        taxonomy_path=TAXONOMY,
    )
    summary = AnalysisProcessingSummary.model_validate_json(
        summary_path.read_text(encoding="utf-8")
    )

    assert summary.approved_count == 1
    assert summary.review_required_count == 1
    assert summary.rejected_count == 1
    assert summary.pending_count == 1
    assert (run_directory / "jobs" / "completed" / "approved").is_dir()
    assert (run_directory / "review-queue" / "review").is_dir()
    assert (run_directory / "jobs" / "failed" / "rejected").is_dir()
    assert (run_directory / "jobs" / "pending" / "pending").is_dir()
    assert (
        run_directory
        / "validated"
        / "project-demo"
        / "analysis-project-demo-20260729"
        / "project-analysis.json"
    ).is_file()


def test_processing_completes_duplicate_only_maintenance_run(tmp_path: Path) -> None:
    run_directory = create_daily_run_workspace(tmp_path, "duplicate-only")
    (run_directory / "manual-review-summary.json").write_text("{}\n", encoding="utf-8")
    state_path = run_directory / "run-state.json"
    run_state = DailyRunState.model_validate_json(state_path.read_text(encoding="utf-8"))
    run_state.transition(DailyPhase.PREPARED, "No jobs were created.")
    state_path.write_text(run_state.model_dump_json(indent=2) + "\n", encoding="utf-8")

    process_analysis_outputs(
        run_directory=run_directory,
        quality_policy_path=QUALITY_POLICY,
        taxonomy_path=TAXONOMY,
    )

    completed_state = DailyRunState.model_validate_json(state_path.read_text(encoding="utf-8"))
    assert completed_state.phase is DailyPhase.COMPLETED
    assert completed_state.job_counts == {
        "approved": 0,
        "review_required": 0,
        "rejected": 0,
        "pending": 0,
    }


def test_processing_persists_successful_research_attempt_history(
    tmp_path: Path,
) -> None:
    run_directory = create_daily_run_workspace(tmp_path, "attempt-audit-run")
    _create_job(
        run_directory=run_directory,
        job_id="attempt-audit",
        schema_version="1.3",
        execution_surface="chatgpt_desktop_session",
    )
    job_directory = run_directory / "jobs" / "pending" / "attempt-audit"
    begin_research_attempt(
        job_directory=job_directory,
        schedule_path=DAILY_SCHEDULE,
        now=datetime(2026, 7, 29, 0, 15, tzinfo=timezone.utc),
    )
    finish_research_attempt(
        job_directory=job_directory,
        outcome="success",
        now=datetime(2026, 7, 29, 0, 30, tzinfo=timezone.utc),
    )

    process_analysis_outputs(
        run_directory=run_directory,
        quality_policy_path=QUALITY_POLICY,
        taxonomy_path=TAXONOMY,
    )

    validated_directory = (
        run_directory / "validated" / "project-demo" / "analysis-project-demo-20260729"
    )
    bundle = load_analysis_bundle(validated_directory)
    assert bundle.research_attempts is not None
    assert bundle.research_attempts.succeeded
    assert len(bundle.research_attempts.attempts) == 1
    assert bundle.job is not None
    assert bundle.execution is not None
    assert bundle.execution.model == bundle.run.model
    assert bundle.execution.service_tier == bundle.run.service_tier
    assert bundle.execution.execution_surface == "chatgpt_desktop_session"
    assert bundle.execution.orchestration_prompt == "prompts/project-insight-run.md"
    assert bundle.execution.completed_at == bundle.run.completed_at
    assert bundle.execution.artifact_directory == ("project-demo/analysis-project-demo-20260729")
    assert "project-analysis.json" in bundle.execution.result_files
    assert "analysis-job.json" in bundle.execution.result_files
    assert "analysis-execution.json" in bundle.execution.result_files


def test_processing_quarantines_non_authoritative_agent_execution_record(
    tmp_path: Path,
) -> None:
    run_directory = create_daily_run_workspace(tmp_path, "agent-execution-run")
    output_directory = _create_job(
        run_directory=run_directory,
        job_id="agent-execution",
    )
    (output_directory / "analysis-execution.json").write_text(
        json.dumps({"result_files": ["duplicate", "duplicate"]}),
        encoding="utf-8",
    )

    process_analysis_outputs(
        run_directory=run_directory,
        quality_policy_path=QUALITY_POLICY,
        taxonomy_path=TAXONOMY,
    )

    validated_directory = (
        run_directory / "validated" / "project-demo" / "analysis-project-demo-20260729"
    )
    bundle = load_analysis_bundle(validated_directory)
    assert bundle.execution is not None
    assert len(bundle.execution.result_files) == len(set(bundle.execution.result_files))
    completed_output = next((run_directory / "jobs/completed").glob("*/output"))
    assert (completed_output / "analysis-execution.agent-output.json").is_file()
    assert not (completed_output / "analysis-execution.json").is_file()


def test_review_resolution_is_fingerprinted_and_persisted_with_validated_analysis(
    tmp_path: Path,
) -> None:
    run_directory = create_daily_run_workspace(tmp_path, "review-audit-run")
    state_path = run_directory / "run-state.json"
    state = DailyRunState.model_validate_json(state_path.read_text(encoding="utf-8"))
    state.transition(DailyPhase.PREPARED, "Review audit fixture is ready.")
    state_path.write_text(state.model_dump_json(indent=2) + "\n", encoding="utf-8")
    review_output = _create_job(run_directory=run_directory, job_id="review-audit")
    analysis_path = review_output / "project-analysis.json"
    analysis = json.loads(analysis_path.read_text(encoding="utf-8"))
    analysis["quality"]["review_required"] = True
    analysis["quality"]["review_reasons"] = ["Official sources require human reconciliation."]
    analysis_path.write_text(
        json.dumps(analysis, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    agent_run_path = review_output / "agent-run.json"
    agent_run = json.loads(agent_run_path.read_text(encoding="utf-8"))
    agent_run["status"] = "needs_review"
    agent_run_path.write_text(
        json.dumps(agent_run, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    process_analysis_outputs(
        run_directory=run_directory,
        quality_policy_path=QUALITY_POLICY,
        taxonomy_path=TAXONOMY,
    )
    review_directory = run_directory / "review-queue" / "review-audit"
    initial_decision = json.loads(
        (review_directory / "output/review-decision.json").read_text(encoding="utf-8")
    )
    assert initial_decision["bundle_sha256"]

    reviewed_analysis_path = review_directory / "output/project-analysis.json"
    reviewed_analysis = json.loads(reviewed_analysis_path.read_text(encoding="utf-8"))
    reviewed_analysis["quality"]["review_required"] = False
    reviewed_analysis["quality"]["review_reasons"] = []
    reviewed_analysis["taxonomy"]["taxonomy_suggestions"] = [
        "Needs governance review before publication."
    ]
    reviewed_analysis_path.write_text(
        json.dumps(reviewed_analysis, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    resume_review_job(
        run_directory=run_directory,
        job_id="review-audit",
        reviewer_note="Reconciled the official sources and cleared the explicit review request.",
    )
    process_analysis_outputs(
        run_directory=run_directory,
        quality_policy_path=QUALITY_POLICY,
        taxonomy_path=TAXONOMY,
    )
    second_review_directory = run_directory / "review-queue" / "review-audit"
    first_resolution = json.loads(
        (second_review_directory / "review-resolution.json").read_text(encoding="utf-8")
    )
    second_review_analysis_path = second_review_directory / "output/project-analysis.json"
    second_review_analysis = json.loads(second_review_analysis_path.read_text(encoding="utf-8"))
    second_review_analysis["taxonomy"]["taxonomy_suggestions"] = []
    second_review_analysis_path.write_text(
        json.dumps(second_review_analysis, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    resume_review_job(
        run_directory=run_directory,
        job_id="review-audit",
        reviewer_note="Governance review declined the proposed taxonomy term.",
    )
    process_analysis_outputs(
        run_directory=run_directory,
        quality_policy_path=QUALITY_POLICY,
        taxonomy_path=TAXONOMY,
    )

    validated_directory = (
        run_directory / "validated" / "project-demo" / "analysis-project-demo-20260729"
    )
    bundle = load_analysis_bundle(validated_directory)
    assert bundle.review_resolution is not None
    assert bundle.review_resolution.initial_disposition is ReviewDisposition.REVIEW_REQUIRED
    assert bundle.review_resolution.content_changed is True
    assert (
        bundle.review_resolution.initial_bundle_sha256 == first_resolution["initial_bundle_sha256"]
    )
    assert (
        bundle.review_resolution.initial_bundle_sha256
        != bundle.review_resolution.resolved_bundle_sha256
    )


@pytest.mark.skipif(
    not LEGACY_ANALYSIS_ARTIFACT.is_dir(),
    reason="requires the private quarantined legacy corpus",
)
def test_legacy_gpt5_analysis_is_rejected_by_publication_policy() -> None:
    decision, bundle = validate_analysis_job_output(
        job=load_analysis_job(REAL_ANALYSIS_JOB),
        output_directory=LEGACY_ANALYSIS_ARTIFACT,
        policy=load_quality_policy(QUALITY_POLICY),
        taxonomy=load_taxonomy(TAXONOMY),
    )

    assert bundle is not None
    assert decision.disposition is ReviewDisposition.REJECTED
    assert any("minimum model family is gpt-5.6" in reason for reason in decision.reasons)


def test_uncontrolled_semantic_tags_cannot_silently_enter_metrics(
    tmp_path: Path,
) -> None:
    run_directory = create_daily_run_workspace(tmp_path, "taxonomy-run")
    output_directory = _create_job(
        run_directory=run_directory,
        job_id="taxonomy-check",
    )
    analysis_path = output_directory / "project-analysis.json"
    analysis = json.loads(analysis_path.read_text(encoding="utf-8"))
    analysis["taxonomy"]["primary_jtbd"] = "invented_job"
    analysis_path.write_text(
        json.dumps(analysis, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    decision, _ = validate_analysis_job_output(
        job=load_analysis_job(run_directory / "jobs/pending/taxonomy-check/analysis-job.json"),
        output_directory=output_directory,
        policy=load_quality_policy(QUALITY_POLICY),
        taxonomy=load_taxonomy(TAXONOMY),
    )

    assert decision.disposition is ReviewDisposition.REJECTED
    assert any(
        check.check_id == "primary_jtbd_is_controlled" and check.status.value == "failed"
        for check in decision.checks
    )


def test_project_brief_must_match_fixed_content_contract(tmp_path: Path) -> None:
    run_directory = create_daily_run_workspace(tmp_path, "brief-contract-run")
    output_directory = _create_job(
        run_directory=run_directory,
        job_id="brief-contract-check",
    )
    brief_path = output_directory / "project-brief.md"
    brief = brief_path.read_text(encoding="utf-8")
    brief_path.write_text(
        brief.replace("## 谁会使用它", "## 使用者", 1),
        encoding="utf-8",
    )

    decision, _ = validate_analysis_job_output(
        job=load_analysis_job(
            run_directory / "jobs/pending/brief-contract-check/analysis-job.json"
        ),
        output_directory=output_directory,
        policy=load_quality_policy(QUALITY_POLICY),
        taxonomy=load_taxonomy(TAXONOMY),
    )

    assert decision.disposition is ReviewDisposition.REJECTED
    assert any(
        check.check_id == "brief_sections_match_contract" and check.status.value == "failed"
        for check in decision.checks
    )


def test_project_brief_one_sentence_cannot_drift_from_json(tmp_path: Path) -> None:
    run_directory = create_daily_run_workspace(tmp_path, "brief-drift-run")
    output_directory = _create_job(
        run_directory=run_directory,
        job_id="brief-drift-check",
    )
    brief_path = output_directory / "project-brief.md"
    brief = brief_path.read_text(encoding="utf-8")
    brief_path.write_text(
        brief.replace("结构化项目研究工作流", "一次性自由文本回答", 1),
        encoding="utf-8",
    )

    decision, _ = validate_analysis_job_output(
        job=load_analysis_job(run_directory / "jobs/pending/brief-drift-check/analysis-job.json"),
        output_directory=output_directory,
        policy=load_quality_policy(QUALITY_POLICY),
        taxonomy=load_taxonomy(TAXONOMY),
    )

    assert decision.disposition is ReviewDisposition.REJECTED
    assert any(
        check.check_id == "brief_one_sentence_matches_analysis" and check.status.value == "failed"
        for check in decision.checks
    )


def test_one_sentence_word_choice_is_not_a_deterministic_quality_gate(tmp_path: Path) -> None:
    run_directory = create_daily_run_workspace(tmp_path, "brief-language-run")
    output_directory = _create_job(
        run_directory=run_directory,
        job_id="brief-language-check",
    )
    old_sentence = "面向独立开发者，通过结构化项目研究工作流降低生态调研与产品比较的成本。"
    new_sentence = (
        "输入项目资料后，结构化研究工作流会整理证据、产品定位与技术结论，供独立开发者比较项目。"
    )
    analysis_path = output_directory / "project-analysis.json"
    analysis = json.loads(analysis_path.read_text(encoding="utf-8"))
    analysis["editorial"]["one_sentence"] = new_sentence
    analysis_path.write_text(
        json.dumps(analysis, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    brief_path = output_directory / "project-brief.md"
    brief_path.write_text(
        brief_path.read_text(encoding="utf-8").replace(old_sentence, new_sentence, 1),
        encoding="utf-8",
    )

    decision, _ = validate_analysis_job_output(
        job=load_analysis_job(
            run_directory / "jobs/pending/brief-language-check/analysis-job.json"
        ),
        output_directory=output_directory,
        policy=load_quality_policy(QUALITY_POLICY),
        taxonomy=load_taxonomy(TAXONOMY),
    )

    assert decision.disposition is ReviewDisposition.APPROVED
    assert "one_sentence_expresses_audience_and_mechanism" not in {
        check.check_id for check in decision.checks
    }


def test_project_prompt_218_rejects_taxonomy_ids_in_user_facing_text(
    tmp_path: Path,
) -> None:
    run_directory = create_daily_run_workspace(tmp_path, "free-text-taxonomy-run")
    output_directory = _create_job(
        run_directory=run_directory,
        job_id="free-text-taxonomy-check",
    )
    job_path = run_directory / "jobs/pending/free-text-taxonomy-check/analysis-job.json"
    job_payload = json.loads(job_path.read_text(encoding="utf-8"))
    job_payload["prompt_version"] = "project-research-2.18"
    job_path.write_text(
        json.dumps(job_payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    agent_run_path = output_directory / "agent-run.json"
    agent_run = json.loads(agent_run_path.read_text(encoding="utf-8"))
    agent_run["prompt_version"] = "project-research-2.18"
    agent_run_path.write_text(
        json.dumps(agent_run, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    analysis_path = output_directory / "project-analysis.json"
    analysis = json.loads(analysis_path.read_text(encoding="utf-8"))
    analysis["problem_model"]["target_users"] = ["general_users", "content_creators"]
    analysis_path.write_text(
        json.dumps(analysis, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    decision, _ = validate_analysis_job_output(
        job=load_analysis_job(job_path),
        output_directory=output_directory,
        policy=load_quality_policy(QUALITY_POLICY),
        taxonomy=load_taxonomy(TAXONOMY),
    )

    assert decision.disposition is ReviewDisposition.REJECTED
    taxonomy_check = next(
        check for check in decision.checks if check.check_id == "free_text_excludes_taxonomy_ids"
    )
    assert taxonomy_check.status.value == "failed"
    assert "general_users" in taxonomy_check.message
    assert "content_creators" in taxonomy_check.message


def test_project_prompt_218_rejects_taxonomy_ids_in_jobs_to_be_done(
    tmp_path: Path,
) -> None:
    run_directory = create_daily_run_workspace(tmp_path, "jobs-taxonomy-run")
    output_directory = _create_job(
        run_directory=run_directory,
        job_id="jobs-taxonomy-check",
    )
    job_path = run_directory / "jobs/pending/jobs-taxonomy-check/analysis-job.json"
    job_payload = json.loads(job_path.read_text(encoding="utf-8"))
    job_payload["prompt_version"] = "project-research-2.18"
    job_path.write_text(
        json.dumps(job_payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    agent_run_path = output_directory / "agent-run.json"
    agent_run = json.loads(agent_run_path.read_text(encoding="utf-8"))
    agent_run["prompt_version"] = "project-research-2.18"
    agent_run_path.write_text(
        json.dumps(agent_run, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    analysis_path = output_directory / "project-analysis.json"
    analysis = json.loads(analysis_path.read_text(encoding="utf-8"))
    analysis["problem_model"]["jobs_to_be_done"] = ["build_software", "entertain"]
    analysis_path.write_text(
        json.dumps(analysis, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    decision, _ = validate_analysis_job_output(
        job=load_analysis_job(job_path),
        output_directory=output_directory,
        policy=load_quality_policy(QUALITY_POLICY),
        taxonomy=load_taxonomy(TAXONOMY),
    )

    assert decision.disposition is ReviewDisposition.REJECTED
    taxonomy_check = next(
        check for check in decision.checks if check.check_id == "free_text_excludes_taxonomy_ids"
    )
    assert taxonomy_check.status.value == "failed"
    assert "build_software" in taxonomy_check.message
    assert "entertain" in taxonomy_check.message


def test_project_prompt_218_rejects_plain_taxonomy_ids_in_core_capabilities(
    tmp_path: Path,
) -> None:
    run_directory = create_daily_run_workspace(tmp_path, "capability-taxonomy-run")
    output_directory = _create_job(
        run_directory=run_directory,
        job_id="capability-taxonomy-check",
    )
    job_path = run_directory / "jobs/pending/capability-taxonomy-check/analysis-job.json"
    job_payload = json.loads(job_path.read_text(encoding="utf-8"))
    job_payload["prompt_version"] = "project-research-2.18"
    job_path.write_text(
        json.dumps(job_payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    agent_run_path = output_directory / "agent-run.json"
    agent_run = json.loads(agent_run_path.read_text(encoding="utf-8"))
    agent_run["prompt_version"] = "project-research-2.18"
    agent_run_path.write_text(
        json.dumps(agent_run, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    analysis_path = output_directory / "project-analysis.json"
    analysis = json.loads(analysis_path.read_text(encoding="utf-8"))
    analysis["product_model"]["core_capabilities"] = ["generation", "collaboration"]
    analysis_path.write_text(
        json.dumps(analysis, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    decision, _ = validate_analysis_job_output(
        job=load_analysis_job(job_path),
        output_directory=output_directory,
        policy=load_quality_policy(QUALITY_POLICY),
        taxonomy=load_taxonomy(TAXONOMY),
    )

    assert decision.disposition is ReviewDisposition.REJECTED
    taxonomy_check = next(
        check for check in decision.checks if check.check_id == "free_text_excludes_taxonomy_ids"
    )
    assert taxonomy_check.status.value == "failed"
    assert "generation" in taxonomy_check.message
    assert "collaboration" in taxonomy_check.message

    analysis["product_model"]["core_capabilities"] = ["生成项目内容并支持协作"]
    analysis["quality"]["unknown_fields"] = ["deployment"]
    analysis_path.write_text(
        json.dumps(analysis, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    decision, _ = validate_analysis_job_output(
        job=load_analysis_job(job_path),
        output_directory=output_directory,
        policy=load_quality_policy(QUALITY_POLICY),
        taxonomy=load_taxonomy(TAXONOMY),
    )
    taxonomy_check = next(
        check for check in decision.checks if check.check_id == "free_text_excludes_taxonomy_ids"
    )
    assert "deployment" not in taxonomy_check.message


def test_content_quality_policy_15_rejects_internal_status_literals(
    tmp_path: Path,
) -> None:
    run_directory = create_daily_run_workspace(tmp_path, "internal-unknown-label-run")
    output_directory = _create_job(
        run_directory=run_directory,
        job_id="internal-unknown-label-check",
    )
    bundle = load_analysis_bundle(output_directory)
    review_payload = _content_quality_review(
        "content-quality-refresh-1.5",
        {
            "project_identity_consistent": True,
            "source_description_preserved": True,
            "specific_user_task_or_scenario": True,
            "specific_product_capability_or_workflow": True,
            "specific_problem_or_outcome": True,
            "no_cross_project_content": True,
            "no_unsupported_fact": True,
            "no_generic_filler": True,
            "one_sentence_syntax_is_natural": True,
            "brief_consistent_with_analysis": True,
            "free_text_uses_natural_project_specific_language": True,
            "free_text_has_no_taxonomy_placeholders": True,
            "one_sentence_does_not_default_to_audience_template": True,
            "prior_supported_semantic_concepts_preserved": True,
            "one_sentence_uses_assigned_editorial_angle": True,
            "one_sentence_avoids_project_name_ba_jiang_default": True,
            "user_visible_conclusions_use_natural_chinese": True,
            "free_text_has_no_internal_status_literals": True,
        },
    )
    review_payload["schema_version"] = "1.1"
    review_payload["project_id"] = bundle.analysis.project_id
    review_payload["new_analysis_id"] = bundle.analysis.analysis_id
    review_payload["prior_anchor_resolutions"] = [
        {
            "anchor_id": "anchor-0123456789abcdef",
            "disposition": "preserved",
            "new_paths": ["editorial.one_sentence"],
        }
    ]
    analysis = bundle.analysis.model_copy(deep=True)
    analysis.quality.unknown_fields = ["current_availability"]
    analysis.product_model.privacy_characteristics = ["unknown"]
    checked_bundle = bundle.model_copy(
        update={
            "analysis": analysis,
            "content_quality_self_review": ContentQualitySelfReview.model_validate(review_payload),
        }
    )
    decision = review_analysis_bundle(
        job=load_analysis_job(
            run_directory / "jobs/pending/internal-unknown-label-check/analysis-job.json"
        ),
        bundle=checked_bundle,
        policy=load_quality_policy(QUALITY_POLICY),
        taxonomy=load_taxonomy(TAXONOMY),
    )

    check = next(
        check
        for check in decision.checks
        if check.check_id == "quality_boundaries_use_natural_language"
    )
    assert check.status.value == "failed"
    assert "current_availability" in check.message
    assert "unknown" in check.message


def test_reported_evidence_coverage_is_independently_recalculated(
    tmp_path: Path,
) -> None:
    run_directory = create_daily_run_workspace(tmp_path, "coverage-run")
    output_directory = _create_job(
        run_directory=run_directory,
        job_id="coverage-check",
    )
    analysis_path = output_directory / "project-analysis.json"
    analysis = json.loads(analysis_path.read_text(encoding="utf-8"))
    analysis["claims"][-1]["evidence_ids"] = []
    analysis_path.write_text(
        json.dumps(analysis, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    agent_run_path = output_directory / "agent-run.json"
    agent_run = json.loads(agent_run_path.read_text(encoding="utf-8"))
    agent_run["validation_summary"]["unsupported_claims"] = 1
    agent_run_path.write_text(
        json.dumps(agent_run, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    decision, _ = validate_analysis_job_output(
        job=load_analysis_job(run_directory / "jobs/pending/coverage-check/analysis-job.json"),
        output_directory=output_directory,
        policy=load_quality_policy(QUALITY_POLICY),
        taxonomy=load_taxonomy(TAXONOMY),
    )

    assert decision.disposition is ReviewDisposition.REJECTED
    assert any(
        check.check_id == "evidence_coverage_is_reproducible" and check.status.value == "failed"
        for check in decision.checks
    )


def test_evidence_excerpt_must_be_reproducible_from_source_snapshot(
    tmp_path: Path,
) -> None:
    run_directory = create_daily_run_workspace(tmp_path, "snapshot-excerpt-run")
    output_directory = _create_job(
        run_directory=run_directory,
        job_id="snapshot-excerpt-check",
    )
    evidence_path = output_directory / "evidence.json"
    evidence = json.loads(evidence_path.read_text(encoding="utf-8"))
    evidence["evidence"][0]["excerpt"] = "This text is absent from the captured source."
    evidence_path.write_text(
        json.dumps(evidence, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    decision, _ = validate_analysis_job_output(
        job=load_analysis_job(
            run_directory / "jobs/pending/snapshot-excerpt-check/analysis-job.json"
        ),
        output_directory=output_directory,
        policy=load_quality_policy(QUALITY_POLICY),
        taxonomy=load_taxonomy(TAXONOMY),
    )

    assert decision.disposition is ReviewDisposition.REJECTED
    assert any(
        check.check_id == "evidence_excerpts_match_source_snapshots"
        and check.status.value == "failed"
        for check in decision.checks
    )


def test_evidence_access_time_must_fall_within_agent_run(tmp_path: Path) -> None:
    run_directory = create_daily_run_workspace(tmp_path, "evidence-time-run")
    output_directory = _create_job(
        run_directory=run_directory,
        job_id="evidence-time-check",
    )
    evidence_path = output_directory / "evidence.json"
    evidence = json.loads(evidence_path.read_text(encoding="utf-8"))
    evidence["evidence"][0]["accessed_at"] = "2026-07-29T00:31:00Z"
    evidence_path.write_text(
        json.dumps(evidence, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    decision, _ = validate_analysis_job_output(
        job=load_analysis_job(run_directory / "jobs/pending/evidence-time-check/analysis-job.json"),
        output_directory=output_directory,
        policy=load_quality_policy(QUALITY_POLICY),
        taxonomy=load_taxonomy(TAXONOMY),
    )

    assert decision.disposition is ReviewDisposition.REJECTED
    assert any(
        check.check_id == "evidence_access_times_within_agent_run"
        and check.status.value == "failed"
        for check in decision.checks
    )


def test_agent_run_completion_must_not_be_in_the_future(tmp_path: Path) -> None:
    run_directory = create_daily_run_workspace(tmp_path, "future-agent-run")
    output_directory = _create_job(
        run_directory=run_directory,
        job_id="future-agent-time-check",
    )
    agent_run_path = output_directory / "agent-run.json"
    agent_run = json.loads(agent_run_path.read_text(encoding="utf-8"))
    agent_run["completed_at"] = "2099-07-29T00:30:00Z"
    agent_run_path.write_text(
        json.dumps(agent_run, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    decision, _ = validate_analysis_job_output(
        job=load_analysis_job(
            run_directory / "jobs/pending/future-agent-time-check/analysis-job.json"
        ),
        output_directory=output_directory,
        policy=load_quality_policy(QUALITY_POLICY),
        taxonomy=load_taxonomy(TAXONOMY),
    )

    assert decision.disposition is ReviewDisposition.REJECTED
    assert any(
        check.check_id == "agent_run_not_in_future" and check.status.value == "failed"
        for check in decision.checks
    )


def test_agent_run_must_not_complete_before_job_request(tmp_path: Path) -> None:
    run_directory = create_daily_run_workspace(tmp_path, "agent-run-before-job")
    output_directory = _create_job(
        run_directory=run_directory,
        job_id="agent-run-before-job-check",
        schema_version="1.3",
        execution_surface="chatgpt_desktop_session",
    )
    job_path = run_directory / "jobs/pending/agent-run-before-job-check/analysis-job.json"
    job_payload = json.loads(job_path.read_text(encoding="utf-8"))
    job_payload["requested_at"] = "2026-07-29T01:00:00Z"
    job_path.write_text(
        json.dumps(job_payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    decision, _ = validate_analysis_job_output(
        job=load_analysis_job(job_path),
        output_directory=output_directory,
        policy=load_quality_policy(QUALITY_POLICY),
        taxonomy=load_taxonomy(TAXONOMY),
    )

    assert decision.disposition is ReviewDisposition.REJECTED
    assert any(
        check.check_id == "agent_run_completion_follows_job_request"
        and check.status.value == "failed"
        for check in decision.checks
    )


def test_required_source_snapshot_manifest_keeps_research_incomplete(
    tmp_path: Path,
) -> None:
    run_directory = create_daily_run_workspace(tmp_path, "snapshot-required-run")
    output_directory = _create_job(
        run_directory=run_directory,
        job_id="snapshot-required-check",
    )
    (output_directory / "source-snapshots.json").unlink()

    summary_path = process_analysis_outputs(
        run_directory=run_directory,
        quality_policy_path=QUALITY_POLICY,
        taxonomy_path=TAXONOMY,
    )
    summary = AnalysisProcessingSummary.model_validate_json(
        summary_path.read_text(encoding="utf-8")
    )

    assert summary.pending_count == 1
    assert summary.approved_count == 0


@pytest.mark.skipif(
    not FORMAL_ANALYSIS_ARTIFACTS.is_dir(),
    reason="requires the private formal analysis corpus",
)
def test_formal_analysis_corpus_passes_content_consistency_regression() -> None:
    policy = load_quality_policy(QUALITY_POLICY)
    taxonomy = load_taxonomy(TAXONOMY)
    candidate_directories = sorted(
        path.parent for path in FORMAL_ANALYSIS_ARTIFACTS.glob("*/*/project-analysis.json")
    )
    auditable_directories = [
        artifact_directory
        for artifact_directory in candidate_directories
        if semantic_audit_allows_directory(artifact_directory)
    ]
    publication_directories = [
        artifact_directory
        for artifact_directory in auditable_directories
        if (bundle := load_analysis_bundle(artifact_directory))
        and analysis_bundle_meets_publication_policy(
            bundle.run,
            bundle.analysis.schema_version,
            policy.analysis_provenance,
        )
    ]
    artifact_directories = [
        artifact_directory
        for artifact_directory in publication_directories
        if semantic_audit_allows_bundle(load_analysis_bundle(artifact_directory))
    ]

    legacy_directories = [
        artifact_directory
        for artifact_directory in auditable_directories
        if artifact_directory not in publication_directories
    ]
    assert legacy_directories == []
    assert all(
        load_analysis_bundle(artifact_directory).analysis.schema_version == "2.2"
        for artifact_directory in artifact_directories
    )
    for artifact_directory in artifact_directories:
        bundle = load_analysis_bundle(artifact_directory)
        fallback_job = AnalysisJob(
            schema_version=("1.1" if bundle.source_snapshots is not None else "1.0"),
            job_id=bundle.run.job_id,
            run_id="content-regression",
            project_id=bundle.analysis.project_id,
            source_fingerprint=bundle.run.source_fingerprint,
            reason="historical_backfill",
            source_record=SourceRecordInput(
                name=bundle.analysis.identity.project_name,
                description="人工审阅分析资产回归检查",
                developer=bundle.analysis.identity.developer_name,
                project_url=bundle.analysis.identity.primary_url,
                github_url=bundle.analysis.identity.repository_url,
                source_board="general",
            ),
            research_targets=["upstream_record"],
            prompt_version=bundle.run.prompt_version,
            taxonomy_version=bundle.run.taxonomy_version,
            evidence_snapshot_requirement=(
                "required" if bundle.source_snapshots is not None else "optional"
            ),
            output_directory=artifact_directory.as_posix(),
        )
        job = bundle.job or fallback_job

        decision = review_analysis_bundle(
            job=job,
            bundle=bundle,
            policy=policy,
            taxonomy=taxonomy,
        )

        assert decision.disposition is ReviewDisposition.APPROVED, (
            artifact_directory,
            decision.reasons,
        )


def test_partial_run_resumes_validation_and_preserves_cumulative_counts(
    tmp_path: Path,
) -> None:
    run_directory = create_daily_run_workspace(tmp_path, "resume-run")
    completed_directory = run_directory / "jobs" / "completed" / "previously-approved"
    completed_directory.mkdir(parents=True)
    _create_job(run_directory=run_directory, job_id="newly-approved")
    state_path = run_directory / "run-state.json"
    state = DailyRunState(run_id="resume-run", phase=DailyPhase.PARTIAL)
    state_path.write_text(
        json.dumps(state.model_dump(mode="json"), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    summary_path = process_analysis_outputs(
        run_directory=run_directory,
        quality_policy_path=QUALITY_POLICY,
        taxonomy_path=TAXONOMY,
    )
    summary = AnalysisProcessingSummary.model_validate_json(
        summary_path.read_text(encoding="utf-8")
    )
    resumed_state = DailyRunState.model_validate_json(state_path.read_text(encoding="utf-8"))

    assert summary.approved_count == 2
    assert summary.pending_count == 0
    assert resumed_state.job_counts["approved"] == 2
    assert resumed_state.phase is DailyPhase.AGGREGATING

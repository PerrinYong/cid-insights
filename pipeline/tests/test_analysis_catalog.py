import json
import shutil
from datetime import datetime
from pathlib import Path

from cid_insights.analysis_catalog import (
    _semantic_audit_allows_run_id,
    completed_analysis_directory_for_job,
    load_content_quality_refresh_baseline_directories,
    load_latest_eligible_analysis_bundles,
    load_latest_eligible_analysis_directory_for_project,
)
from cid_insights.contracts.analysis import (
    AgentRun,
    AnalysisJob,
    ContentQualitySelfReview,
    ProjectAnalysis,
    SourceRecordInput,
)
from cid_insights.quality import load_quality_policy

ANALYSIS_BUNDLE_FIXTURE = Path("tests/fixtures/analysis-bundle")
QUALITY_POLICY_PATH = Path(__file__).resolve().parents[2] / "config/quality/defaults.json"


def test_compacted_formal_pilot_bundle_does_not_require_campaign_ledger(
    tmp_path: Path,
) -> None:
    run_id = "analysis-content-quality-refresh-pilot-old-worker-01-item-0001"

    assert _semantic_audit_allows_run_id(run_id, tmp_path)

    (tmp_path / "content-quality-refresh-pilot-old.json").write_text("not-json", encoding="utf-8")
    assert not _semantic_audit_allows_run_id(run_id, tmp_path)


def _write_bundle(
    analysis_root: Path,
    *,
    directory_name: str,
    analysis_id: str,
    analyzed_at: str,
    model: str,
    content_refresh: bool = False,
) -> None:
    project_id = "project-deadbeef"
    directory = analysis_root / project_id / directory_name
    shutil.copytree(ANALYSIS_BUNDLE_FIXTURE, directory)
    for filename in (
        "project-analysis.json",
        "evidence.json",
        "source-snapshots.json",
        "agent-run.json",
    ):
        path = directory / filename
        path.write_text(
            path.read_text(encoding="utf-8").replace("project-demo", project_id),
            encoding="utf-8",
        )

    analysis_path = directory / "project-analysis.json"
    analysis = ProjectAnalysis.model_validate_json(analysis_path.read_text(encoding="utf-8"))
    analysis.analysis_id = analysis_id
    analyzed_timestamp = datetime.fromisoformat(analyzed_at.replace("Z", "+00:00"))
    analysis.analyzed_at = analyzed_timestamp
    analysis_path.write_text(
        analysis.model_dump_json(indent=2) + "\n",
        encoding="utf-8",
    )

    run_path = directory / "agent-run.json"
    run = AgentRun.model_validate_json(run_path.read_text(encoding="utf-8"))
    run.model = model
    run.started_at = datetime.fromisoformat("2026-07-29T00:15:00+00:00")
    run.completed_at = analyzed_timestamp
    run_path.write_text(run.model_dump_json(indent=2) + "\n", encoding="utf-8")
    if content_refresh:
        review = ContentQualitySelfReview.model_validate(
            {
                "policy_version": "content-quality-refresh-1.1",
                "project_id": project_id,
                "prior_analysis_id": "analysis-baseline",
                "new_analysis_id": analysis_id,
                "fact_inventory": [
                    {"statement": "当前项目提供具体能力", "evidence_ids": ["ev-001"]}
                ],
                "checks": {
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
                },
                "decision": "pass",
            }
        )
        (directory / "content-quality-self-review.json").write_text(
            review.model_dump_json(indent=2) + "\n",
            encoding="utf-8",
        )


def test_latest_analysis_selection_ignores_newer_ineligible_models(
    tmp_path: Path,
) -> None:
    analysis_root = tmp_path / "analysis-artifacts"
    _write_bundle(
        analysis_root,
        directory_name="analysis-older",
        analysis_id="analysis-older",
        analyzed_at="2026-07-29T01:00:00Z",
        model="gpt-5.6",
    )
    _write_bundle(
        analysis_root,
        directory_name="analysis-current",
        analysis_id="analysis-current",
        analyzed_at="2026-07-29T02:00:00Z",
        model="gpt-5.6",
    )
    _write_bundle(
        analysis_root,
        directory_name="analysis-ineligible",
        analysis_id="analysis-ineligible",
        analyzed_at="2026-07-29T03:00:00Z",
        model="gpt-5",
    )

    selected = load_latest_eligible_analysis_bundles(
        analysis_root,
        load_quality_policy(QUALITY_POLICY_PATH),
    )

    assert selected["project-deadbeef"].analysis.analysis_id == "analysis-current"


def test_content_refresh_baseline_uses_current_eligible_refresh_bundle(tmp_path: Path) -> None:
    analysis_root = tmp_path / "analysis-artifacts"
    _write_bundle(
        analysis_root,
        directory_name="analysis-baseline",
        analysis_id="analysis-baseline",
        analyzed_at="2026-07-29T01:00:00Z",
        model="gpt-5.6",
    )
    _write_bundle(
        analysis_root,
        directory_name="analysis-refresh",
        analysis_id="analysis-refresh",
        analyzed_at="2026-07-29T02:00:00Z",
        model="gpt-5.6",
        content_refresh=True,
    )

    selected = load_content_quality_refresh_baseline_directories(
        analysis_root,
        load_quality_policy(QUALITY_POLICY_PATH),
    )

    assert selected["project-deadbeef"][0].analysis.analysis_id == "analysis-refresh"


def test_current_catalog_hides_pilot_refresh_until_semantic_audit_passes(
    tmp_path: Path, monkeypatch
) -> None:
    analysis_root = tmp_path / "analysis-artifacts"
    campaign_id = "content-quality-refresh-pilot-test"
    _write_bundle(
        analysis_root,
        directory_name="analysis-baseline",
        analysis_id="analysis-baseline",
        analyzed_at="2026-07-29T01:00:00Z",
        model="gpt-5.6",
    )
    _write_bundle(
        analysis_root,
        directory_name="analysis-pilot",
        analysis_id="analysis-pilot",
        analyzed_at="2026-07-29T02:00:00Z",
        model="gpt-5.6",
        content_refresh=True,
    )
    pilot_directory = analysis_root / "project-deadbeef" / "analysis-pilot"
    run_path = pilot_directory / "agent-run.json"
    run = AgentRun.model_validate_json(run_path.read_text(encoding="utf-8"))
    run.job_id = "pilot-job"
    run_path.write_text(run.model_dump_json(indent=2) + "\n", encoding="utf-8")
    job = AnalysisJob(
        schema_version="1.2",
        job_id="pilot-job",
        run_id=f"analysis-{campaign_id}-worker-01-item-0001",
        project_id="project-deadbeef",
        source_fingerprint="a" * 64,
        reason="content_quality_refresh",
        source_record=SourceRecordInput(
            name="Demo",
            description="Demo",
            developer="Developer",
            source_board="general",
        ),
        research_targets=["upstream_record"],
        taxonomy_version="2026.2",
        output_directory="output",
        trigger_mode="content_quality_refresh",
        triggered_via="owner_control",
        requested_at="2026-07-29T00:00:00Z",
        analysis_mode="content_quality_refresh",
    )
    (pilot_directory / "analysis-job.json").write_text(
        job.model_dump_json(indent=2) + "\n", encoding="utf-8"
    )
    campaign_root = tmp_path / "campaigns"
    campaign_root.mkdir()
    campaign_path = campaign_root / f"{campaign_id}.json"
    campaign_path.write_text(json.dumps({"semantic_audit_required": True}), encoding="utf-8")
    monkeypatch.setattr("cid_insights.analysis_catalog.PILOT_CAMPAIGNS_DIRECTORY", campaign_root)
    policy = load_quality_policy(QUALITY_POLICY_PATH)

    selected_before_audit = load_latest_eligible_analysis_bundles(analysis_root, policy)
    assert selected_before_audit["project-deadbeef"].analysis.analysis_id == "analysis-baseline"
    assert (
        completed_analysis_directory_for_job(
            job=job,
            analysis_root=analysis_root,
            quality_policy=policy,
        )
        == pilot_directory
    )

    review_path = pilot_directory / "content-quality-self-review.json"
    valid_review = review_path.read_text(encoding="utf-8")
    review_path.write_text("not-json", encoding="utf-8")
    selected_with_invalid_unaudited_candidate = load_latest_eligible_analysis_bundles(
        analysis_root,
        policy,
    )
    assert (
        selected_with_invalid_unaudited_candidate["project-deadbeef"].analysis.analysis_id
        == "analysis-baseline"
    )
    review_path.write_text(valid_review, encoding="utf-8")

    campaign_path.write_text(
        json.dumps({"semantic_audit_required": True, "semantic_audit_status": "passed"}),
        encoding="utf-8",
    )
    selected_after_audit = load_latest_eligible_analysis_bundles(analysis_root, policy)
    assert selected_after_audit["project-deadbeef"].analysis.analysis_id == "analysis-pilot"


def test_single_project_catalog_lookup_does_not_read_other_projects(
    tmp_path: Path,
) -> None:
    analysis_root = tmp_path / "analysis-artifacts"
    _write_bundle(
        analysis_root,
        directory_name="analysis-current",
        analysis_id="analysis-current",
        analyzed_at="2026-07-29T02:00:00Z",
        model="gpt-5.6",
    )
    unrelated = analysis_root / "project-unrelated" / "analysis-broken"
    unrelated.mkdir(parents=True)
    (unrelated / "project-analysis.json").write_text("not-json", encoding="utf-8")

    selected = load_latest_eligible_analysis_directory_for_project(
        analysis_root,
        load_quality_policy(QUALITY_POLICY_PATH),
        "project-deadbeef",
    )

    assert selected is not None
    assert selected[0].analysis.analysis_id == "analysis-current"

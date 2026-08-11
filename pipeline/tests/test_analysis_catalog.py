import shutil
from datetime import datetime
from pathlib import Path

from cid_insights.analysis_catalog import (
    load_content_quality_refresh_baseline_directories,
    load_latest_eligible_analysis_bundles,
)
from cid_insights.contracts.analysis import (
    AgentRun,
    ContentQualitySelfReview,
    ProjectAnalysis,
)
from cid_insights.quality import load_quality_policy

ANALYSIS_BUNDLE_FIXTURE = Path("tests/fixtures/analysis-bundle")
QUALITY_POLICY_PATH = Path(__file__).resolve().parents[2] / "config/quality/defaults.json"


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


def test_content_refresh_baseline_ignores_newer_refresh_bundles(tmp_path: Path) -> None:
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

    assert selected["project-deadbeef"][0].analysis.analysis_id == "analysis-baseline"

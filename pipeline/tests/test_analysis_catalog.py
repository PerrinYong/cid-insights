import shutil
from datetime import datetime
from pathlib import Path

from cid_insights.analysis_catalog import load_latest_eligible_analysis_bundles
from cid_insights.contracts.analysis import AgentRun, ProjectAnalysis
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

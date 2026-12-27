import json
import shutil
from datetime import datetime, timezone
from pathlib import Path

from cid_insights.analysis_history import build_analysis_history, write_analysis_history
from cid_insights.contracts.analysis import AnalysisJob, SourceRecordInput

ANALYSIS_BUNDLE_FIXTURE = Path("tests/fixtures/analysis-bundle")
QUALITY_POLICY_PATH = Path(__file__).resolve().parents[2] / "config/quality/defaults.json"


def _write_job(runs_root: Path) -> None:
    job_directory = runs_root / "analysis-request" / "jobs/completed" / "20260729-project-demo"
    job_directory.mkdir(parents=True)
    job = AnalysisJob(
        schema_version="1.2",
        job_id="20260729-project-demo",
        run_id="analysis-request",
        project_id="project-demo",
        source_fingerprint="a" * 64,
        reason="manual_review",
        source_record=SourceRecordInput(
            name="Demo",
            description="History fixture",
            developer="Example",
            project_url="https://example.com",
            source_board="general",
        ),
        research_targets=["upstream_record"],
        taxonomy_version="2026.1",
        output_directory="data/runs/analysis-request/jobs/pending/output",
        trigger_mode="specified_projects",
        triggered_via="owner_control",
        requested_at=datetime(2026, 7, 29, tzinfo=timezone.utc),
    )
    (job_directory / "analysis-job.json").write_text(
        job.model_dump_json(indent=2) + "\n",
        encoding="utf-8",
    )


def test_history_connects_trigger_model_time_and_result_files(tmp_path: Path) -> None:
    analysis_root = tmp_path / "analysis-artifacts"
    shutil.copytree(
        ANALYSIS_BUNDLE_FIXTURE,
        analysis_root / "project-demo" / "analysis-project-demo-20260729",
    )
    runs_root = tmp_path / "runs"
    _write_job(runs_root)

    history = build_analysis_history(
        analysis_root=analysis_root,
        runs_root=runs_root,
        quality_policy_path=QUALITY_POLICY_PATH,
    )

    assert history.eligible_project_count == 1
    assert history.execution_count == 1
    execution = history.executions[0]
    assert execution.project_id == "project-demo"
    assert execution.trigger_mode == "specified_projects"
    assert execution.triggered_via == "owner_control"
    assert execution.model == "gpt-5.6"
    assert execution.execution_surface == "legacy_unknown"
    assert execution.orchestration_prompt == "legacy_unknown"
    assert execution.completed_at.isoformat() == "2026-07-29T00:30:00+00:00"
    assert execution.artifact_directory == ("project-demo/analysis-project-demo-20260729")
    assert "project-analysis.json" in execution.result_files


def test_history_writes_human_and_machine_readable_indexes(tmp_path: Path) -> None:
    analysis_root = tmp_path / "analysis-artifacts"
    shutil.copytree(
        ANALYSIS_BUNDLE_FIXTURE,
        analysis_root / "project-demo" / "analysis-project-demo-20260729",
    )
    runs_root = tmp_path / "runs"
    _write_job(runs_root)
    json_output = tmp_path / "owner/analysis-history.json"
    csv_output = tmp_path / "owner/analysis-history.csv"

    write_analysis_history(
        analysis_root=analysis_root,
        runs_root=runs_root,
        quality_policy_path=QUALITY_POLICY_PATH,
        json_output=json_output,
        csv_output=csv_output,
    )

    payload = json.loads(json_output.read_text(encoding="utf-8"))
    assert payload["execution_count"] == 1
    assert payload["executions"][0]["model"] == "gpt-5.6"
    csv_content = csv_output.read_text(encoding="utf-8-sig")
    assert "requested_at,started_at,completed_at" in csv_content
    assert "source_fingerprint" in csv_content
    assert "execution_surface" in csv_content
    assert "orchestration_prompt" in csv_content
    assert "artifact_directory" in csv_content


def test_history_projects_current_path_without_touching_original_execution(tmp_path: Path) -> None:
    analysis_root = tmp_path / "analysis-artifacts"
    legacy = analysis_root / "project-demo/analysis-project-demo-20260729"
    shutil.copytree(ANALYSIS_BUNDLE_FIXTURE, legacy)
    history = build_analysis_history(
        analysis_root=analysis_root,
        runs_root=tmp_path / "runs",
        quality_policy_path=QUALITY_POLICY_PATH,
    )
    recorded = history.executions[0].model_dump_json()
    (legacy / "analysis-execution.json").write_text(recorded, encoding="utf-8")
    current = legacy.rename(legacy.parent / "current")
    migrated = build_analysis_history(
        analysis_root=analysis_root,
        runs_root=tmp_path / "runs",
        quality_policy_path=QUALITY_POLICY_PATH,
    )
    assert migrated.executions[0].artifact_directory == "project-demo/current"
    assert (current / "analysis-execution.json").read_text(encoding="utf-8") == recorded

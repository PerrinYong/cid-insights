from datetime import datetime, timezone
from pathlib import Path

from cid_insights.contracts.analysis import (
    AgentRun,
    AnalysisJob,
    SourceRecordInput,
    ValidationSummary,
)
from cid_insights.contracts.source import ParsedSourceSnapshot, ProjectStatus, SourceRecord
from cid_insights.workflows.coverage import (
    active_queued_project_ids,
    inspect_analysis_coverage,
)
from cid_insights.workflows.daily import DailyPhase, DailyRunState

QUALITY_POLICY_PATH = Path(__file__).resolve().parents[3] / "config" / "quality" / "defaults.json"


def _write_baseline(path: Path) -> None:
    now = datetime.now(timezone.utc)
    records = [
        SourceRecord(
            source_record_id=f"record-{index:02x}",
            source_snapshot_id="source-test",
            source_revision="a" * 40,
            source_id="consumer",
            source_path="README.md",
            source_board="general",
            archived_source=False,
            line_start=index,
            line_end=index,
            developer_id=f"developer-{index:02x}",
            developer_name=f"Developer {index}",
            project_id=f"project-{index:02x}",
            project_name=f"Project {index}",
            project_url=f"https://example.com/{index}",
            canonical_project_url=f"https://example.com/{index}",
            project_status=ProjectStatus.ACTIVE,
            project_description="Coverage fixture",
            raw_markdown=f"- Project {index}",
        )
        for index in range(1, 4)
    ]
    snapshot = ParsedSourceSnapshot(
        source_snapshot_id="source-test",
        source_revision="a" * 40,
        parsed_at=now,
        detected_project_entry_count=3,
        records=records,
    )
    path.parent.mkdir(parents=True)
    path.write_text(snapshot.model_dump_json(indent=2) + "\n", encoding="utf-8")


def _write_agent_run(
    analysis_root: Path,
    project_id: str,
    *,
    model: str,
) -> None:
    now = datetime.now(timezone.utc)
    run = AgentRun(
        job_id=f"job-{project_id}",
        project_id=project_id,
        source_fingerprint="a" * 64,
        agent="codex",
        model=model,
        prompt_version="project-research-2.0",
        analysis_schema_version="2.0",
        taxonomy_version="2026.1",
        started_at=now,
        completed_at=now,
        status="success",
        validation_summary=ValidationSummary(
            json_valid=True,
            required_fields_complete=True,
            unsupported_claims=0,
        ),
    )
    run_directory = analysis_root / project_id / "analysis-existing"
    run_directory.mkdir(parents=True)
    (run_directory / "agent-run.json").write_text(
        run.model_dump_json(indent=2) + "\n",
        encoding="utf-8",
    )


def _write_queued_job(
    runs_root: Path,
    run_id: str,
    project_id: str,
    *,
    phase: DailyPhase,
) -> None:
    run_directory = runs_root / run_id
    job_directory = run_directory / "jobs" / "pending" / f"job-{project_id}"
    job_directory.mkdir(parents=True)
    job = AnalysisJob(
        job_id=f"job-{project_id}",
        run_id=run_id,
        project_id=project_id,
        source_fingerprint="a" * 64,
        reason="historical_backfill",
        source_record=SourceRecordInput(
            name=project_id,
            description="Coverage fixture",
            developer="Example",
            project_url="https://example.com",
            source_board="general",
        ),
        research_targets=["upstream_record"],
        taxonomy_version="2026.1",
        output_directory=(job_directory / "output").as_posix(),
    )
    (job_directory / "analysis-job.json").write_text(
        job.model_dump_json(indent=2) + "\n",
        encoding="utf-8",
    )
    state = DailyRunState(run_id=run_id, phase=phase)
    (run_directory / "run-state.json").write_text(
        state.model_dump_json(indent=2) + "\n",
        encoding="utf-8",
    )


def test_coverage_applies_model_policy_and_active_queue_state(tmp_path: Path) -> None:
    baseline_path = tmp_path / "current" / "source-snapshot.json"
    analysis_root = tmp_path / "analysis-artifacts"
    runs_root = tmp_path / "runs"
    _write_baseline(baseline_path)
    _write_agent_run(analysis_root, "project-01", model="gpt-5.6")
    _write_agent_run(analysis_root, "project-02", model="gpt-5")
    _write_queued_job(
        runs_root,
        "active-backfill",
        "project-03",
        phase=DailyPhase.PREPARED,
    )

    report = inspect_analysis_coverage(
        baseline_path=baseline_path,
        analysis_root=analysis_root,
        runs_root=runs_root,
        quality_policy_path=QUALITY_POLICY_PATH,
    )

    assert report.project_count == 3
    assert report.formal_analysis_project_count == 2
    assert report.eligible_analyzed_project_count == 1
    assert report.ineligible_formal_project_count == 1
    assert report.active_queued_project_count == 1
    assert report.remaining_unqueued_project_count == 1
    assert report.analysis_coverage == 1 / 3
    assert not report.coverage_complete


def test_completed_run_jobs_do_not_reserve_projects(tmp_path: Path) -> None:
    runs_root = tmp_path / "runs"
    _write_queued_job(
        runs_root,
        "completed-backfill",
        "project-01",
        phase=DailyPhase.COMPLETED,
    )
    _write_queued_job(
        runs_root,
        "active-backfill",
        "project-02",
        phase=DailyPhase.PREPARED,
    )

    assert active_queued_project_ids(runs_root) == {"project-02"}

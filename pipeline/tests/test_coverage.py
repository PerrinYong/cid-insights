import json
import shutil
from datetime import datetime, timezone
from pathlib import Path

import pytest
from cid_insights.analysis_jobs import analysis_input_fingerprint, source_record_input
from cid_insights.contracts.analysis import (
    AgentRun,
    AnalysisJob,
    SourceRecordInput,
)
from cid_insights.contracts.source import ParsedSourceSnapshot, ProjectStatus, SourceRecord
from cid_insights.workflows.coverage import (
    active_queued_project_ids,
    build_capacity_scenarios,
    inspect_analysis_coverage,
    load_research_budget,
    load_research_capacity_settings,
    minimum_full_budget_cycles,
)
from cid_insights.workflows.daily import DailyPhase, DailyRunState

ANALYSIS_BUNDLE_FIXTURE = Path("tests/fixtures/analysis-bundle")
QUALITY_POLICY_PATH = Path(__file__).resolve().parents[2] / "config" / "quality" / "defaults.json"
DAILY_SCHEDULE_PATH = Path(__file__).resolve().parents[2] / "config" / "schedules" / "daily.json"


def _write_baseline(path: Path) -> ParsedSourceSnapshot:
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
    return snapshot


def _write_analysis_bundle(
    analysis_root: Path,
    record: SourceRecord,
    *,
    model: str,
    source_fingerprint: str | None = None,
) -> None:
    run_directory = analysis_root / record.project_id / "analysis-existing"
    shutil.copytree(ANALYSIS_BUNDLE_FIXTURE, run_directory)
    for filename in (
        "project-analysis.json",
        "evidence.json",
        "source-snapshots.json",
        "agent-run.json",
    ):
        path = run_directory / filename
        path.write_text(
            path.read_text(encoding="utf-8").replace(
                "project-demo",
                record.project_id,
            ),
            encoding="utf-8",
        )
    run_path = run_directory / "agent-run.json"
    run = AgentRun.model_validate_json(run_path.read_text(encoding="utf-8"))
    run.model = model
    run.source_fingerprint = source_fingerprint or analysis_input_fingerprint(
        source_record_input(record)
    )
    run_path.write_text(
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
    baseline = _write_baseline(baseline_path)
    _write_analysis_bundle(analysis_root, baseline.records[0], model="gpt-5.6")
    _write_analysis_bundle(analysis_root, baseline.records[1], model="gpt-5")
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
        schedule_path=DAILY_SCHEDULE_PATH,
    )

    assert report.project_count == 3
    assert report.formal_analysis_project_count == 2
    assert report.provenance_eligible_formal_project_count == 1
    assert report.eligible_analyzed_project_count == 1
    assert report.ineligible_formal_project_count == 1
    assert report.stale_formal_project_count == 0
    assert report.active_queued_project_count == 1
    assert report.remaining_unqueued_project_count == 1
    assert report.remaining_project_count == 2
    assert report.research_budget_per_cycle == 8
    assert report.minimum_full_budget_cycle_count == 1
    assert report.duration_sample_count == 1
    assert report.median_analysis_duration_seconds == 900
    assert report.estimated_minutes_per_configured_cycle == 120
    assert report.estimated_total_research_hours_remaining == 0.5
    assert [scenario.target_days for scenario in report.capacity_scenarios] == [
        30,
        90,
        180,
        365,
    ]
    assert report.capacity_scenarios[0].required_daily_research_budget == 1
    assert report.capacity_scenarios[0].estimated_research_minutes_per_day == 15
    assert report.capacity_limitations
    assert report.analysis_coverage == 1 / 3
    assert not report.coverage_complete


def test_coverage_excludes_the_latest_analysis_when_its_input_is_stale(
    tmp_path: Path,
) -> None:
    baseline_path = tmp_path / "current" / "source-snapshot.json"
    analysis_root = tmp_path / "analysis-artifacts"
    baseline = _write_baseline(baseline_path)
    _write_analysis_bundle(
        analysis_root,
        baseline.records[0],
        model="gpt-5.6",
        source_fingerprint="f" * 64,
    )

    report = inspect_analysis_coverage(
        baseline_path=baseline_path,
        analysis_root=analysis_root,
        runs_root=tmp_path / "runs",
        quality_policy_path=QUALITY_POLICY_PATH,
        schedule_path=DAILY_SCHEDULE_PATH,
    )

    assert report.provenance_eligible_formal_project_count == 1
    assert report.eligible_analyzed_project_count == 0
    assert report.ineligible_formal_project_count == 0
    assert report.stale_formal_project_count == 1
    assert report.remaining_unqueued_project_count == 3
    assert report.duration_sample_count == 0
    assert report.median_analysis_duration_seconds is None
    assert report.estimated_minutes_per_configured_cycle is None
    assert report.estimated_total_research_hours_remaining is None
    assert all(
        scenario.estimated_research_minutes_per_day is None
        for scenario in report.capacity_scenarios
    )


def test_minimum_full_budget_cycles_rounds_up_and_handles_complete_coverage() -> None:
    assert minimum_full_budget_cycles(remaining_project_count=0, research_budget=5) == 0
    assert minimum_full_budget_cycles(remaining_project_count=10, research_budget=5) == 2
    assert minimum_full_budget_cycles(remaining_project_count=11, research_budget=5) == 3


def test_capacity_scenarios_translate_horizons_into_daily_effort() -> None:
    scenarios = build_capacity_scenarios(
        remaining_project_count=100,
        target_days=[30, 90],
        median_duration_seconds=360,
    )

    assert scenarios[0].required_daily_research_budget == 4
    assert scenarios[0].estimated_research_minutes_per_day == 24
    assert scenarios[1].required_daily_research_budget == 2
    assert scenarios[1].estimated_research_minutes_per_day == 12

    unknown_duration = build_capacity_scenarios(
        remaining_project_count=100,
        target_days=[30],
        median_duration_seconds=None,
    )
    assert unknown_duration[0].estimated_research_minutes_per_day is None


def test_research_budget_rejects_missing_or_non_positive_values(tmp_path: Path) -> None:
    schedule_path = tmp_path / "daily.json"
    schedule_path.write_text('{"research_budget_per_cycle": 0}', encoding="utf-8")

    with pytest.raises(ValueError, match="greater than zero"):
        load_research_budget(schedule_path)

    schedule_path.write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="missing"):
        load_research_budget(schedule_path)


def test_capacity_settings_require_sorted_unique_positive_horizons(tmp_path: Path) -> None:
    schedule_path = tmp_path / "daily.json"
    schedule_path.write_text(
        '{"research_budget_per_cycle": 5, "coverage_planning_horizons_days": [90, 30]}',
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="sorted"):
        load_research_capacity_settings(schedule_path)

    schedule_path.write_text(
        '{"research_budget_per_cycle": 5, "coverage_planning_horizons_days": [30, 30]}',
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="duplicates"):
        load_research_capacity_settings(schedule_path)

    schedule_path.write_text(
        '{"research_budget_per_cycle": 5, "coverage_planning_horizons_days": [0, 30]}',
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="greater than 0"):
        load_research_capacity_settings(schedule_path)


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


@pytest.mark.parametrize("reason", ["execution_contract_superseded", "isolated_worker_attempt"])
def test_superseded_campaign_run_releases_project_reservation(tmp_path: Path, reason: str) -> None:
    runs_root = tmp_path / "runs"
    _write_queued_job(
        runs_root,
        "superseded-refresh",
        "project-01",
        phase=DailyPhase.PARTIAL,
    )
    marker_path = runs_root / "superseded-refresh" / "campaign-supersession.json"
    marker_path.write_text(
        json.dumps(
            {
                "schema_version": "1.0",
                "campaign_id": "refresh-v4",
                "run_id": "superseded-refresh",
                "project_id": "project-01",
                "reason": reason,
                "superseded_at": "2026-08-11T00:00:00Z",
            }
        ),
        encoding="utf-8",
    )

    assert active_queued_project_ids(runs_root) == set()

from pathlib import Path

from cid_insights.contracts.analysis import AnalysisJob, SourceRecordInput
from cid_insights.contracts.files import ANALYSIS_BUNDLE_FILENAMES
from cid_insights.workflows.daily import DailyPhase, DailyRunState, create_daily_run_workspace
from cid_insights.workflows.run_status import RunKind, RunRecoveryAction, inspect_runs


def _write_state(
    run_directory: Path,
    *,
    phase: DailyPhase,
    job_counts: dict[str, int] | None = None,
) -> None:
    state = DailyRunState(
        run_id=run_directory.name,
        phase=phase,
        job_counts=job_counts or {},
    )
    (run_directory / "run-state.json").write_text(
        state.model_dump_json(indent=2) + "\n",
        encoding="utf-8",
    )


def _pending_job(
    run_directory: Path,
    job_id: str,
    *,
    output_complete: bool,
    snapshot_required: bool = False,
) -> None:
    job_directory = run_directory / "jobs" / "pending" / job_id
    output_directory = job_directory / "output"
    output_directory.mkdir(parents=True)
    job = AnalysisJob(
        job_id=job_id,
        run_id=run_directory.name,
        project_id="project-demo",
        source_fingerprint="a" * 64,
        reason="historical_backfill",
        source_record=SourceRecordInput(
            name="Demo",
            description="Run inspection fixture",
            developer="Example",
            project_url="https://example.com",
            source_board="general",
        ),
        research_targets=["upstream_record"],
        evidence_snapshot_requirement="required" if snapshot_required else "optional",
        taxonomy_version="2026.1",
        output_directory=output_directory.as_posix(),
    )
    (job_directory / "analysis-job.json").write_text(
        job.model_dump_json(indent=2) + "\n",
        encoding="utf-8",
    )
    if output_complete:
        for filename in ANALYSIS_BUNDLE_FILENAMES:
            (output_directory / filename).write_text("{}\n", encoding="utf-8")


def test_inspection_distinguishes_research_validation_review_and_publication(
    tmp_path: Path,
) -> None:
    runs_root = tmp_path / "runs"

    research_run = create_daily_run_workspace(runs_root, "2026-07-29")
    (research_run / "prepared-summary.json").write_text("{}\n", encoding="utf-8")
    _pending_job(research_run, "job-incomplete", output_complete=False)
    _write_state(research_run, phase=DailyPhase.PREPARED, job_counts={"pending": 1})

    validation_run = create_daily_run_workspace(runs_root, "backfill-ready")
    (validation_run / "backfill-summary.json").write_text("{}\n", encoding="utf-8")
    _pending_job(validation_run, "job-ready", output_complete=True)
    _write_state(validation_run, phase=DailyPhase.PARTIAL, job_counts={"pending": 1})

    review_run = create_daily_run_workspace(runs_root, "backfill-review")
    (review_run / "backfill-summary.json").write_text("{}\n", encoding="utf-8")
    (review_run / "review-queue" / "job-review").mkdir(parents=True)
    _write_state(
        review_run,
        phase=DailyPhase.REVIEW_PENDING,
        job_counts={"review_required": 1},
    )

    publication_run = create_daily_run_workspace(runs_root, "backfill-publish")
    (publication_run / "backfill-summary.json").write_text("{}\n", encoding="utf-8")
    _write_state(publication_run, phase=DailyPhase.AGGREGATING)

    report = inspect_runs(runs_root=runs_root)
    by_run_id = {inspection.run_id: inspection for inspection in report.runs}

    assert by_run_id["2026-07-29"].recommended_action is RunRecoveryAction.RESEARCH
    assert by_run_id["backfill-ready"].recommended_action is RunRecoveryAction.PROCESS
    assert by_run_id["backfill-ready"].ready_for_validation_count == 1
    assert by_run_id["backfill-review"].recommended_action is RunRecoveryAction.REVIEW
    assert by_run_id["backfill-publish"].recommended_action is RunRecoveryAction.PUBLISH
    assert report.selected_active_run_id == "2026-07-29"
    assert report.selected_maintenance_run_id is not None
    assert report.selected_maintenance_run_kind is RunKind.BACKFILL
    assert not report.safe_to_start_daily_run
    assert not report.operator_attention_required


def test_inspection_detects_state_drift_and_impossible_completion(tmp_path: Path) -> None:
    runs_root = tmp_path / "runs"
    run_directory = create_daily_run_workspace(runs_root, "completed-but-corrupt")
    (run_directory / "prepared-summary.json").write_text("{}\n", encoding="utf-8")
    _pending_job(run_directory, "job-left-behind", output_complete=False)
    _write_state(
        run_directory,
        phase=DailyPhase.COMPLETED,
        job_counts={"pending": 0},
    )

    report = inspect_runs(runs_root=runs_root)
    inspection = report.runs[0]

    assert inspection.recommended_action is RunRecoveryAction.REPAIR
    assert {issue.code for issue in inspection.issues} == {
        "job_count_drift",
        "completed_with_outstanding_jobs",
        "completed_without_publication",
    }
    assert report.attention_run_count == 1
    assert report.operator_attention_required
    assert not report.safe_to_start_daily_run


def test_inspection_surfaces_new_source_parse_errors_without_blocking_research(
    tmp_path: Path,
) -> None:
    runs_root = tmp_path / "runs"
    run_directory = create_daily_run_workspace(runs_root, "new-source-error")
    (run_directory / "prepared-summary.json").write_text(
        '{"new_error_count": 2}\n',
        encoding="utf-8",
    )
    _pending_job(run_directory, "job-incomplete", output_complete=False)
    _write_state(run_directory, phase=DailyPhase.PREPARED, job_counts={"pending": 1})

    report = inspect_runs(runs_root=runs_root)
    inspection = report.runs[0]

    assert inspection.recommended_action is RunRecoveryAction.RESEARCH
    assert [issue.code for issue in inspection.issues] == ["new_source_parse_errors"]
    assert report.attention_run_count == 1
    assert not report.operator_attention_required


def test_inspection_blocks_research_when_source_identity_decision_is_stale(
    tmp_path: Path,
) -> None:
    runs_root = tmp_path / "runs"
    run_directory = create_daily_run_workspace(runs_root, "stale-identity-decision")
    (run_directory / "prepared-summary.json").write_text(
        '{"unmatched_source_identity_decision_count": 1}\n',
        encoding="utf-8",
    )
    _pending_job(run_directory, "job-incomplete", output_complete=False)
    _write_state(run_directory, phase=DailyPhase.PREPARED, job_counts={"pending": 1})

    report = inspect_runs(runs_root=runs_root)
    inspection = report.runs[0]

    assert inspection.recommended_action is RunRecoveryAction.REPAIR
    assert [issue.code for issue in inspection.issues] == ["stale_source_identity_decisions"]
    assert report.operator_attention_required
    assert not report.safe_to_start_daily_run


def test_required_source_snapshot_is_part_of_research_completion(tmp_path: Path) -> None:
    runs_root = tmp_path / "runs"
    run_directory = create_daily_run_workspace(runs_root, "snapshot-incomplete")
    (run_directory / "backfill-summary.json").write_text("{}\n", encoding="utf-8")
    _pending_job(
        run_directory,
        "job-without-snapshot",
        output_complete=True,
        snapshot_required=True,
    )
    _write_state(run_directory, phase=DailyPhase.PREPARED, job_counts={"pending": 1})

    report = inspect_runs(runs_root=runs_root)
    inspection = report.runs[0]

    assert inspection.ready_for_validation_count == 0
    assert inspection.incomplete_research_count == 1
    assert inspection.recommended_action is RunRecoveryAction.RESEARCH


def test_interrupted_processing_is_reconciled_before_manual_review(
    tmp_path: Path,
) -> None:
    runs_root = tmp_path / "runs"
    interrupted_run = create_daily_run_workspace(runs_root, "interrupted-processing")
    (interrupted_run / "prepared-summary.json").write_text("{}\n", encoding="utf-8")
    (interrupted_run / "jobs" / "failed" / "job-rejected").mkdir(parents=True)
    _write_state(interrupted_run, phase=DailyPhase.PREPARED)

    empty_review_run = create_daily_run_workspace(runs_root, "empty-review")
    (empty_review_run / "backfill-summary.json").write_text("{}\n", encoding="utf-8")
    _write_state(empty_review_run, phase=DailyPhase.REVIEW_PENDING)

    report = inspect_runs(runs_root=runs_root)
    by_run_id = {inspection.run_id: inspection for inspection in report.runs}

    assert by_run_id["interrupted-processing"].recommended_action is RunRecoveryAction.PROCESS
    assert by_run_id["empty-review"].recommended_action is RunRecoveryAction.REPAIR


def test_inspection_blocks_ambiguous_multiple_daily_runs(tmp_path: Path) -> None:
    runs_root = tmp_path / "runs"
    for run_id in ("2026-07-28", "2026-07-29"):
        run_directory = create_daily_run_workspace(runs_root, run_id)
        (run_directory / "prepared-summary.json").write_text("{}\n", encoding="utf-8")
        _write_state(run_directory, phase=DailyPhase.PREPARED)

    report = inspect_runs(runs_root=runs_root, active_only=True, limit=1)

    assert report.returned_run_count == 1
    assert report.selected_active_run_id is None
    assert not report.safe_to_start_daily_run
    assert report.operator_attention_required
    assert [issue.code for issue in report.issues] == ["multiple_active_daily_runs"]


def test_unfinished_backfill_does_not_block_a_new_daily_sync(tmp_path: Path) -> None:
    runs_root = tmp_path / "runs"
    run_directory = create_daily_run_workspace(runs_root, "backfill-review")
    (run_directory / "backfill-summary.json").write_text("{}\n", encoding="utf-8")
    (run_directory / "review-queue" / "job-review").mkdir(parents=True)
    _write_state(
        run_directory,
        phase=DailyPhase.REVIEW_PENDING,
        job_counts={"review_required": 1},
    )

    report = inspect_runs(runs_root=runs_root, active_only=True)

    assert report.runs[0].recommended_action is RunRecoveryAction.REVIEW
    assert report.attention_run_count == 1
    assert report.selected_maintenance_run_id == "backfill-review"
    assert report.selected_maintenance_run_kind is RunKind.BACKFILL
    assert report.safe_to_start_daily_run
    assert not report.operator_attention_required


def test_selected_daily_run_remains_visible_when_result_limit_is_small(
    tmp_path: Path,
) -> None:
    runs_root = tmp_path / "runs"
    daily_run = create_daily_run_workspace(runs_root, "2026-07-29")
    (daily_run / "prepared-summary.json").write_text("{}\n", encoding="utf-8")
    _write_state(daily_run, phase=DailyPhase.PREPARED)

    backfill_run = create_daily_run_workspace(runs_root, "backfill-newer")
    (backfill_run / "backfill-summary.json").write_text("{}\n", encoding="utf-8")
    _write_state(backfill_run, phase=DailyPhase.PREPARED)

    report = inspect_runs(runs_root=runs_root, active_only=True, limit=1)

    assert report.selected_active_run_id == "2026-07-29"
    assert [inspection.run_id for inspection in report.runs] == ["2026-07-29"]


def test_manual_review_is_classified_and_selected_before_backfill(tmp_path: Path) -> None:
    runs_root = tmp_path / "runs"
    backfill_run = create_daily_run_workspace(runs_root, "backfill-old")
    (backfill_run / "backfill-summary.json").write_text("{}\n", encoding="utf-8")
    _write_state(backfill_run, phase=DailyPhase.PREPARED)

    manual_review_run = create_daily_run_workspace(runs_root, "quality-repair")
    (manual_review_run / "manual-review-summary.json").write_text(
        "{}\n",
        encoding="utf-8",
    )
    _write_state(manual_review_run, phase=DailyPhase.PREPARED)

    report = inspect_runs(runs_root=runs_root, active_only=True)
    by_run_id = {inspection.run_id: inspection for inspection in report.runs}

    assert by_run_id["quality-repair"].run_kind is RunKind.MANUAL_REVIEW
    assert report.selected_maintenance_run_id == "quality-repair"
    assert report.selected_maintenance_run_kind is RunKind.MANUAL_REVIEW
    assert report.safe_to_start_daily_run


def test_inspection_reports_invalid_state_without_crashing(tmp_path: Path) -> None:
    runs_root = tmp_path / "runs"
    run_directory = runs_root / "broken"
    run_directory.mkdir(parents=True)
    (run_directory / "run-state.json").write_text("{not-json", encoding="utf-8")

    report = inspect_runs(runs_root=runs_root)

    assert report.runs[0].recommended_action is RunRecoveryAction.REPAIR
    assert report.runs[0].issues[0].code == "invalid_run_state"


def test_empty_run_root_is_safe_for_a_new_daily_run(tmp_path: Path) -> None:
    report = inspect_runs(runs_root=tmp_path / "missing")

    assert report.run_count == 0
    assert report.safe_to_start_daily_run
    assert not report.operator_attention_required
    assert report.runs == []

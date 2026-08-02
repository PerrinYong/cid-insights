import json
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path

from cid_insights.contracts.analysis import AnalysisJob, SourceRecordInput
from cid_insights.contracts.files import ANALYSIS_BUNDLE_FILENAMES
from cid_insights.research_attempts import (
    authorize_additional_research_attempts,
    begin_research_attempt,
    finish_research_attempt,
)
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
) -> Path:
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
    return job_directory


def _retry_schedule(tmp_path: Path) -> Path:
    schedule_path = tmp_path / "daily.json"
    schedule_path.write_text(
        json.dumps(
            {
                "research_retry_policy": {
                    "max_attempts_per_job": 3,
                    "attempt_timeout_minutes": 120,
                }
            }
        )
        + "\n",
        encoding="utf-8",
    )
    return schedule_path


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
    assert by_run_id["backfill-publish"].recommended_command == (
        f'python -m cid_insights publish-approved --run-directory "{publication_run.as_posix()}"'
    )
    assert report.selected_active_run_id == "2026-07-29"
    assert report.selected_maintenance_run_id is not None
    assert report.selected_maintenance_run_kind is RunKind.BACKFILL
    assert not report.safe_to_start_daily_run
    assert not report.operator_attention_required


def test_daily_publication_recommends_source_advancing_command(tmp_path: Path) -> None:
    runs_root = tmp_path / "runs"
    run_directory = create_daily_run_workspace(runs_root, "daily-publish")
    (run_directory / "prepared-summary.json").write_text("{}\n", encoding="utf-8")
    _write_state(run_directory, phase=DailyPhase.AGGREGATING)

    report = inspect_runs(runs_root=runs_root)
    inspection = report.runs[0]

    assert inspection.run_kind is RunKind.DAILY
    assert inspection.recommended_action is RunRecoveryAction.PUBLISH
    assert inspection.recommended_command == (
        f'python -m cid_insights publish-run --run-directory "{run_directory.as_posix()}"'
    )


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


def test_completed_maintenance_run_accepts_maintenance_publication_summary(
    tmp_path: Path,
) -> None:
    runs_root = tmp_path / "runs"
    run_directory = create_daily_run_workspace(runs_root, "backfill-completed")
    (run_directory / "backfill-summary.json").write_text("{}\n", encoding="utf-8")
    (run_directory / "maintenance-publication-summary.json").write_text(
        "{}\n",
        encoding="utf-8",
    )
    _write_state(run_directory, phase=DailyPhase.COMPLETED)

    report = inspect_runs(runs_root=runs_root)
    inspection = report.runs[0]

    assert inspection.run_kind is RunKind.BACKFILL
    assert inspection.recommended_action is RunRecoveryAction.NONE


def test_completed_run_accepts_analysis_promotion_summary(tmp_path: Path) -> None:
    runs_root = tmp_path / "runs"
    run_directory = create_daily_run_workspace(runs_root, "backfill-promoted")
    (run_directory / "backfill-summary.json").write_text("{}\n", encoding="utf-8")
    (run_directory / "analysis-promotion-summary.json").write_text("{}\n", encoding="utf-8")
    _write_state(run_directory, phase=DailyPhase.COMPLETED)

    report = inspect_runs(runs_root=runs_root)
    inspection = report.runs[0]

    assert inspection.run_kind is RunKind.BACKFILL
    assert inspection.recommended_action is RunRecoveryAction.NONE
    assert inspection.issues == []
    assert report.attention_run_count == 0
    assert not report.operator_attention_required


def test_completed_empty_maintenance_run_does_not_require_publication(tmp_path: Path) -> None:
    runs_root = tmp_path / "runs"
    run_directory = create_daily_run_workspace(runs_root, "duplicate-only")
    (run_directory / "manual-review-summary.json").write_text("{}\n", encoding="utf-8")
    _write_state(
        run_directory,
        phase=DailyPhase.COMPLETED,
        job_counts={
            "pending": 0,
            "approved": 0,
            "review_required": 0,
            "rejected": 0,
        },
    )

    inspection = inspect_runs(runs_root=runs_root).runs[0]

    assert inspection.recommended_action is RunRecoveryAction.NONE
    assert inspection.issues == []


def test_completed_daily_run_requires_daily_publication_summary(tmp_path: Path) -> None:
    runs_root = tmp_path / "runs"
    run_directory = create_daily_run_workspace(runs_root, "daily-completed")
    (run_directory / "prepared-summary.json").write_text("{}\n", encoding="utf-8")
    (run_directory / "maintenance-publication-summary.json").write_text(
        "{}\n",
        encoding="utf-8",
    )
    _write_state(run_directory, phase=DailyPhase.COMPLETED)

    inspection = inspect_runs(runs_root=runs_root).runs[0]

    assert inspection.run_kind is RunKind.DAILY
    assert inspection.recommended_action is RunRecoveryAction.REPAIR
    assert [issue.code for issue in inspection.issues] == ["completed_without_publication"]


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


def test_inspection_waits_for_an_active_research_attempt(tmp_path: Path) -> None:
    runs_root = tmp_path / "runs"
    run_directory = create_daily_run_workspace(runs_root, "active-research")
    (run_directory / "prepared-summary.json").write_text("{}\n", encoding="utf-8")
    job_directory = _pending_job(
        run_directory,
        "job-active",
        output_complete=False,
    )
    _write_state(run_directory, phase=DailyPhase.PREPARED, job_counts={"pending": 1})
    begin_research_attempt(
        job_directory=job_directory,
        schedule_path=_retry_schedule(tmp_path),
        now=datetime.now(timezone.utc),
    )

    inspection = inspect_runs(runs_root=runs_root).runs[0]

    assert inspection.recommended_action is RunRecoveryAction.WAIT
    assert inspection.research_attempt_count == 1
    assert inspection.active_research_attempt_count == 1
    assert inspection.stale_research_attempt_count == 0


def test_inspection_requires_repair_after_research_retries_are_exhausted(
    tmp_path: Path,
) -> None:
    runs_root = tmp_path / "runs"
    run_directory = create_daily_run_workspace(runs_root, "exhausted-research")
    (run_directory / "prepared-summary.json").write_text("{}\n", encoding="utf-8")
    job_directory = _pending_job(
        run_directory,
        "job-exhausted",
        output_complete=False,
    )
    _write_state(run_directory, phase=DailyPhase.PREPARED, job_counts={"pending": 1})
    schedule_path = _retry_schedule(tmp_path)
    started_at = datetime(2026, 7, 29, tzinfo=timezone.utc)
    for index in range(3):
        begin_research_attempt(
            job_directory=job_directory,
            schedule_path=schedule_path,
            now=started_at + timedelta(minutes=index * 20),
        )
        finish_research_attempt(
            job_directory=job_directory,
            outcome="failed",
            failure_code="research_failed",
            failure_message=f"Research attempt {index + 1} failed safely.",
            now=started_at + timedelta(minutes=index * 20 + 10),
        )

    inspection = inspect_runs(runs_root=runs_root).runs[0]

    assert inspection.recommended_action is RunRecoveryAction.REPAIR
    assert inspection.research_attempt_count == 3
    assert inspection.failed_research_attempt_count == 3
    assert inspection.retry_exhausted_count == 1
    assert "research_retry_limit_reached" in {issue.code for issue in inspection.issues}


def test_failed_attempt_files_are_not_ready_for_validation(tmp_path: Path) -> None:
    runs_root = tmp_path / "runs"
    run_directory = create_daily_run_workspace(runs_root, "failed-research-output")
    (run_directory / "prepared-summary.json").write_text("{}\n", encoding="utf-8")
    job_directory = _pending_job(
        run_directory,
        "job-failed-output",
        output_complete=False,
    )
    _write_state(run_directory, phase=DailyPhase.PREPARED, job_counts={"pending": 1})
    begin_research_attempt(
        job_directory=job_directory,
        schedule_path=_retry_schedule(tmp_path),
    )
    for filename in ANALYSIS_BUNDLE_FILENAMES:
        (job_directory / "output" / filename).write_text("{}\n", encoding="utf-8")
    finish_research_attempt(
        job_directory=job_directory,
        outcome="failed",
        failure_code="quality_failure",
        failure_message="The completed files did not pass the Agent's own quality check.",
    )

    inspection = inspect_runs(runs_root=runs_root).runs[0]

    assert inspection.ready_for_validation_count == 0
    assert inspection.incomplete_research_count == 1
    assert inspection.recommended_action is RunRecoveryAction.RESEARCH


def test_completed_run_retains_research_retry_and_timeout_audit(
    tmp_path: Path,
) -> None:
    runs_root = tmp_path / "runs"
    run_directory = create_daily_run_workspace(runs_root, "completed-research-audit")
    (run_directory / "prepared-summary.json").write_text("{}\n", encoding="utf-8")
    job_directory = _pending_job(
        run_directory,
        "job-retried",
        output_complete=False,
    )
    schedule_path = _retry_schedule(tmp_path)
    started_at = datetime(2026, 7, 29, tzinfo=timezone.utc)

    begin_research_attempt(
        job_directory=job_directory,
        schedule_path=schedule_path,
        now=started_at,
    )
    finish_research_attempt(
        job_directory=job_directory,
        outcome="failed",
        failure_code="source_unavailable",
        failure_message="The first attempt could not reach an official source.",
        now=started_at + timedelta(minutes=10),
    )
    begin_research_attempt(
        job_directory=job_directory,
        schedule_path=schedule_path,
        now=started_at + timedelta(minutes=20),
    )
    begin_research_attempt(
        job_directory=job_directory,
        schedule_path=schedule_path,
        now=started_at + timedelta(minutes=141),
    )
    finish_research_attempt(
        job_directory=job_directory,
        outcome="failed",
        failure_code="quality_failure",
        failure_message="The third attempt did not meet the research quality bar.",
        now=started_at + timedelta(minutes=150),
    )
    authorize_additional_research_attempts(
        job_directory=job_directory,
        additional_attempts=1,
        note="Owner reviewed the failures and approved one corrected attempt.",
        now=started_at + timedelta(minutes=151),
    )
    begin_research_attempt(
        job_directory=job_directory,
        schedule_path=schedule_path,
        now=started_at + timedelta(minutes=152),
    )
    for filename in ANALYSIS_BUNDLE_FILENAMES:
        content = "# Demo\n" if filename.endswith(".md") else "{}\n"
        (job_directory / "output" / filename).write_text(content, encoding="utf-8")
    finish_research_attempt(
        job_directory=job_directory,
        outcome="success",
        now=started_at + timedelta(minutes=160),
    )
    shutil.move(
        str(job_directory),
        str(run_directory / "jobs" / "completed" / job_directory.name),
    )
    _write_state(
        run_directory,
        phase=DailyPhase.COMPLETED,
        job_counts={"approved": 1},
    )
    (run_directory / "publication-summary.json").write_text("{}\n", encoding="utf-8")

    inspection = inspect_runs(runs_root=runs_root).runs[0]

    assert inspection.recommended_action is RunRecoveryAction.NONE
    assert inspection.research_attempt_count == 4
    assert inspection.failed_research_attempt_count == 2
    assert inspection.interrupted_research_attempt_count == 1
    assert inspection.retried_research_job_count == 1
    assert inspection.retry_authorization_count == 1
    assert inspection.active_research_attempt_count == 0
    assert inspection.retry_exhausted_count == 0


def test_empty_run_root_is_safe_for_a_new_daily_run(tmp_path: Path) -> None:
    report = inspect_runs(runs_root=tmp_path / "missing")

    assert report.run_count == 0
    assert report.safe_to_start_daily_run
    assert not report.operator_attention_required
    assert report.runs == []

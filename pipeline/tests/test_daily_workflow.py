import json
from pathlib import Path

import pytest
from cid_insights.workflows.daily import (
    DailyPhase,
    DailyRunState,
    create_daily_run_workspace,
)
from cid_insights.workflows.review import resume_review_job


def test_daily_state_only_accepts_declared_transitions() -> None:
    state = DailyRunState(run_id="run-1")
    state.transition(DailyPhase.PREPARED, "jobs created")

    assert state.phase == DailyPhase.PREPARED

    with pytest.raises(ValueError, match="invalid daily transition"):
        state.transition(DailyPhase.COMPLETED, "skipped required gates")


def test_scaffold_run_creates_expected_boundaries(tmp_path: Path) -> None:
    directory = create_daily_run_workspace(tmp_path, "run-1")

    assert (directory / "jobs/pending").is_dir()
    assert (directory / "review-queue").is_dir()
    assert (directory / "serving").is_dir()
    assert (directory / "run-state.json").is_file()


def test_resume_review_records_reason_and_returns_job_to_pending(tmp_path: Path) -> None:
    run_directory = create_daily_run_workspace(tmp_path, "run-1")
    state_path = run_directory / "run-state.json"
    state = DailyRunState.model_validate_json(state_path.read_text(encoding="utf-8"))
    state.transition(DailyPhase.PREPARED, "job created")
    state.transition(DailyPhase.RESEARCHING, "research complete")
    state.transition(DailyPhase.VALIDATING, "validation complete")
    state.transition(DailyPhase.REVIEW_PENDING, "review required")
    state_path.write_text(state.model_dump_json(indent=2) + "\n", encoding="utf-8")
    review_job = run_directory / "review-queue" / "job-1"
    review_job.mkdir()

    resumed_directory = resume_review_job(
        run_directory=run_directory,
        job_id="job-1",
        reviewer_note="Deferred one-off taxonomy suggestions.",
    )

    assert resumed_directory == run_directory / "jobs" / "pending" / "job-1"
    assert (resumed_directory / "review-resolution.json").is_file()
    resumed_state = DailyRunState.model_validate_json(state_path.read_text(encoding="utf-8"))
    assert resumed_state.phase is DailyPhase.PARTIAL
    assert resumed_state.job_counts["pending"] == 1
    assert resumed_state.job_counts["review_required"] == 0
    assert resumed_state.job_counts["rejected"] == 0


def test_resume_review_can_recover_a_rejected_job(tmp_path: Path) -> None:
    run_directory = create_daily_run_workspace(tmp_path, "run-1")
    state_path = run_directory / "run-state.json"
    state = DailyRunState.model_validate_json(state_path.read_text(encoding="utf-8"))
    state.transition(DailyPhase.PREPARED, "job created")
    state.transition(DailyPhase.RESEARCHING, "research complete")
    state.transition(DailyPhase.VALIDATING, "validation complete")
    state.transition(DailyPhase.PARTIAL, "validation rejected one job")
    state_path.write_text(state.model_dump_json(indent=2) + "\n", encoding="utf-8")
    failed_job = run_directory / "jobs" / "failed" / "job-1"
    failed_job.mkdir()

    resumed_directory = resume_review_job(
        run_directory=run_directory,
        job_id="job-1",
        reviewer_note="Corrected the evidence visit log.",
    )

    assert resumed_directory == run_directory / "jobs" / "pending" / "job-1"
    assert (resumed_directory / "review-resolution.json").is_file()
    resumed_state = DailyRunState.model_validate_json(state_path.read_text(encoding="utf-8"))
    assert resumed_state.phase is DailyPhase.PARTIAL
    assert resumed_state.job_counts["pending"] == 1
    assert resumed_state.job_counts["review_required"] == 0
    assert resumed_state.job_counts["rejected"] == 0


def test_resume_review_can_recover_approved_output_with_processing_error(
    tmp_path: Path,
) -> None:
    run_directory = create_daily_run_workspace(tmp_path, "run-1")
    state_path = run_directory / "run-state.json"
    state = DailyRunState.model_validate_json(state_path.read_text(encoding="utf-8"))
    state.transition(DailyPhase.PREPARED, "job created")
    state.transition(DailyPhase.RESEARCHING, "research complete")
    state.transition(DailyPhase.VALIDATING, "validation complete")
    state.transition(DailyPhase.PARTIAL, "approved output failed during publication")
    state_path.write_text(state.model_dump_json(indent=2) + "\n", encoding="utf-8")

    failed_job = run_directory / "jobs" / "failed" / "job-1"
    output_directory = failed_job / "output"
    output_directory.mkdir(parents=True)
    (output_directory / "review-decision.json").write_text(
        json.dumps(
            {
                "schema_version": "1.0",
                "job_id": "job-1",
                "run_id": "run-1",
                "project_id": "project-1",
                "disposition": "approved",
                "created_at": "2026-08-03T00:00:00Z",
                "checks": [
                    {
                        "check_id": "bundle_schema_valid",
                        "status": "passed",
                        "message": "Bundle satisfies its structural contract.",
                    }
                ],
                "reasons": [],
                "bundle_sha256": None,
            }
        )
        + "\n",
        encoding="utf-8",
    )
    (failed_job / "processing-error.json").write_text(
        json.dumps(
            {
                "job_directory": "job-1",
                "error_type": "ValidationError",
                "message": "execution completed_at must not precede requested_at",
                "failed_at": "2026-08-03T00:01:00Z",
            }
        )
        + "\n",
        encoding="utf-8",
    )

    resumed_directory = resume_review_job(
        run_directory=run_directory,
        job_id="job-1",
        reviewer_note="Correct the approved execution metadata and retry publication.",
    )

    resolution = json.loads(
        (resumed_directory / "review-resolution.json").read_text(encoding="utf-8")
    )
    assert resolution["resolution"] == "metadata_correction"
    assert resolution["initial_disposition"] == "approved"
    assert not (resumed_directory / "processing-error.json").is_file()
    resumed_state = DailyRunState.model_validate_json(state_path.read_text(encoding="utf-8"))
    assert resumed_state.phase is DailyPhase.PARTIAL
    assert resumed_state.job_counts["pending"] == 1

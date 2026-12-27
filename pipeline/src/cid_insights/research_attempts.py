from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Literal

from cid_insights.analysis_catalog import completed_analysis_directory_for_job
from cid_insights.contracts.analysis import AnalysisJob
from cid_insights.contracts.files import analysis_output_is_complete
from cid_insights.contracts.research import (
    RESEARCH_ATTEMPT_LEDGER_FILENAME,
    ResearchAttempt,
    ResearchAttemptLedger,
    ResearchAttemptOutcome,
    ResearchAttemptStartResult,
    ResearchRetryAuthorization,
    ResearchRetryPolicy,
)
from cid_insights.contracts.review import HumanReviewResolution
from cid_insights.quality import load_quality_policy


def load_research_retry_policy(schedule_path: Path) -> ResearchRetryPolicy:
    try:
        schedule = json.loads(schedule_path.read_text(encoding="utf-8"))
        retry_policy = schedule["research_retry_policy"]
    except (KeyError, TypeError) as error:
        raise ValueError(
            f"daily schedule is missing research_retry_policy: {schedule_path}"
        ) from error
    return ResearchRetryPolicy.model_validate(retry_policy)


def research_attempt_ledger_path(job_directory: Path) -> Path:
    return job_directory / RESEARCH_ATTEMPT_LEDGER_FILENAME


def load_research_attempt_ledger(job_directory: Path) -> ResearchAttemptLedger | None:
    ledger_path = research_attempt_ledger_path(job_directory)
    if not ledger_path.is_file():
        return None
    ledger = ResearchAttemptLedger.model_validate_json(ledger_path.read_text(encoding="utf-8"))
    job = _load_job(job_directory)
    if (
        ledger.job_id != job.job_id
        or ledger.run_id != job.run_id
        or ledger.project_id != job.project_id
    ):
        raise ValueError("research attempt ledger identity differs from Analysis Job")
    return ledger


def _load_job(job_directory: Path) -> AnalysisJob:
    return AnalysisJob.model_validate_json(
        (job_directory / "analysis-job.json").read_text(encoding="utf-8")
    )


def _write_ledger(job_directory: Path, ledger: ResearchAttemptLedger) -> Path:
    ledger_path = research_attempt_ledger_path(job_directory)
    temporary_path = ledger_path.with_suffix(".json.tmp")
    temporary_path.write_text(
        ledger.model_dump_json(indent=2) + "\n",
        encoding="utf-8",
    )
    temporary_path.replace(ledger_path)
    return ledger_path


def _updated_attempt(
    attempt: ResearchAttempt,
    **updates: object,
) -> ResearchAttempt:
    return ResearchAttempt.model_validate(
        {
            **attempt.model_dump(),
            **updates,
        }
    )


def _archive_incomplete_output(
    *,
    job_directory: Path,
    ledger: ResearchAttemptLedger,
) -> None:
    if not ledger.attempts:
        return
    previous_attempt = ledger.attempts[-1]
    if previous_attempt.archived_output_directory is not None:
        return
    output_directory = job_directory / "output"
    archive_directory = (
        job_directory / "attempt-history" / f"attempt-{previous_attempt.attempt_number:03d}-output"
    )
    for path in (output_directory, archive_directory.parent, archive_directory):
        if path.is_symlink() or path.is_junction():
            raise ValueError(f"unsafe attempt directory: {path}")
    has_output = output_directory.is_dir() and any(output_directory.iterdir())
    if archive_directory.exists():
        if has_output or not archive_directory.is_dir() or not any(archive_directory.iterdir()):
            raise FileExistsError(f"research attempt archive already exists: {archive_directory}")
        # Interrupted after rename, before the ledger was persisted.
    elif has_output:
        archive_directory.parent.mkdir(exist_ok=True)
        # Never fall back to copy + unlink on a Windows sharing violation.
        output_directory.rename(archive_directory)
    else:
        return
    output_directory.mkdir(exist_ok=True)
    ledger.attempts[-1] = _updated_attempt(
        previous_attempt,
        archived_output_directory=archive_directory.relative_to(job_directory).as_posix(),
    )


def archive_failed_research_output(job_directory: Path) -> None:
    """Let the supervisor retire failed output before launching a sandboxed retry."""
    ledger = load_research_attempt_ledger(job_directory)
    if not ledger or not ledger.attempts or ledger.retry_limit_reached:
        return
    last = ledger.attempts[-1]
    if last.outcome not in (ResearchAttemptOutcome.FAILED, ResearchAttemptOutcome.INTERRUPTED):
        return
    _archive_incomplete_output(job_directory=job_directory, ledger=ledger)
    if ledger.attempts[-1] != last:
        _write_ledger(job_directory, ledger)


def _review_repair_is_authorized(
    *,
    job_directory: Path,
    job: AnalysisJob,
    ledger: ResearchAttemptLedger,
) -> bool:
    """Allow one in-place repair for the latest successful reviewed bundle."""
    resolution_path = job_directory / "review-resolution.json"
    if not resolution_path.is_file():
        return False
    resolution = HumanReviewResolution.model_validate_json(
        resolution_path.read_text(encoding="utf-8")
    )
    latest_attempt = ledger.attempts[-1]
    return (
        resolution.job_id == job.job_id
        and resolution.resolution == "requeue_after_review"
        and latest_attempt.outcome is ResearchAttemptOutcome.SUCCESS
        and latest_attempt.completed_at is not None
        and resolution.resolved_at > latest_attempt.completed_at
    )


def _interrupt_stale_attempt(
    *,
    ledger: ResearchAttemptLedger,
    now: datetime,
) -> bool:
    if not ledger.has_active_attempt:
        return False
    active_attempt = ledger.attempts[-1]
    timeout = timedelta(minutes=ledger.attempt_timeout_minutes)
    if now - active_attempt.started_at <= timeout:
        return False
    ledger.attempts[-1] = _updated_attempt(
        active_attempt,
        completed_at=now,
        outcome=ResearchAttemptOutcome.INTERRUPTED,
        failure_code="attempt_timeout",
        failure_message=(
            "The previous research attempt remained in progress beyond the "
            f"{ledger.attempt_timeout_minutes}-minute timeout."
        ),
    )
    return True


def begin_research_attempt(
    *,
    job_directory: Path,
    schedule_path: Path,
    analysis_root: Path = Path("data/analysis-artifacts"),
    quality_policy_path: Path = Path("config/quality/defaults.json"),
    now: datetime | None = None,
) -> ResearchAttemptStartResult:
    current_time = now or datetime.now(timezone.utc)
    job = _load_job(job_directory)
    if job.analysis_mode != "content_quality_refresh":
        completed_directory = completed_analysis_directory_for_job(
            job=job,
            analysis_root=analysis_root,
            quality_policy=load_quality_policy(quality_policy_path),
        )
        if completed_directory is not None:
            raise ValueError(
                "analysis already completed for the current project input: "
                f"{completed_directory.as_posix()}"
            )
    policy = load_research_retry_policy(schedule_path)
    ledger = load_research_attempt_ledger(job_directory)
    if ledger is None:
        ledger = ResearchAttemptLedger(
            job_id=job.job_id,
            run_id=job.run_id,
            project_id=job.project_id,
            base_max_attempts=policy.max_attempts_per_job,
            attempt_timeout_minutes=policy.attempt_timeout_minutes,
        )

    interrupted = _interrupt_stale_attempt(ledger=ledger, now=current_time)
    if interrupted:
        _write_ledger(job_directory, ledger)
    if ledger.has_active_attempt:
        active_attempt = ledger.attempts[-1]
        return ResearchAttemptStartResult(
            ledger_path=research_attempt_ledger_path(job_directory).as_posix(),
            attempt_number=active_attempt.attempt_number,
            started_new_attempt=False,
            allowed_attempt_count=ledger.allowed_attempt_count,
            remaining_attempt_count=max(
                ledger.allowed_attempt_count - len(ledger.attempts),
                0,
            ),
        )
    repair_after_review = ledger.succeeded and _review_repair_is_authorized(
        job_directory=job_directory,
        job=job,
        ledger=ledger,
    )
    if ledger.succeeded and not repair_after_review:
        raise ValueError("successful research attempt cannot be started again")
    if ledger.retry_limit_reached:
        raise ValueError(
            f"research retry limit reached for {job.job_id}: "
            f"{len(ledger.attempts)}/{ledger.allowed_attempt_count}"
        )

    if ledger.attempts and not repair_after_review:
        _archive_incomplete_output(job_directory=job_directory, ledger=ledger)
    attempt = ResearchAttempt(
        attempt_number=len(ledger.attempts) + 1,
        started_at=current_time,
        outcome=ResearchAttemptOutcome.IN_PROGRESS,
    )
    ledger.attempts.append(attempt)
    ledger_path = _write_ledger(job_directory, ledger)
    return ResearchAttemptStartResult(
        ledger_path=ledger_path.as_posix(),
        attempt_number=attempt.attempt_number,
        started_new_attempt=True,
        allowed_attempt_count=ledger.allowed_attempt_count,
        remaining_attempt_count=max(
            ledger.allowed_attempt_count - len(ledger.attempts),
            0,
        ),
    )


def finish_research_attempt(
    *,
    job_directory: Path,
    outcome: Literal["success", "failed", "interrupted"],
    failure_code: str | None = None,
    failure_message: str | None = None,
    now: datetime | None = None,
) -> Path:
    current_time = now or datetime.now(timezone.utc)
    ledger = load_research_attempt_ledger(job_directory)
    if ledger is None or not ledger.attempts:
        raise ValueError("research attempt has not been started")
    latest_attempt = ledger.attempts[-1]
    expected_outcome = ResearchAttemptOutcome(outcome)
    if latest_attempt.outcome is not ResearchAttemptOutcome.IN_PROGRESS:
        if latest_attempt.outcome is expected_outcome:
            return research_attempt_ledger_path(job_directory)
        raise ValueError(
            f"research attempt is already {latest_attempt.outcome.value}, "
            f"not {expected_outcome.value}"
        )
    if expected_outcome is ResearchAttemptOutcome.SUCCESS:
        job = _load_job(job_directory)
        if not analysis_output_is_complete(job_directory / "output", job):
            raise ValueError("successful research attempt requires a complete analysis output")
        failure_code = None
        failure_message = None
    elif failure_code is None or not failure_message:
        raise ValueError("failed research attempt requires failure_code and failure_message")

    ledger.attempts[-1] = _updated_attempt(
        latest_attempt,
        completed_at=current_time,
        outcome=expected_outcome,
        failure_code=failure_code,
        failure_message=failure_message,
    )
    return _write_ledger(job_directory, ledger)


def research_output_is_ready_for_processing(job_directory: Path) -> bool:
    """Close a recoverable active attempt and reject output from a failed attempt."""
    ledger = load_research_attempt_ledger(job_directory)
    if ledger is None:
        job = _load_job(job_directory)
        if job.schema_version == "1.2":
            raise ValueError("Analysis Job 1.2 requires a program-opened research attempt")
        # Jobs created before mandatory attempt tracking remain processable.
        return True
    if ledger.has_active_attempt:
        finish_research_attempt(job_directory=job_directory, outcome="success")
        return True
    return ledger.succeeded


def authorize_additional_research_attempts(
    *,
    job_directory: Path,
    additional_attempts: int,
    note: str,
    now: datetime | None = None,
) -> Path:
    if additional_attempts < 1 or additional_attempts > 10:
        raise ValueError("additional_attempts must be between 1 and 10")
    ledger = load_research_attempt_ledger(job_directory)
    if ledger is None:
        raise ValueError("research attempt ledger does not exist")
    if not ledger.retry_limit_reached:
        raise ValueError(
            "additional research attempts can only be authorized after the current "
            "retry limit is reached"
        )
    ledger.retry_authorizations.append(
        ResearchRetryAuthorization(
            authorized_at=now or datetime.now(timezone.utc),
            additional_attempts=additional_attempts,
            note=note.strip(),
        )
    )
    return _write_ledger(job_directory, ledger)

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Literal

from pydantic import Field, ValidationError

from cid_insights.contracts.analysis import AnalysisJob
from cid_insights.contracts.base import ContractModel
from cid_insights.contracts.files import analysis_output_is_complete
from cid_insights.contracts.research import ResearchAttemptOutcome
from cid_insights.research_attempts import load_research_attempt_ledger
from cid_insights.workflows.daily import DailyPhase, DailyRunState


class RunKind(str, Enum):
    DAILY = "daily"
    BACKFILL = "backfill"
    MANUAL_REVIEW = "manual_review"
    UNKNOWN = "unknown"


class RunRecoveryAction(str, Enum):
    PREPARE = "prepare"
    RESEARCH = "research"
    WAIT = "wait"
    PROCESS = "process"
    REVIEW = "review"
    PUBLISH = "publish"
    NONE = "none"
    REPAIR = "repair"


class RunStatusIssue(ContractModel):
    severity: Literal["warning", "error"]
    code: str
    message: str


class RunInspection(ContractModel):
    run_id: str
    run_directory: str
    run_kind: RunKind
    phase: DailyPhase | None
    created_at: datetime | None
    last_event_at: datetime | None
    is_terminal: bool
    actual_job_counts: dict[str, int]
    recorded_job_counts: dict[str, int]
    ready_for_validation_count: int = Field(ge=0)
    incomplete_research_count: int = Field(ge=0)
    research_attempt_count: int = Field(ge=0)
    failed_research_attempt_count: int = Field(ge=0)
    interrupted_research_attempt_count: int = Field(ge=0)
    retried_research_job_count: int = Field(ge=0)
    retry_authorization_count: int = Field(ge=0)
    active_research_attempt_count: int = Field(ge=0)
    stale_research_attempt_count: int = Field(ge=0)
    retry_exhausted_count: int = Field(ge=0)
    recommended_action: RunRecoveryAction
    recommended_command: str | None
    issues: list[RunStatusIssue] = Field(default_factory=list)

    @property
    def requires_operator_attention(self) -> bool:
        return self.recommended_action in {RunRecoveryAction.REVIEW, RunRecoveryAction.REPAIR}


class RunInspectionReport(ContractModel):
    schema_version: Literal["1.3"] = "1.3"
    generated_at: datetime
    runs_root: str
    run_count: int = Field(ge=0)
    active_run_count: int = Field(ge=0)
    completed_run_count: int = Field(ge=0)
    attention_run_count: int = Field(ge=0)
    returned_run_count: int = Field(ge=0)
    safe_to_start_daily_run: bool
    selected_active_run_id: str | None
    selected_maintenance_run_id: str | None
    selected_maintenance_run_kind: RunKind | None
    operator_attention_required: bool
    issues: list[RunStatusIssue] = Field(default_factory=list)
    runs: list[RunInspection] = Field(default_factory=list)


def _run_kind(run_directory: Path) -> RunKind:
    if (run_directory / "prepared-summary.json").is_file():
        return RunKind.DAILY
    if (run_directory / "backfill-summary.json").is_file():
        return RunKind.BACKFILL
    if (run_directory / "manual-review-summary.json").is_file():
        return RunKind.MANUAL_REVIEW
    return RunKind.UNKNOWN


def _completed_publication_names(run_kind: RunKind) -> tuple[str, ...]:
    if run_kind in {RunKind.BACKFILL, RunKind.MANUAL_REVIEW}:
        return (
            "analysis-promotion-summary.json",
            "maintenance-publication-summary.json",
            "publication-summary.json",
        )
    return ("analysis-promotion-summary.json", "publication-summary.json")


def _job_directories(path: Path) -> list[Path]:
    if not path.is_dir():
        return []
    return sorted(entry for entry in path.iterdir() if entry.is_dir())


def _job_output_is_ready(job_directory: Path) -> bool:
    try:
        job = AnalysisJob.model_validate_json(
            (job_directory / "analysis-job.json").read_text(encoding="utf-8")
        )
    except (ValidationError, ValueError, OSError):
        return False
    return analysis_output_is_complete(job_directory / "output", job)


@dataclass(frozen=True)
class _RunJobInventory:
    counts: dict[str, int]
    ready_for_validation_count: int
    incomplete_research_count: int
    research_attempt_count: int
    failed_research_attempt_count: int
    interrupted_research_attempt_count: int
    retried_research_job_count: int
    retry_authorization_count: int
    active_research_attempt_count: int
    stale_research_attempt_count: int
    retry_exhausted_count: int
    last_research_event_at: datetime | None
    issues: list[RunStatusIssue]


def _run_job_inventory(
    run_directory: Path,
    *,
    now: datetime,
) -> _RunJobInventory:
    pending_jobs = _job_directories(run_directory / "jobs" / "pending")
    completed_jobs = _job_directories(run_directory / "jobs" / "completed")
    review_jobs = _job_directories(run_directory / "review-queue")
    rejected_jobs = _job_directories(run_directory / "jobs" / "failed")
    ready_for_validation_count = 0
    counts = {
        "pending": len(pending_jobs),
        "approved": len(completed_jobs),
        "review_required": len(review_jobs),
        "rejected": len(rejected_jobs),
    }
    classified = _job_directories(run_directory / "jobs" / "classified")
    if classified:
        counts["classification_only"] = len(classified)
    research_attempt_count = 0
    failed_research_attempt_count = 0
    interrupted_research_attempt_count = 0
    retried_research_job_count = 0
    retry_authorization_count = 0
    active_research_attempt_count = 0
    stale_research_attempt_count = 0
    retry_exhausted_count = 0
    last_research_event_at: datetime | None = None
    issues: list[RunStatusIssue] = []

    job_locations = [
        *((job_directory, True) for job_directory in pending_jobs),
        *((job_directory, False) for job_directory in completed_jobs),
        *((job_directory, False) for job_directory in review_jobs),
        *((job_directory, False) for job_directory in rejected_jobs),
    ]
    for job_directory, is_pending in job_locations:
        output_is_ready = _job_output_is_ready(job_directory) if is_pending else False
        try:
            ledger = load_research_attempt_ledger(job_directory)
        except (ValidationError, ValueError, OSError) as error:
            issues.append(
                RunStatusIssue(
                    severity="error",
                    code="invalid_research_attempt_ledger",
                    message=(
                        f"{job_directory.name} research-attempts.json cannot be loaded: {error}"
                    ),
                )
            )
            continue
        if ledger is None:
            if is_pending:
                ready_for_validation_count += output_is_ready
            continue

        if is_pending and output_is_ready and (ledger.succeeded or ledger.has_active_attempt):
            ready_for_validation_count += 1
        research_attempt_count += len(ledger.attempts)
        failed_research_attempt_count += sum(
            attempt.outcome is ResearchAttemptOutcome.FAILED for attempt in ledger.attempts
        )
        interrupted_research_attempt_count += sum(
            attempt.outcome is ResearchAttemptOutcome.INTERRUPTED for attempt in ledger.attempts
        )
        retried_research_job_count += len(ledger.attempts) > 1
        retry_authorization_count += len(ledger.retry_authorizations)
        if ledger.has_active_attempt:
            if not is_pending:
                issues.append(
                    RunStatusIssue(
                        severity="error",
                        code="active_research_attempt_outside_pending",
                        message=(
                            f"{job_directory.name} has an active research attempt "
                            "outside jobs/pending"
                        ),
                    )
                )
            else:
                active_research_attempt_count += 1
                active_attempt = ledger.attempts[-1]
                if (
                    now - active_attempt.started_at
                ).total_seconds() > ledger.attempt_timeout_minutes * 60:
                    stale_research_attempt_count += 1
        if is_pending and ledger.retry_limit_reached:
            retry_exhausted_count += 1
            issues.append(
                RunStatusIssue(
                    severity="error",
                    code="research_retry_limit_reached",
                    message=(
                        f"{job_directory.name} exhausted its research retry limit "
                        f"({len(ledger.attempts)}/{ledger.allowed_attempt_count}); "
                        "inspect the attempt history before authorizing another attempt"
                    ),
                )
            )
        for attempt in ledger.attempts:
            event_at = attempt.completed_at or attempt.started_at
            if last_research_event_at is None or event_at > last_research_event_at:
                last_research_event_at = event_at

    return _RunJobInventory(
        counts=counts,
        ready_for_validation_count=ready_for_validation_count,
        incomplete_research_count=len(pending_jobs) - ready_for_validation_count,
        research_attempt_count=research_attempt_count,
        failed_research_attempt_count=failed_research_attempt_count,
        interrupted_research_attempt_count=interrupted_research_attempt_count,
        retried_research_job_count=retried_research_job_count,
        retry_authorization_count=retry_authorization_count,
        active_research_attempt_count=active_research_attempt_count,
        stale_research_attempt_count=stale_research_attempt_count,
        retry_exhausted_count=retry_exhausted_count,
        last_research_event_at=last_research_event_at,
        issues=issues,
    )


def _recovery_action(
    *,
    phase: DailyPhase,
    actual_job_counts: dict[str, int],
    ready_for_validation_count: int,
    incomplete_research_count: int,
    active_research_attempt_count: int,
    stale_research_attempt_count: int,
) -> RunRecoveryAction:
    if phase is DailyPhase.COMPLETED:
        return RunRecoveryAction.NONE
    if phase in {DailyPhase.FAILED, DailyPhase.PUBLICATION_READY}:
        return RunRecoveryAction.REPAIR
    if phase is DailyPhase.CREATED:
        return RunRecoveryAction.PREPARE
    if phase is DailyPhase.AGGREGATING:
        return RunRecoveryAction.PUBLISH
    has_review_work = bool(actual_job_counts["review_required"] or actual_job_counts["rejected"])
    if phase is DailyPhase.REVIEW_PENDING:
        return RunRecoveryAction.REVIEW if has_review_work else RunRecoveryAction.REPAIR
    if phase is DailyPhase.PARTIAL and has_review_work:
        return RunRecoveryAction.REVIEW
    if has_review_work:
        # A task may have moved immediately before a process was interrupted.
        # Reprocessing first reconciles the persisted phase and directory counts.
        return RunRecoveryAction.PROCESS
    if active_research_attempt_count > stale_research_attempt_count:
        return RunRecoveryAction.WAIT
    if incomplete_research_count:
        return RunRecoveryAction.RESEARCH
    if ready_for_validation_count or phase in {
        DailyPhase.PREPARED,
        DailyPhase.RESEARCHING,
        DailyPhase.VALIDATING,
        DailyPhase.PARTIAL,
        DailyPhase.REVIEW_PENDING,
    }:
        return RunRecoveryAction.PROCESS
    return RunRecoveryAction.REPAIR


def _recommended_command(
    *,
    run_id: str,
    run_directory: Path,
    run_kind: RunKind,
    action: RunRecoveryAction,
) -> str | None:
    run_path = run_directory.as_posix()
    if action is RunRecoveryAction.PREPARE:
        return (
            "python -m cid_insights prepare-run "
            f"--run-id {run_id} --baseline data/current/source-snapshot.json"
        )
    if action is RunRecoveryAction.PROCESS:
        return f'python -m cid_insights process-run --run-directory "{run_path}"'
    if action is RunRecoveryAction.PUBLISH:
        if run_kind in {RunKind.BACKFILL, RunKind.MANUAL_REVIEW}:
            return f'python -m cid_insights publish-approved --run-directory "{run_path}"'
        return f'python -m cid_insights publish-run --run-directory "{run_path}"'
    return None


def _has_blocking_issue(inspection: RunInspection) -> bool:
    return inspection.requires_operator_attention or any(
        issue.severity == "error" for issue in inspection.issues
    )


def _prepared_source_quality_issues(run_directory: Path) -> list[RunStatusIssue]:
    summary_path = run_directory / "prepared-summary.json"
    if not summary_path.is_file():
        return []
    try:
        summary = json.loads(summary_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return []
    issues: list[RunStatusIssue] = []
    new_error_count = summary.get("new_error_count")
    if (
        not isinstance(new_error_count, bool)
        and isinstance(new_error_count, int)
        and new_error_count > 0
    ):
        issues.append(
            RunStatusIssue(
                severity="warning",
                code="new_source_parse_errors",
                message=(
                    f"{new_error_count} source parse error(s) are new relative to the "
                    "published baseline; inspect quality/parse-issues.json"
                ),
            )
        )
    unmatched_identity_decision_count = summary.get("unmatched_source_identity_decision_count")
    if (
        not isinstance(unmatched_identity_decision_count, bool)
        and isinstance(unmatched_identity_decision_count, int)
        and unmatched_identity_decision_count > 0
    ):
        issues.append(
            RunStatusIssue(
                severity="error",
                code="stale_source_identity_decisions",
                message=(
                    f"{unmatched_identity_decision_count} active source identity "
                    "decision(s) no longer match a complete current conflict group; "
                    "inspect quality/identity/review.json"
                ),
            )
        )
    return issues


def inspect_run_directory(run_directory: Path) -> RunInspection:
    now = datetime.now(timezone.utc)
    inventory = _run_job_inventory(run_directory, now=now)
    run_kind = _run_kind(run_directory)
    actual_counts = inventory.counts
    ready_count = inventory.ready_for_validation_count
    incomplete_count = inventory.incomplete_research_count
    state_path = run_directory / "run-state.json"
    issues = [
        *_prepared_source_quality_issues(run_directory),
        *inventory.issues,
    ]
    try:
        run_state = DailyRunState.model_validate_json(state_path.read_text(encoding="utf-8"))
    except (ValidationError, ValueError, OSError) as error:
        return RunInspection(
            run_id=run_directory.name,
            run_directory=run_directory.as_posix(),
            run_kind=run_kind,
            phase=None,
            created_at=None,
            last_event_at=inventory.last_research_event_at,
            is_terminal=False,
            actual_job_counts=actual_counts,
            recorded_job_counts={},
            ready_for_validation_count=ready_count,
            incomplete_research_count=incomplete_count,
            research_attempt_count=inventory.research_attempt_count,
            failed_research_attempt_count=inventory.failed_research_attempt_count,
            interrupted_research_attempt_count=(inventory.interrupted_research_attempt_count),
            retried_research_job_count=inventory.retried_research_job_count,
            retry_authorization_count=inventory.retry_authorization_count,
            active_research_attempt_count=inventory.active_research_attempt_count,
            stale_research_attempt_count=inventory.stale_research_attempt_count,
            retry_exhausted_count=inventory.retry_exhausted_count,
            recommended_action=RunRecoveryAction.REPAIR,
            recommended_command=None,
            issues=[
                *issues,
                RunStatusIssue(
                    severity="error",
                    code="invalid_run_state",
                    message=f"run-state.json cannot be loaded: {error}",
                ),
            ],
        )

    if run_state.run_id != run_directory.name:
        issues.append(
            RunStatusIssue(
                severity="error",
                code="run_id_mismatch",
                message=(
                    f"state run_id {run_state.run_id!r} does not match "
                    f"directory {run_directory.name!r}"
                ),
            )
        )

    for count_name, recorded_count in run_state.job_counts.items():
        actual_count = actual_counts.get(count_name)
        if actual_count is not None and recorded_count != actual_count:
            issues.append(
                RunStatusIssue(
                    severity="warning",
                    code="job_count_drift",
                    message=(
                        f"{count_name} count is {actual_count} on disk "
                        f"but {recorded_count} in run-state.json"
                    ),
                )
            )

    outstanding_count = (
        actual_counts["pending"] + actual_counts["review_required"] + actual_counts["rejected"]
    )
    if run_state.phase is DailyPhase.COMPLETED:
        if outstanding_count:
            issues.append(
                RunStatusIssue(
                    severity="error",
                    code="completed_with_outstanding_jobs",
                    message="completed run still contains pending, review, or rejected jobs",
                )
            )
        publication_names = _completed_publication_names(run_kind)
        is_empty_maintenance_run = run_kind in {
            RunKind.BACKFILL,
            RunKind.MANUAL_REVIEW,
        } and not any(actual_counts.values())
        if not is_empty_maintenance_run and not any(
            (run_directory / name).is_file() for name in publication_names
        ):
            expected_names = " or ".join(publication_names)
            issues.append(
                RunStatusIssue(
                    severity="error",
                    code="completed_without_publication",
                    message=f"completed run has no {expected_names}",
                )
            )
    if run_state.phase is DailyPhase.AGGREGATING and outstanding_count:
        issues.append(
            RunStatusIssue(
                severity="error",
                code="aggregation_has_blocking_jobs",
                message="aggregating run still contains pending, review, or rejected jobs",
            )
        )

    action = _recovery_action(
        phase=run_state.phase,
        actual_job_counts=actual_counts,
        ready_for_validation_count=ready_count,
        incomplete_research_count=incomplete_count,
        active_research_attempt_count=inventory.active_research_attempt_count,
        stale_research_attempt_count=inventory.stale_research_attempt_count,
    )
    if any(issue.severity == "error" for issue in issues):
        action = RunRecoveryAction.REPAIR

    state_event_at = run_state.events[-1].at if run_state.events else run_state.created_at
    last_event_at = max(
        event_at
        for event_at in (state_event_at, inventory.last_research_event_at)
        if event_at is not None
    )

    return RunInspection(
        run_id=run_state.run_id,
        run_directory=run_directory.as_posix(),
        run_kind=run_kind,
        phase=run_state.phase,
        created_at=run_state.created_at,
        last_event_at=last_event_at,
        is_terminal=run_state.phase is DailyPhase.COMPLETED,
        actual_job_counts=actual_counts,
        recorded_job_counts=run_state.job_counts,
        ready_for_validation_count=ready_count,
        incomplete_research_count=incomplete_count,
        research_attempt_count=inventory.research_attempt_count,
        failed_research_attempt_count=inventory.failed_research_attempt_count,
        interrupted_research_attempt_count=inventory.interrupted_research_attempt_count,
        retried_research_job_count=inventory.retried_research_job_count,
        retry_authorization_count=inventory.retry_authorization_count,
        active_research_attempt_count=inventory.active_research_attempt_count,
        stale_research_attempt_count=inventory.stale_research_attempt_count,
        retry_exhausted_count=inventory.retry_exhausted_count,
        recommended_action=action,
        recommended_command=_recommended_command(
            run_id=run_state.run_id,
            run_directory=run_directory,
            run_kind=run_kind,
            action=action,
        ),
        issues=issues,
    )


def inspect_runs(
    *,
    runs_root: Path,
    active_only: bool = False,
    limit: int = 20,
) -> RunInspectionReport:
    if limit < 1:
        raise ValueError("run inspection limit must be at least 1")

    run_directories = (
        sorted(entry for entry in runs_root.iterdir() if entry.is_dir())
        if runs_root.is_dir()
        else []
    )
    inspections = [inspect_run_directory(run_directory) for run_directory in run_directories]
    inspections.sort(
        key=lambda inspection: (
            inspection.last_event_at or datetime.min.replace(tzinfo=timezone.utc),
            inspection.run_id,
        ),
        reverse=True,
    )
    active_runs = [inspection for inspection in inspections if not inspection.is_terminal]
    completed_runs = [inspection for inspection in inspections if inspection.is_terminal]
    daily_candidates = [
        inspection
        for inspection in active_runs
        if inspection.run_kind in {RunKind.DAILY, RunKind.UNKNOWN}
    ]
    maintenance_candidates = [
        inspection
        for inspection in active_runs
        if inspection.run_kind in {RunKind.BACKFILL, RunKind.MANUAL_REVIEW}
    ]
    maintenance_candidates.sort(
        key=lambda inspection: (
            0 if inspection.run_kind is RunKind.MANUAL_REVIEW else 1,
            inspection.last_event_at or datetime.min.replace(tzinfo=timezone.utc),
            inspection.run_id,
        )
    )
    report_issues: list[RunStatusIssue] = []
    if len(daily_candidates) > 1:
        report_issues.append(
            RunStatusIssue(
                severity="error",
                code="multiple_active_daily_runs",
                message=(
                    "multiple unfinished daily or unclassified runs exist; "
                    "reconcile the oldest source baseline before starting another"
                ),
            )
        )

    selected_run = daily_candidates[0] if len(daily_candidates) == 1 else None
    selected_maintenance_run = maintenance_candidates[0] if maintenance_candidates else None
    operator_attention_required = bool(report_issues) or any(
        inspection.run_kind in {RunKind.DAILY, RunKind.UNKNOWN} and _has_blocking_issue(inspection)
        for inspection in inspections
    )
    blocking_historical_issue = any(
        inspection.run_kind in {RunKind.DAILY, RunKind.UNKNOWN} and _has_blocking_issue(inspection)
        for inspection in inspections
    )
    selected_inspections = active_runs if active_only else inspections
    if active_only and selected_run is not None:
        selected_inspections = [
            selected_run,
            *[
                inspection
                for inspection in selected_inspections
                if inspection.run_id != selected_run.run_id
            ],
        ]
    if active_only and selected_maintenance_run is not None:
        leading_run_ids = {
            inspection.run_id
            for inspection in (selected_run, selected_maintenance_run)
            if inspection is not None
        }
        selected_inspections = [
            *([selected_run] if selected_run is not None else []),
            selected_maintenance_run,
            *[
                inspection
                for inspection in selected_inspections
                if inspection.run_id not in leading_run_ids
            ],
        ]
    selected_inspections = selected_inspections[:limit]

    return RunInspectionReport(
        generated_at=datetime.now(timezone.utc),
        runs_root=runs_root.as_posix(),
        run_count=len(inspections),
        active_run_count=len(active_runs),
        completed_run_count=len(completed_runs),
        attention_run_count=sum(
            inspection.requires_operator_attention or bool(inspection.issues)
            for inspection in inspections
        ),
        returned_run_count=len(selected_inspections),
        safe_to_start_daily_run=(
            not daily_candidates and not report_issues and not blocking_historical_issue
        ),
        selected_active_run_id=selected_run.run_id if selected_run is not None else None,
        selected_maintenance_run_id=(
            selected_maintenance_run.run_id if selected_maintenance_run is not None else None
        ),
        selected_maintenance_run_kind=(
            selected_maintenance_run.run_kind if selected_maintenance_run is not None else None
        ),
        operator_attention_required=operator_attention_required,
        issues=report_issues,
        runs=selected_inspections,
    )

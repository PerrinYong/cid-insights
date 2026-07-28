from __future__ import annotations

import json
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path

from pydantic import Field

from cid_insights.analysis_jobs import create_analysis_jobs
from cid_insights.changes import detect_project_changes
from cid_insights.contracts.base import ContractModel
from cid_insights.contracts.source import (
    IssueSeverity,
    ParsedSourceSnapshot,
    PreparedRunSummary,
)
from cid_insights.source_markdown import parse_upstream_snapshot
from cid_insights.upstream import capture_upstream_snapshot, load_source_manifest


class DailyPhase(str, Enum):
    CREATED = "created"
    PREPARED = "prepared"
    RESEARCHING = "researching"
    VALIDATING = "validating"
    REVIEW_PENDING = "review_pending"
    AGGREGATING = "aggregating"
    PUBLICATION_READY = "publication_ready"
    COMPLETED = "completed"
    PARTIAL = "partial"
    FAILED = "failed"


DAILY_PHASE_TRANSITIONS: dict[DailyPhase, set[DailyPhase]] = {
    DailyPhase.CREATED: {DailyPhase.PREPARED, DailyPhase.FAILED},
    DailyPhase.PREPARED: {DailyPhase.RESEARCHING, DailyPhase.FAILED},
    DailyPhase.RESEARCHING: {
        DailyPhase.VALIDATING,
        DailyPhase.PARTIAL,
        DailyPhase.FAILED,
    },
    DailyPhase.VALIDATING: {
        DailyPhase.REVIEW_PENDING,
        DailyPhase.AGGREGATING,
        DailyPhase.PARTIAL,
        DailyPhase.FAILED,
    },
    DailyPhase.REVIEW_PENDING: {DailyPhase.AGGREGATING, DailyPhase.PARTIAL},
    DailyPhase.AGGREGATING: {
        DailyPhase.PUBLICATION_READY,
        DailyPhase.PARTIAL,
        DailyPhase.FAILED,
    },
    DailyPhase.PUBLICATION_READY: {DailyPhase.COMPLETED, DailyPhase.FAILED},
    DailyPhase.PARTIAL: {
        DailyPhase.RESEARCHING,
        DailyPhase.VALIDATING,
        DailyPhase.AGGREGATING,
    },
    DailyPhase.FAILED: {DailyPhase.PREPARED},
    DailyPhase.COMPLETED: set(),
}


class DailyPhaseEvent(ContractModel):
    phase: DailyPhase
    at: datetime
    summary: str


class DailyRunState(ContractModel):
    schema_version: str = "1.0"
    run_id: str
    phase: DailyPhase = DailyPhase.CREATED
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    events: list[DailyPhaseEvent] = Field(default_factory=list)
    job_counts: dict[str, int] = Field(default_factory=dict)

    def transition(self, next_phase: DailyPhase, summary: str) -> None:
        if next_phase not in DAILY_PHASE_TRANSITIONS[self.phase]:
            raise ValueError(f"invalid daily transition: {self.phase} -> {next_phase}")
        self.phase = next_phase
        self.events.append(
            DailyPhaseEvent(phase=next_phase, at=datetime.now(timezone.utc), summary=summary)
        )


def create_daily_run_workspace(runs_root: Path, run_id: str) -> Path:
    run_directory = runs_root / run_id
    for relative_directory in (
        "input/source-snapshots",
        "parsed",
        "change-events",
        "jobs/pending",
        "jobs/completed",
        "jobs/failed",
        "quality",
        "review-queue",
        "validated",
        "metrics",
        "serving",
        "logs",
    ):
        (run_directory / relative_directory).mkdir(parents=True, exist_ok=True)

    initial_state = DailyRunState(run_id=run_id)
    state_path = run_directory / "run-state.json"
    if state_path.exists():
        existing_state = DailyRunState.model_validate_json(state_path.read_text(encoding="utf-8"))
        if existing_state.run_id != run_id:
            raise ValueError(f"run state does not match requested run_id: {run_id}")
        return run_directory
    state_path.write_text(
        json.dumps(initial_state.model_dump(mode="json"), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return run_directory


def _write_contract(path: Path, contract: ContractModel) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(contract.model_dump(mode="json"), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def _load_baseline(path: Path | None) -> ParsedSourceSnapshot | None:
    if path is None:
        return None
    return ParsedSourceSnapshot.model_validate_json(path.read_text(encoding="utf-8"))


def prepare_daily_run(
    *,
    runs_root: Path,
    run_id: str,
    source_manifest_path: Path,
    taxonomy_version: str,
    baseline_path: Path | None = None,
    repository_url: str | None = None,
    local_repository: Path | None = None,
) -> Path:
    run_directory = create_daily_run_workspace(runs_root, run_id)
    source_manifest = load_source_manifest(source_manifest_path)
    source_snapshot = capture_upstream_snapshot(
        manifest=source_manifest,
        snapshots_root=run_directory / "input" / "source-snapshots",
        repository_url=repository_url,
        local_repository=local_repository,
    )
    parsed_snapshot = parse_upstream_snapshot(
        snapshot=source_snapshot,
        snapshots_root=run_directory / "input" / "source-snapshots",
    )
    parsed_snapshot_path = run_directory / "parsed" / "source-snapshot.json"
    _write_contract(parsed_snapshot_path, parsed_snapshot)

    change_set = detect_project_changes(
        current=parsed_snapshot,
        baseline=_load_baseline(baseline_path),
    )
    change_set_path = run_directory / "change-events" / "change-set.json"
    _write_contract(change_set_path, change_set)

    jobs = create_analysis_jobs(
        run_id=run_id,
        run_directory=run_directory,
        taxonomy_version=taxonomy_version,
        change_set=change_set,
        parsed_snapshot=parsed_snapshot,
    )
    for job in jobs:
        job_directory = run_directory / "jobs" / "pending" / job.job_id
        _write_contract(job_directory / "analysis-job.json", job)
        (job_directory / "output").mkdir(parents=True, exist_ok=True)

    quality_path = run_directory / "quality" / "parse-issues.json"
    quality_path.write_text(
        json.dumps(
            [issue.model_dump(mode="json") for issue in parsed_snapshot.issues],
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    summary = PreparedRunSummary(
        run_id=run_id,
        source_snapshot_id=source_snapshot.snapshot_id,
        source_revision=source_snapshot.revision,
        detected_project_entry_count=parsed_snapshot.detected_project_entry_count,
        record_count=len(parsed_snapshot.records),
        unique_project_count=len({record.project_id for record in parsed_snapshot.records}),
        parse_coverage=(
            len(parsed_snapshot.records) / parsed_snapshot.detected_project_entry_count
            if parsed_snapshot.detected_project_entry_count
            else 1
        ),
        issue_count=len(parsed_snapshot.issues),
        error_count=sum(
            issue.severity is IssueSeverity.ERROR for issue in parsed_snapshot.issues
        ),
        change_count=len(change_set.changes),
        analysis_job_count=len(jobs),
        parsed_snapshot_path=parsed_snapshot_path.as_posix(),
        change_set_path=change_set_path.as_posix(),
    )
    summary_path = run_directory / "prepared-summary.json"
    _write_contract(summary_path, summary)

    state_path = run_directory / "run-state.json"
    run_state = DailyRunState.model_validate_json(state_path.read_text(encoding="utf-8"))
    if run_state.phase is DailyPhase.CREATED:
        run_state.transition(
            DailyPhase.PREPARED,
            (
                f"Captured {summary.record_count} source records, "
                f"{summary.issue_count} parse issues, and "
                f"{summary.analysis_job_count} analysis jobs."
            ),
        )
    run_state.job_counts["pending"] = len(jobs)
    _write_contract(state_path, run_state)
    return summary_path

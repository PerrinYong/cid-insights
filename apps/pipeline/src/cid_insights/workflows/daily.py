from __future__ import annotations

import json
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path

from pydantic import Field

from cid_insights.contracts.base import ContractModel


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
        "change-events",
        "jobs/pending",
        "jobs/completed",
        "jobs/failed",
        "review-queue",
        "validated",
        "metrics",
        "serving",
        "logs",
    ):
        (run_directory / relative_directory).mkdir(parents=True, exist_ok=True)

    initial_state = DailyRunState(run_id=run_id)
    state_path = run_directory / "run-state.json"
    state_path.write_text(
        json.dumps(initial_state.model_dump(mode="json"), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return run_directory

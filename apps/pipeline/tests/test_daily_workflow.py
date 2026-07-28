from pathlib import Path

import pytest
from cid_insights.workflows.daily import (
    DailyPhase,
    DailyRunState,
    create_daily_run_workspace,
)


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

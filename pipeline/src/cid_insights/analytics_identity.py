from __future__ import annotations

from datetime import date


def analytics_submission_run_id(
    *,
    data_version: str,
    research_run_id: str | None,
    run_type: str,
    period_start: date,
    period_end: date,
) -> str:
    """Return the stable submission identifier for one analytics scope."""

    if run_type == "current":
        return research_run_id or f"analytics-{data_version}"
    return (
        f"analytics-{run_type}-{period_start.isoformat()}-{period_end.isoformat()}-{data_version}"
    )

from datetime import date, timedelta

from cid_insights.contracts.review import TrendGuardrails
from cid_insights.contracts.source import SourceRecord
from cid_insights.workflows.backfill_selection import (
    BackfillCandidate,
    select_backfill_candidates,
)


def _candidate(index: int, collected_on: date) -> BackfillCandidate:
    suffix = f"{index:016x}"
    record = SourceRecord(
        source_record_id=f"record-{suffix}",
        source_snapshot_id="source-aaaaaaaaaaaaaaaa",
        source_revision="a" * 40,
        source_id="consumer",
        source_path="README.md",
        source_board="general",
        archived_source=False,
        line_start=index + 1,
        line_end=index + 1,
        collected_on=collected_on,
        developer_id=f"developer-{suffix}",
        developer_name=f"Developer {index}",
        developer_links=[],
        project_id=f"project-{suffix}",
        project_name=f"Project {index}",
        project_url=f"https://example.com/{index}",
        canonical_project_url=f"https://example.com/{index}",
        project_status="active",
        project_description=f"Project {index}",
        more_information_urls=[],
        raw_markdown=f"* Project {index}",
    )
    return BackfillCandidate(record=record, first_collected_on=collected_on)


def test_trend_balanced_selection_spreads_work_across_undercovered_time_segments() -> None:
    latest_collection_date = date(2026, 6, 29)
    period_start = latest_collection_date - timedelta(days=179)
    all_projects = [
        _candidate(segment * 10 + index, period_start + timedelta(days=segment * 30 + index))
        for segment in range(6)
        for index in range(5)
    ]
    analyzed_project_ids = {
        candidate.record.project_id
        for candidate in all_projects
        if candidate.first_collected_on >= period_start + timedelta(days=150)
    }
    eligible_candidates = [
        candidate
        for candidate in all_projects
        if candidate.record.project_id not in analyzed_project_ids
    ]

    selected = select_backfill_candidates(
        eligible_candidates=eligible_candidates,
        all_projects=all_projects,
        analyzed_project_ids=analyzed_project_ids,
        queued_project_ids=set(),
        selection_strategy="trend_balanced",
        guardrails=TrendGuardrails(
            minimum_projects_per_cell=2,
            minimum_periods_for_line_chart=8,
            default_recent_window_days=90,
            default_comparison_window_days=90,
            minimum_analysis_coverage_per_period=0.1,
            balance_segment_days=30,
        ),
        limit=6,
    )

    selected_segments = {
        (candidate.first_collected_on - period_start).days // 30
        for candidate in selected
        if candidate.first_collected_on is not None
    }
    assert len(selected) == 6
    assert selected_segments == {0, 1, 2, 3, 4}
    assert len({candidate.record.developer_id for candidate in selected}) == 6


def test_trend_balanced_selection_falls_back_to_stable_sample_outside_trend_windows() -> None:
    candidates = [_candidate(index, date(2020, 1, index + 1)) for index in range(3)]
    current_project = _candidate(100, date(2026, 6, 29))

    selected = select_backfill_candidates(
        eligible_candidates=candidates,
        all_projects=[*candidates, current_project],
        analyzed_project_ids={current_project.record.project_id},
        queued_project_ids=set(),
        selection_strategy="trend_balanced",
        guardrails=TrendGuardrails(
            minimum_projects_per_cell=5,
            minimum_periods_for_line_chart=8,
            default_recent_window_days=1,
            default_comparison_window_days=1,
            minimum_analysis_coverage_per_period=0.1,
            balance_segment_days=1,
        ),
        limit=3,
    )

    assert [candidate.record.project_id for candidate in selected] == sorted(
        candidate.record.project_id for candidate in candidates
    )

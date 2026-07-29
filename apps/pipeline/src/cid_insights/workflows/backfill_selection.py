from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from math import ceil
from typing import Literal

from cid_insights.contracts.review import TrendGuardrails
from cid_insights.contracts.source import SourceRecord
from cid_insights.trend_windows import TrendPeriod, build_trend_periods

BackfillSelectionStrategy = Literal["recent_first", "stable_sample", "trend_balanced"]


@dataclass(frozen=True)
class BackfillCandidate:
    record: SourceRecord
    first_collected_on: date | None


def _stable_candidates(
    candidates: list[BackfillCandidate],
    *,
    limit: int,
    selected_developer_ids: set[str] | None = None,
) -> list[BackfillCandidate]:
    stable_candidates = sorted(candidates, key=lambda candidate: candidate.record.project_id)
    selected: list[BackfillCandidate] = []
    selected_project_ids: set[str] = set()
    developer_ids = set(selected_developer_ids or ())
    for candidate in stable_candidates:
        record = candidate.record
        developer_id = record.developer_id or f"unknown:{record.project_id}"
        if developer_id in developer_ids:
            continue
        selected.append(candidate)
        selected_project_ids.add(record.project_id)
        developer_ids.add(developer_id)
        if len(selected) == limit:
            return selected
    selected.extend(
        candidate
        for candidate in stable_candidates
        if candidate.record.project_id not in selected_project_ids
    )
    return selected[:limit]


def _segment_for_date(
    collected_on: date | None,
    segments: list[TrendPeriod],
) -> TrendPeriod | None:
    if collected_on is None:
        return None
    return next(
        (
            segment
            for segment in segments
            if segment.start <= collected_on <= segment.end
        ),
        None,
    )


def select_backfill_candidates(
    *,
    eligible_candidates: list[BackfillCandidate],
    all_projects: list[BackfillCandidate],
    analyzed_project_ids: set[str],
    queued_project_ids: set[str],
    selection_strategy: BackfillSelectionStrategy,
    guardrails: TrendGuardrails,
    limit: int,
) -> list[BackfillCandidate]:
    if selection_strategy == "recent_first":
        return sorted(
            eligible_candidates,
            key=lambda candidate: (
                candidate.first_collected_on or date.min,
                candidate.record.project_id,
            ),
            reverse=True,
        )[:limit]
    if selection_strategy == "stable_sample":
        return _stable_candidates(eligible_candidates, limit=limit)

    collection_dates = [
        candidate.first_collected_on
        for candidate in all_projects
        if candidate.first_collected_on is not None
    ]
    if not collection_dates:
        return _stable_candidates(eligible_candidates, limit=limit)

    _, segments = build_trend_periods(
        latest_collection_date=max(collection_dates),
        guardrails=guardrails,
    )
    segment_candidates: dict[TrendPeriod, list[BackfillCandidate]] = {
        segment: [] for segment in segments
    }
    total_counts = {segment: 0 for segment in segments}
    occupied_counts = {segment: 0 for segment in segments}
    window_total_counts = {"recent": 0, "comparison": 0}
    window_occupied_counts = {"recent": 0, "comparison": 0}

    for candidate in all_projects:
        segment = _segment_for_date(candidate.first_collected_on, segments)
        if segment is None:
            continue
        project_id = candidate.record.project_id
        total_counts[segment] += 1
        window_total_counts[segment.window] += 1
        if project_id in analyzed_project_ids or project_id in queued_project_ids:
            occupied_counts[segment] += 1
            window_occupied_counts[segment.window] += 1

    for candidate in sorted(
        eligible_candidates,
        key=lambda item: item.record.project_id,
    ):
        segment = _segment_for_date(candidate.first_collected_on, segments)
        if segment is not None:
            segment_candidates[segment].append(candidate)

    minimum_coverage = guardrails.minimum_analysis_coverage_per_period
    segment_targets = {
        segment: ceil(total_counts[segment] * minimum_coverage)
        for segment in segments
    }
    minimum_projects_per_window = guardrails.minimum_projects_per_cell * 2
    window_targets = {
        window: min(
            window_total_counts[window],
            max(
                minimum_projects_per_window,
                ceil(window_total_counts[window] * minimum_coverage),
            ),
        )
        for window in ("recent", "comparison")
    }

    selected: list[BackfillCandidate] = []
    selected_project_ids: set[str] = set()
    selected_developer_ids: set[str] = set()
    while len(selected) < limit:
        eligible_segments = [
            segment
            for segment in segments
            if segment_candidates[segment]
            and (
                occupied_counts[segment] < segment_targets[segment]
                or window_occupied_counts[segment.window] < window_targets[segment.window]
            )
        ]
        if not eligible_segments:
            break
        segment = min(
            eligible_segments,
            key=lambda item: (
                0 if occupied_counts[item] < segment_targets[item] else 1,
                (
                    occupied_counts[item] / segment_targets[item]
                    if segment_targets[item]
                    else 1
                ),
                (
                    window_occupied_counts[item.window] / window_targets[item.window]
                    if window_targets[item.window]
                    else 1
                ),
                item.start,
            ),
        )
        candidates = segment_candidates[segment]
        candidate_index = next(
            (
                index
                for index, candidate in enumerate(candidates)
                if (
                    candidate.record.developer_id
                    or f"unknown:{candidate.record.project_id}"
                )
                not in selected_developer_ids
            ),
            0,
        )
        candidate = candidates.pop(candidate_index)
        selected.append(candidate)
        selected_project_ids.add(candidate.record.project_id)
        selected_developer_ids.add(
            candidate.record.developer_id or f"unknown:{candidate.record.project_id}"
        )
        occupied_counts[segment] += 1
        window_occupied_counts[segment.window] += 1

    if len(selected) < limit:
        remaining_candidates = [
            candidate
            for candidate in eligible_candidates
            if candidate.record.project_id not in selected_project_ids
        ]
        selected.extend(
            _stable_candidates(
                remaining_candidates,
                limit=limit - len(selected),
                selected_developer_ids=selected_developer_ids,
            )
        )
    return selected[:limit]

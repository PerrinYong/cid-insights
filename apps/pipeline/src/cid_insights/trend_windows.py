from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Literal

from cid_insights.contracts.review import TrendGuardrails


@dataclass(frozen=True)
class TrendPeriod:
    window: Literal["recent", "comparison"]
    start: date
    end: date


def build_trend_periods(
    *,
    latest_collection_date: date,
    guardrails: TrendGuardrails,
) -> tuple[list[TrendPeriod], list[TrendPeriod]]:
    recent_end = latest_collection_date
    recent_start = recent_end - timedelta(days=guardrails.default_recent_window_days - 1)
    comparison_end = recent_start - timedelta(days=1)
    comparison_start = comparison_end - timedelta(
        days=guardrails.default_comparison_window_days - 1
    )
    windows = [
        TrendPeriod(window="recent", start=recent_start, end=recent_end),
        TrendPeriod(window="comparison", start=comparison_start, end=comparison_end),
    ]
    segments: list[TrendPeriod] = []
    for window in windows:
        segment_start = window.start
        while segment_start <= window.end:
            segment_end = min(
                window.end,
                segment_start + timedelta(days=guardrails.balance_segment_days - 1),
            )
            segments.append(
                TrendPeriod(
                    window=window.window,
                    start=segment_start,
                    end=segment_end,
                )
            )
            segment_start = segment_end + timedelta(days=1)
    return windows, segments

from datetime import date, datetime, timezone

import pytest
from cid_insights.research_analytics.statistics import (
    benjamini_hochberg,
    fit_binomial_gee,
    proportion_difference,
    theil_sen,
    wilson_interval,
)
from cid_insights.research_analytics.time_semantics import build_periods


def test_wilson_interval_matches_known_binomial_result() -> None:
    interval = wilson_interval(5, 10, 0.95)

    assert interval.method == "wilson"
    assert interval.low == pytest.approx(0.236593, abs=1e-6)
    assert interval.high == pytest.approx(0.763407, abs=1e-6)


def test_newcombe_difference_contains_observed_effect() -> None:
    interval, p_value = proportion_difference(
        recent_count=30,
        recent_denominator=50,
        baseline_count=15,
        baseline_denominator=50,
        confidence_level=0.95,
    )

    assert interval.low is not None and interval.high is not None
    assert interval.low < 0.3 < interval.high
    assert p_value is not None and p_value < 0.01


def test_difference_handles_identical_zero_groups_without_nan() -> None:
    interval, p_value = proportion_difference(
        recent_count=0,
        recent_denominator=20,
        baseline_count=0,
        baseline_denominator=20,
        confidence_level=0.95,
    )

    assert interval.low is not None and interval.high is not None
    assert p_value is None


def test_benjamini_hochberg_preserves_missing_values_and_controls_order() -> None:
    adjusted = benjamini_hochberg([0.001, 0.02, None, 0.2], 0.05)

    assert adjusted[2] is None
    assert adjusted[0] == pytest.approx(0.003)
    assert adjusted[0] <= adjusted[1] <= adjusted[3]


def test_theil_sen_is_robust_to_single_outlier() -> None:
    slope, low, high = theil_sen([0, 1, 2, 3, 100], 0.95)

    assert slope == pytest.approx(1.0)
    assert low <= slope <= high


def test_clustered_binomial_model_detects_clear_increase() -> None:
    outcomes: list[int] = []
    time_indices: list[float] = []
    groups: list[str] = []
    boards: list[str] = []
    for period in range(12):
        for developer in range(20):
            outcomes.append(int(developer < period + 4))
            time_indices.append(float(period))
            groups.append(f"developer-{developer}")
            boards.append("consumer" if developer % 2 else "programmer")

    coefficient, standard_error, p_value = fit_binomial_gee(
        outcomes=outcomes,
        time_indices=time_indices,
        developer_groups=groups,
        source_boards=boards,
    )

    assert coefficient is not None and coefficient > 0
    assert standard_error is not None and standard_error > 0
    assert p_value is not None and p_value < 0.01


def test_periods_use_iso_weeks_calendar_months_and_mark_open_period_partial() -> None:
    generated_at = datetime(2026, 4, 15, 12, tzinfo=timezone.utc)
    dates = [date(2026, 3, 30), date(2026, 4, 14)]

    weeks = build_periods(dates=dates, generated_at=generated_at, grain="iso_week")
    months = build_periods(dates=dates, generated_at=generated_at, grain="calendar_month")

    assert weeks[0].period_id == "2026-W14"
    assert weeks[-1].status == "partial"
    assert months[0].period_id == "2026-03"
    assert months[-1].status == "partial"
    assert months[-1].observed_days < months[-1].total_days

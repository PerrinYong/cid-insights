from __future__ import annotations

import math
import warnings
from collections.abc import Sequence

import numpy as np
import statsmodels.api as sm
from scipy.stats import theilslopes
from statsmodels.genmod.cov_struct import Independence
from statsmodels.stats.multitest import multipletests
from statsmodels.stats.proportion import (
    confint_proportions_2indep,
    proportion_confint,
    test_proportions_2indep,
)

from cid_insights.contracts.research_analytics import TrendDirection, Uncertainty


def wilson_interval(count: int, denominator: int, confidence_level: float) -> Uncertainty:
    if denominator == 0:
        return Uncertainty(method="wilson", confidence_level=confidence_level, low=0.0, high=0.0)
    alpha = 1 - confidence_level
    low, high = proportion_confint(count, denominator, alpha=alpha, method="wilson")
    return Uncertainty(
        method="wilson",
        confidence_level=confidence_level,
        low=float(low),
        high=float(high),
    )


def proportion_difference(
    *,
    recent_count: int,
    recent_denominator: int,
    baseline_count: int,
    baseline_denominator: int,
    confidence_level: float,
) -> tuple[Uncertainty, float | None]:
    if recent_denominator == 0 or baseline_denominator == 0:
        return (
            Uncertainty(
                method="newcombe",
                confidence_level=confidence_level,
                low=None,
                high=None,
            ),
            None,
        )
    alpha = 1 - confidence_level
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        low, high = confint_proportions_2indep(
            recent_count,
            recent_denominator,
            baseline_count,
            baseline_denominator,
            method="newcomb",
            compare="diff",
            alpha=alpha,
        )
        result = test_proportions_2indep(
            recent_count,
            recent_denominator,
            baseline_count,
            baseline_denominator,
            method="score",
            compare="diff",
        )
    bounds = (
        (float(low), float(high))
        if math.isfinite(float(low)) and math.isfinite(float(high))
        else (None, None)
    )
    p_value = float(result.pvalue)
    if not math.isfinite(p_value):
        p_value = None
    return (
        Uncertainty(
            method="newcombe",
            confidence_level=confidence_level,
            low=bounds[0],
            high=bounds[1],
        ),
        p_value,
    )


def benjamini_hochberg(values: Sequence[float | None], alpha: float) -> list[float | None]:
    positions = [index for index, value in enumerate(values) if value is not None]
    if not positions:
        return [None for _ in values]
    p_values = [float(values[index]) for index in positions]
    _, adjusted, _, _ = multipletests(p_values, alpha=alpha, method="fdr_bh")
    result: list[float | None] = [None for _ in values]
    for index, q_value in zip(positions, adjusted, strict=True):
        result[index] = float(q_value)
    return result


def direction(value: float | None, *, tolerance: float = 1e-12) -> TrendDirection:
    if value is None or not math.isfinite(value):
        return "indeterminate"
    if value > tolerance:
        return "increasing"
    if value < -tolerance:
        return "decreasing"
    return "stable"


def theil_sen(
    values: Sequence[float],
    confidence_level: float,
    *,
    time_values: Sequence[float] | None = None,
) -> tuple[float, float, float]:
    result = theilslopes(
        np.asarray(values, dtype=float),
        x=(np.asarray(time_values, dtype=float) if time_values is not None else None),
        alpha=confidence_level,
    )
    return float(result.slope), float(result.low_slope), float(result.high_slope)


def fit_binomial_gee(
    *,
    outcomes: Sequence[int],
    time_indices: Sequence[float],
    developer_groups: Sequence[str],
    source_boards: Sequence[str] | None = None,
) -> tuple[float | None, float | None, float | None]:
    if len(outcomes) < 10 or len(set(outcomes)) < 2 or len(set(time_indices)) < 3:
        return None, None, None
    columns = [np.ones(len(outcomes), dtype=float), np.asarray(time_indices, dtype=float)]
    if source_boards is not None:
        categories = sorted(set(source_boards))
        for category in categories[1:]:
            columns.append(np.asarray([value == category for value in source_boards], dtype=float))
    exog = np.column_stack(columns)
    group_codes = {value: index for index, value in enumerate(sorted(set(developer_groups)))}
    groups = np.asarray([group_codes[value] for value in developer_groups], dtype=int)
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            result = sm.GEE(
                np.asarray(outcomes, dtype=float),
                exog,
                groups=groups,
                family=sm.families.Binomial(),
                cov_struct=Independence(),
            ).fit(maxiter=25)
        coefficient = float(result.params[1])
        standard_error = float(result.bse[1])
        p_value = float(result.pvalues[1])
        if not all(math.isfinite(value) for value in (coefficient, standard_error, p_value)):
            return None, None, None
        return coefficient, standard_error, p_value
    except (ValueError, np.linalg.LinAlgError):
        return None, None, None

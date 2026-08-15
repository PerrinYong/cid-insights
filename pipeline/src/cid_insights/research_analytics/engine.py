from __future__ import annotations

import hashlib
import json
from collections import defaultdict
from datetime import date
from pathlib import Path

from cid_insights.contracts.research_analytics import (
    AnalyticsRunIdentity,
    ComparisonResult,
    MetricDefinition,
    MetricObservation,
    MetricSeries,
    Period,
    PeriodPopulation,
    ResearchAnalyticsPayload,
    ResearchInsightCandidate,
    ResearchMatrix,
    ResearchMatrixCell,
    RollingWindowObservation,
    TrendModelResult,
)
from cid_insights.contracts.review import TrendGuardrails
from cid_insights.contracts.serving import CanonicalDataset, CanonicalProject
from cid_insights.research_analytics.charts import compile_chart_contracts
from cid_insights.research_analytics.registry import MetricRegistry, load_metric_registry
from cid_insights.research_analytics.statistics import (
    benjamini_hochberg,
    direction,
    fit_binomial_gee,
    proportion_difference,
    theil_sen,
    wilson_interval,
)
from cid_insights.research_analytics.time_semantics import build_periods, temporal_semantics

MATRIX_DEFINITIONS = (
    ("target_user__primary_jtbd", "target_user", "primary_jtbd"),
    ("primary_domain__product_form", "primary_domain", "product_form"),
    ("primary_domain__ai_role", "primary_domain", "ai_role"),
    ("primary_domain__human_need", "primary_domain", "human_need"),
    ("primary_domain__technology", "primary_domain", "technology"),
    ("human_need__technical_domain", "human_need", "technical_domain"),
    ("technical_domain__technical_layer", "technical_domain", "technical_layer"),
    ("technical_domain__technology", "technical_domain", "technology"),
    ("primary_domain__pricing_model", "primary_domain", "pricing_model"),
    ("capability__delivery_mode", "capability", "delivery_mode"),
    ("source_board__primary_domain", "source_board", "primary_domain"),
)

ROLLING_WINDOW_SIZES = {
    "iso_week": (4, 8, 12, 52),
    "calendar_month": (3, 6, 12),
}


def _approved_projects(dataset: CanonicalDataset) -> list[CanonicalProject]:
    return [
        project
        for project in dataset.projects
        if project.analysis_status == "approved" and project.latest_analysis is not None
    ]


def dimension_values(project: CanonicalProject, dimension: str) -> set[str]:
    analysis = project.latest_analysis
    if dimension == "source_board":
        return set(project.source_boards) or {"unknown"}
    if analysis is None:
        return {"unknown"}
    taxonomy = analysis.taxonomy
    product = analysis.product_model
    business = analysis.business_and_technology
    values: set[str]
    if dimension == "primary_domain":
        values = {taxonomy.primary_domain}
    elif dimension == "target_user":
        values = set(taxonomy.user_tags)
    elif dimension == "primary_jtbd":
        values = {taxonomy.primary_jtbd}
    elif dimension == "capability":
        values = set(taxonomy.capability_tags)
    elif dimension == "human_need":
        values = set(taxonomy.human_need_tags)
    elif dimension == "technical_domain":
        values = set(taxonomy.technical_domain_tags)
    elif dimension == "technical_layer":
        values = set(taxonomy.technical_layer_tags)
    elif dimension == "technology":
        values = set(taxonomy.technology_tags)
    elif dimension == "product_form":
        values = set(product.product_forms)
    elif dimension == "ai_role":
        values = {product.ai_role.value}
    elif dimension == "delivery_mode":
        values = set(product.delivery_mode)
    elif dimension == "open_source":
        values = {business.open_source}
    elif dimension == "pricing_model":
        values = set(business.pricing_model)
    elif dimension == "monetization_status":
        values = {
            business.commercial_model.monetization_status
            if business.commercial_model is not None
            else "unknown"
        }
    else:
        raise ValueError(f"unsupported analytical dimension: {dimension}")
    return values or {"unknown"}


def _code_revision(registry_path: Path, guardrails: TrendGuardrails) -> str:
    digest = hashlib.sha256()
    for path in sorted(Path(__file__).parent.glob("*.py")):
        digest.update(path.name.encode())
        digest.update(path.read_bytes())
    digest.update(registry_path.read_bytes())
    digest.update(guardrails.model_dump_json().encode())
    return digest.hexdigest()


def _insight_dataset_version(projects: list[CanonicalProject]) -> str:
    payload = [
        (project.project_id, project.latest_analysis.analysis_id)
        for project in sorted(projects, key=lambda item: item.project_id)
        if project.latest_analysis is not None
    ]
    return hashlib.sha256(json.dumps(payload, separators=(",", ":")).encode()).hexdigest()


def _analytics_run_id(
    *, dataset: CanonicalDataset, registry: MetricRegistry, code_revision: str
) -> str:
    identity = "\n".join(
        (
            dataset.data_version,
            dataset.source_revision,
            dataset.taxonomy_version,
            dataset.quality_policy_version,
            registry.document.registry_version,
            registry.document.statistical_method_version,
            code_revision,
        )
    )
    return f"analytics-{hashlib.sha256(identity.encode()).hexdigest()[:24]}"


def _snapshot_period(projects: list[CanonicalProject]) -> Period:
    dates = [project.first_collected_on for project in projects if project.first_collected_on]
    start = min(dates) if dates else date(1970, 1, 1)
    end = max(dates) if dates else start
    total_days = (end - start).days + 1
    return Period(
        period_id="all-time",
        grain="snapshot",
        start=start,
        end=end,
        status="closed",
        observed_days=total_days,
        total_days=total_days,
    )


def _projects_in_period(projects: list[CanonicalProject], period: Period) -> list[CanonicalProject]:
    return [
        project
        for project in projects
        if project.first_collected_on is not None
        and period.start <= project.first_collected_on <= period.end
    ]


def _period_population(
    *,
    period: Period,
    all_projects: list[CanonicalProject],
    analyzed_projects: list[CanonicalProject],
) -> PeriodPopulation:
    if period.grain == "snapshot":
        period_projects = all_projects
        period_analyzed_projects = analyzed_projects
        prior_developers: set[str] = set()
    else:
        period_projects = _projects_in_period(all_projects, period)
        period_analyzed_projects = _projects_in_period(analyzed_projects, period)
        prior_developers = {
            project.developer_id
            for project in all_projects
            if project.first_collected_on is not None and project.first_collected_on < period.start
        }
    current_developers = {project.developer_id for project in period_projects}
    repeat_developer_count = len(current_developers & prior_developers)
    source_board_project_counts = {
        board: sum(board in project.source_boards for project in period_projects)
        for board in sorted(
            {board for project in period_projects for board in project.source_boards}
        )
    }
    total_project_count = len(period_projects)
    analyzed_project_count = len(period_analyzed_projects)
    developer_count = len(current_developers)
    return PeriodPopulation(
        period=period,
        denominator=analyzed_project_count,
        total_project_count=total_project_count,
        analyzed_project_count=analyzed_project_count,
        analysis_coverage=(
            analyzed_project_count / total_project_count if total_project_count else 0.0
        ),
        developer_count=developer_count,
        repeat_developer_count=repeat_developer_count,
        repeat_developer_share=(
            repeat_developer_count / developer_count if developer_count else 0.0
        ),
        source_board_project_counts=source_board_project_counts,
        project_ids=sorted(project.project_id for project in period_projects),
    )


def _observed_values(projects: list[CanonicalProject], dimension: str) -> set[str]:
    return {value for project in projects for value in dimension_values(project, dimension)}


def _observation(
    *,
    analytics_run_id: str,
    definition: MetricDefinition,
    period: Period,
    projects: list[CanonicalProject],
    project_values: dict[str, set[str]],
) -> MetricObservation:
    assert definition.dimension is not None and definition.dimension_value is not None
    matching = [
        project
        for project in projects
        if definition.dimension_value in project_values[project.project_id]
    ]
    known_count = sum(project_values[project.project_id] != {"unknown"} for project in projects)
    denominator = len(projects)
    unknown_count = denominator - known_count
    known_only_value = len(matching) / known_count if known_count else 0.0
    value = len(matching) / denominator if denominator else 0.0
    observation_id = (
        "observation-"
        + hashlib.sha256(
            f"{analytics_run_id}\n{definition.metric_id}\n{period.period_id}".encode()
        ).hexdigest()[:24]
    )
    return MetricObservation(
        observation_id=observation_id,
        analytics_run_id=analytics_run_id,
        metric_id=definition.metric_id,
        period=period,
        value=value,
        count=len(matching),
        denominator=denominator,
        unknown_count=unknown_count,
        coverage=known_count / denominator if denominator else 0.0,
        known_only_value=known_only_value,
        uncertainty=wilson_interval(len(matching), denominator, definition.confidence_level),
        project_ids=sorted(project.project_id for project in matching),
    )


def _build_measurements(
    *,
    dataset: CanonicalDataset,
    projects: list[CanonicalProject],
    registry: MetricRegistry,
    analytics_run_id: str,
    guardrails: TrendGuardrails,
) -> tuple[
    list[PeriodPopulation],
    list[MetricDefinition],
    list[MetricObservation],
    list[MetricSeries],
]:
    definitions: list[MetricDefinition] = []
    observations: list[MetricObservation] = []
    series: list[MetricSeries] = []
    snapshot = _snapshot_period(dataset.projects)
    dates = [
        project.first_collected_on for project in dataset.projects if project.first_collected_on
    ]
    periods_by_grain = {
        "iso_week": build_periods(dates=dates, generated_at=dataset.generated_at, grain="iso_week"),
        "calendar_month": build_periods(
            dates=dates, generated_at=dataset.generated_at, grain="calendar_month"
        ),
    }
    projects_by_period = {
        grain: {period.period_id: _projects_in_period(projects, period) for period in periods}
        for grain, periods in periods_by_grain.items()
    }
    period_populations = [
        _period_population(
            period=period,
            all_projects=dataset.projects,
            analyzed_projects=projects,
        )
        for period in (
            snapshot,
            *periods_by_grain["iso_week"],
            *periods_by_grain["calendar_month"],
        )
    ]
    for dimension in registry.dimension_definitions:
        project_values = {
            project.project_id: dimension_values(project, dimension) for project in projects
        }
        observed_values = {value for values in project_values.values() for value in values}
        value_support = {
            value: sum(value in values for values in project_values.values())
            for value in observed_values
        }
        for grain, periods in (
            ("snapshot", [snapshot]),
            ("iso_week", periods_by_grain["iso_week"]),
            ("calendar_month", periods_by_grain["calendar_month"]),
        ):
            # The all-time inventory retains the controlled vocabulary, while temporal
            # series only materialize categories that exist in the dataset. A missing
            # category is not evidence of a zero-valued time series.
            values = (
                registry.values_for(dimension, observed_values)
                if grain == "snapshot"
                else sorted(
                    value
                    for value in observed_values
                    if value == "unknown"
                    or value_support[value] >= guardrails.minimum_projects_per_cell * 2
                )
            )
            for value in values:
                definition = registry.metric_definition(
                    dimension=dimension,
                    value=value,
                    grain=grain,
                    taxonomy_version=dataset.taxonomy_version,
                )
                definitions.append(definition)
                metric_observations: list[MetricObservation] = []
                for period in periods:
                    period_projects = (
                        projects
                        if period.grain == "snapshot"
                        else projects_by_period[grain][period.period_id]
                    )
                    metric_observations.append(
                        _observation(
                            analytics_run_id=analytics_run_id,
                            definition=definition,
                            period=period,
                            projects=period_projects,
                            project_values=project_values,
                        )
                    )
                observations.extend(metric_observations)
                if grain != "snapshot":
                    series.append(
                        MetricSeries(
                            series_id=f"series-{grain}-{dimension}-{value}",
                            metric_id=definition.metric_id,
                            grain=grain,
                            observation_ids=[item.observation_id for item in metric_observations],
                        )
                    )
    return period_populations, definitions, observations, series


def _aggregate_observations(observations: list[MetricObservation]) -> tuple[int, int]:
    return sum(item.count for item in observations), sum(item.denominator for item in observations)


def _build_rolling_windows(
    *,
    analytics_run_id: str,
    definitions: list[MetricDefinition],
    observations: list[MetricObservation],
    series: list[MetricSeries],
) -> list[RollingWindowObservation]:
    definitions_by_id = {item.metric_id: item for item in definitions}
    observations_by_id = {item.observation_id: item for item in observations}
    rolling_windows: list[RollingWindowObservation] = []
    for metric_series in series:
        closed = [
            observations_by_id[observation_id]
            for observation_id in metric_series.observation_ids
            if observations_by_id[observation_id].period.status == "closed"
        ]
        for window_size in ROLLING_WINDOW_SIZES[metric_series.grain]:
            if len(closed) < window_size:
                continue
            window = closed[-window_size:]
            count, denominator = _aggregate_observations(window)
            unknown_count = sum(item.unknown_count for item in window)
            definition = definitions_by_id[metric_series.metric_id]
            period_ids = [item.period.period_id for item in window]
            rolling_windows.append(
                RollingWindowObservation(
                    rolling_window_id=(
                        f"rolling-{metric_series.grain}-{definition.dimension}-"
                        f"{definition.dimension_value}-latest{window_size}"
                    ),
                    analytics_run_id=analytics_run_id,
                    metric_id=metric_series.metric_id,
                    grain=metric_series.grain,
                    window_size=window_size,
                    period_ids=period_ids,
                    end_period_id=period_ids[-1],
                    count=count,
                    denominator=denominator,
                    value=count / denominator if denominator else 0.0,
                    unknown_count=unknown_count,
                    coverage=((denominator - unknown_count) / denominator if denominator else 0.0),
                    uncertainty=wilson_interval(
                        count,
                        denominator,
                        definition.confidence_level,
                    ),
                    project_ids=sorted(
                        {
                            project_id
                            for observation in window
                            for project_id in observation.project_ids
                        }
                    ),
                )
            )
    return rolling_windows


def _build_comparisons(
    *,
    analytics_run_id: str,
    definitions: list[MetricDefinition],
    observations: list[MetricObservation],
    series: list[MetricSeries],
    guardrails: TrendGuardrails,
) -> list[ComparisonResult]:
    definitions_by_id = {item.metric_id: item for item in definitions}
    observations_by_id = {item.observation_id: item for item in observations}
    comparisons: list[ComparisonResult] = []
    for metric_series in series:
        closed = [
            observations_by_id[item]
            for item in metric_series.observation_ids
            if observations_by_id[item].period.status == "closed"
        ]
        window = 4 if metric_series.grain == "iso_week" else 3
        if len(closed) < window * 2:
            continue
        baseline = closed[-window * 2 : -window]
        recent = closed[-window:]
        recent_count, recent_denominator = _aggregate_observations(recent)
        baseline_count, baseline_denominator = _aggregate_observations(baseline)
        recent_share = recent_count / recent_denominator if recent_denominator else 0.0
        baseline_share = baseline_count / baseline_denominator if baseline_denominator else 0.0
        share_change = recent_share - baseline_share
        uncertainty, p_value = proportion_difference(
            recent_count=recent_count,
            recent_denominator=recent_denominator,
            baseline_count=baseline_count,
            baseline_denominator=baseline_denominator,
            confidence_level=guardrails.confidence_level,
        )
        recent_coverage = (
            sum(item.coverage * item.denominator for item in recent) / recent_denominator
            if recent_denominator
            else 0.0
        )
        baseline_coverage = (
            sum(item.coverage * item.denominator for item in baseline) / baseline_denominator
            if baseline_denominator
            else 0.0
        )
        definition = definitions_by_id[metric_series.metric_id]
        material = abs(share_change * 100) >= definition.minimum_material_effect_pp
        interval_width_pp = (
            (uncertainty.high - uncertainty.low) * 100
            if uncertainty.low is not None and uncertainty.high is not None
            else None
        )
        precision_met = (
            recent_denominator >= definition.minimum_precision.minimum_denominator
            and baseline_denominator >= definition.minimum_precision.minimum_denominator
            and interval_width_pp is not None
            and interval_width_pp <= definition.minimum_precision.maximum_interval_width_pp
        )
        coverage_met = (
            recent_coverage >= guardrails.formal_analysis_coverage
            and baseline_coverage >= guardrails.formal_analysis_coverage
        )
        comparable = precision_met and coverage_met
        comparison_id = (
            f"comparison-{metric_series.grain}-{definition.dimension}-"
            f"{definition.dimension_value}-latest{window}-previous{window}"
        )
        comparisons.append(
            ComparisonResult(
                comparison_id=comparison_id,
                analytics_run_id=analytics_run_id,
                metric_id=metric_series.metric_id,
                recent_period_ids=[item.period.period_id for item in recent],
                baseline_period_ids=[item.period.period_id for item in baseline],
                recent_count=recent_count,
                baseline_count=baseline_count,
                recent_denominator=recent_denominator,
                baseline_denominator=baseline_denominator,
                recent_share=recent_share,
                baseline_share=baseline_share,
                recent_coverage=recent_coverage,
                baseline_coverage=baseline_coverage,
                absolute_count_change=recent_count - baseline_count,
                share_change_pp=share_change * 100,
                relative_share_change=(
                    share_change / baseline_share if baseline_share > 0 else None
                ),
                difference_uncertainty=uncertainty,
                p_value=p_value,
                precision_met=precision_met,
                coverage_met=coverage_met,
                material_effect=material,
                comparable=comparable,
                limitations=[
                    "比较只使用完整周期。",
                    "时间轴是上游收录日期，不代表项目发布日期。",
                    *(
                        []
                        if comparable
                        else ["区间精度或正式分析覆盖率不足，不形成确认性趋势结论。"]
                    ),
                ],
            )
        )
    q_values = benjamini_hochberg(
        [item.p_value if item.comparable else None for item in comparisons],
        guardrails.false_discovery_rate,
    )
    return [
        item.model_copy(update={"q_value": q_value})
        for item, q_value in zip(comparisons, q_values, strict=True)
    ]


def _period_time_value(project: CanonicalProject, periods: list[Period]) -> float | None:
    value = project.first_collected_on
    if value is None:
        return None
    for period in periods:
        if period.start <= value <= period.end:
            unit_days = 7.0 if period.grain == "iso_week" else 30.4375
            return (value - periods[0].start).days / unit_days
    return None


def _period_axis(periods: list[Period]) -> list[float]:
    if not periods:
        return []
    unit_days = 7.0 if periods[0].grain == "iso_week" else 30.4375
    return [(period.start - periods[0].start).days / unit_days for period in periods]


def _developer_normalized_shares(
    *, projects: list[CanonicalProject], periods: list[Period], dimension: str, value: str
) -> list[float]:
    shares: list[float] = []
    for period in periods:
        grouped: dict[str, list[float]] = defaultdict(list)
        for project in _projects_in_period(projects, period):
            grouped[project.developer_id].append(
                1.0 if value in dimension_values(project, dimension) else 0.0
            )
        shares.append(
            sum(sum(values) / len(values) for values in grouped.values()) / len(grouped)
            if grouped
            else 0.0
        )
    return shares


def _build_trends(
    *,
    analytics_run_id: str,
    projects: list[CanonicalProject],
    definitions: list[MetricDefinition],
    observations: list[MetricObservation],
    series: list[MetricSeries],
    comparisons: list[ComparisonResult],
    guardrails: TrendGuardrails,
) -> list[TrendModelResult]:
    definitions_by_id = {item.metric_id: item for item in definitions}
    observations_by_id = {item.observation_id: item for item in observations}
    comparison_by_metric = {item.metric_id: item for item in comparisons}
    trends: list[TrendModelResult] = []
    for metric_series in series:
        definition = definitions_by_id[metric_series.metric_id]
        if definition.dimension_value == "unknown":
            continue
        period_observations = [
            observations_by_id[item]
            for item in metric_series.observation_ids
            if observations_by_id[item].period.status == "closed"
        ]
        if len(period_observations) < guardrails.minimum_complete_periods:
            continue
        comparison = comparison_by_metric.get(metric_series.metric_id)
        # Confirmatory trend models are only fitted after deterministic screening.
        # Descriptive series and two-period comparisons remain available for all
        # categories, but an immaterial or non-comparable change is not a formal
        # inference candidate and should not consume hundreds of redundant GEE fits.
        if comparison is None or not comparison.comparable or not comparison.material_effect:
            continue
        periods = [item.period for item in period_observations]
        period_axis = _period_axis(periods)
        period_projects = [
            project
            for project in projects
            if (time_value := _period_time_value(project, periods)) is not None and time_value >= 0
        ]
        time_indices = [_period_time_value(project, periods) for project in period_projects]
        outcomes = [
            int(definition.dimension_value in dimension_values(project, definition.dimension or ""))
            for project in period_projects
        ]
        groups = [project.developer_id for project in period_projects]
        source_boards = [
            sorted(project.source_boards)[0] if project.source_boards else "unknown"
            for project in period_projects
        ]
        unadjusted_coefficient, _, unadjusted_p = fit_binomial_gee(
            outcomes=outcomes,
            time_indices=[float(value) for value in time_indices if value is not None],
            developer_groups=groups,
        )
        coefficient, standard_error, p_value = fit_binomial_gee(
            outcomes=outcomes,
            time_indices=[float(value) for value in time_indices if value is not None],
            developer_groups=groups,
            source_boards=source_boards,
        )
        shares = [item.value for item in period_observations]
        robust_slope, robust_low, robust_high = theil_sen(
            shares,
            guardrails.confidence_level,
            time_values=period_axis,
        )
        developer_shares = _developer_normalized_shares(
            projects=projects,
            periods=periods,
            dimension=definition.dimension or "",
            value=definition.dimension_value or "",
        )
        developer_slope, _, _ = theil_sen(
            developer_shares,
            guardrails.confidence_level,
            time_values=period_axis,
        )
        adjusted_direction = direction(coefficient)
        unadjusted_direction = direction(unadjusted_coefficient)
        robust_direction = direction(robust_slope)
        developer_direction = direction(developer_slope)
        sensitivity_conflict = (
            adjusted_direction not in {"indeterminate", "stable"}
            and developer_direction not in {"indeterminate", "stable"}
            and adjusted_direction != developer_direction
        )
        confounding_warning = (
            adjusted_direction not in {"indeterminate", "stable"}
            and unadjusted_direction not in {"indeterminate", "stable"}
            and adjusted_direction != unadjusted_direction
        )
        trends.append(
            TrendModelResult(
                trend_id=f"trend-{metric_series.grain}-{definition.dimension}-{definition.dimension_value}",
                analytics_run_id=analytics_run_id,
                metric_id=metric_series.metric_id,
                comparison_id=comparison.comparison_id,
                grain=metric_series.grain,
                period_ids=[item.period.period_id for item in period_observations],
                direction=adjusted_direction,
                model="binomial_gee",
                coefficient=coefficient,
                standard_error=standard_error,
                p_value=p_value,
                unadjusted_coefficient=unadjusted_coefficient,
                unadjusted_p_value=unadjusted_p,
                source_adjusted_coefficient=coefficient,
                source_adjusted_p_value=p_value,
                robust_slope=robust_slope,
                robust_slope_low=robust_low,
                robust_slope_high=robust_high,
                source_adjusted_direction=adjusted_direction,
                developer_normalized_direction=developer_direction,
                sensitivity_conflict=sensitivity_conflict,
                confounding_warning=confounding_warning,
                evidence_grade="insufficient",
                limitations=[
                    "GEE 按开发者聚类，并以来源板面控制样本构成。",
                    "Theil–Sen 与开发者归一化结果用于敏感性核验。",
                ],
            )
        )
    q_values = benjamini_hochberg(
        [item.p_value for item in trends], guardrails.false_discovery_rate
    )
    graded: list[TrendModelResult] = []
    for item, q_value in zip(trends, q_values, strict=True):
        comparison = comparison_by_metric.get(item.metric_id)
        robust_direction = direction(item.robust_slope)
        consistent = (
            item.direction not in {"indeterminate", "stable"}
            and robust_direction == item.direction
            and item.developer_normalized_direction in {item.direction, "stable"}
            and not item.sensitivity_conflict
            and not item.confounding_warning
        )
        if (
            comparison is not None
            and comparison.comparable
            and comparison.material_effect
            and q_value is not None
            and q_value <= guardrails.false_discovery_rate
            and consistent
        ):
            grade = "strong"
        elif (
            comparison is not None
            and comparison.comparable
            and comparison.material_effect
            and consistent
        ):
            grade = "moderate"
        elif comparison is not None and comparison.material_effect:
            grade = "watch"
        else:
            grade = "insufficient"
        graded.append(item.model_copy(update={"q_value": q_value, "evidence_grade": grade}))
    return graded


def _research_matrices(projects: list[CanonicalProject]) -> list[ResearchMatrix]:
    matrices: list[ResearchMatrix] = []
    overall = len(projects)
    if overall == 0:
        return matrices
    for matrix_id, x_dimension, y_dimension in MATRIX_DEFINITIONS:
        x_projects: dict[str, set[str]] = defaultdict(set)
        y_projects: dict[str, set[str]] = defaultdict(set)
        cells: dict[tuple[str, str], set[str]] = defaultdict(set)
        for project in projects:
            x_values = dimension_values(project, x_dimension)
            y_values = dimension_values(project, y_dimension)
            for x_value in x_values:
                x_projects[x_value].add(project.project_id)
                for y_value in y_values:
                    y_projects[y_value].add(project.project_id)
                    cells[(x_value, y_value)].add(project.project_id)
        matrix_cells = []
        for (x_value, y_value), project_ids in sorted(cells.items()):
            count = len(project_ids)
            row_denominator = len(x_projects[x_value])
            column_denominator = len(y_projects[y_value])
            support = count / overall
            independent_expectation = (row_denominator / overall) * (column_denominator / overall)
            matrix_cells.append(
                ResearchMatrixCell(
                    x_value=x_value,
                    y_value=y_value,
                    count=count,
                    row_denominator=row_denominator,
                    column_denominator=column_denominator,
                    overall_denominator=overall,
                    row_share=count / row_denominator,
                    column_share=count / column_denominator,
                    support=support,
                    lift=support / independent_expectation if independent_expectation else 0.0,
                    project_ids=sorted(project_ids),
                )
            )
        matrices.append(
            ResearchMatrix(
                matrix_id=matrix_id,
                question=f"{x_dimension} 与 {y_dimension} 在当前样本中如何共同出现？",
                x_dimension=x_dimension,
                y_dimension=y_dimension,
                sample_size=overall,
                cells=matrix_cells,
            )
        )
    return matrices


def _representative_projects(
    *, projects: list[CanonicalProject], definition: MetricDefinition, limit: int = 5
) -> list[str]:
    matching = [
        project
        for project in projects
        if definition.dimension_value in dimension_values(project, definition.dimension or "")
    ]
    matching.sort(
        key=lambda project: (
            -(project.latest_analysis.quality.evidence_coverage if project.latest_analysis else 0),
            -(project.first_collected_on or date.min).toordinal(),
            project.project_id,
        )
    )
    selected: list[CanonicalProject] = []
    developers: set[str] = set()
    for project in matching:
        if project.developer_id in developers:
            continue
        selected.append(project)
        developers.add(project.developer_id)
        if len(selected) == limit:
            return [item.project_id for item in selected]
    for project in matching:
        if project not in selected:
            selected.append(project)
        if len(selected) == limit:
            break
    return [item.project_id for item in selected]


def _build_candidates(
    *,
    analytics_run_id: str,
    projects: list[CanonicalProject],
    definitions: list[MetricDefinition],
    comparisons: list[ComparisonResult],
    trends: list[TrendModelResult],
) -> list[ResearchInsightCandidate]:
    definitions_by_id = {item.metric_id: item for item in definitions}
    trends_by_metric = {item.metric_id: item for item in trends}
    candidates = []
    for comparison in comparisons:
        if not comparison.material_effect:
            continue
        trend = trends_by_metric.get(comparison.metric_id)
        grade = trend.evidence_grade if trend is not None else "watch"
        definition = definitions_by_id[comparison.metric_id]
        candidates.append(
            ResearchInsightCandidate(
                insight_id=(
                    "insight-" + hashlib.sha256(comparison.comparison_id.encode()).hexdigest()[:20]
                ),
                analytics_run_id=analytics_run_id,
                metric_id=comparison.metric_id,
                question=(
                    f"{definition.public_name}在近期新增收录样本中的占比是否发生了"
                    f"具有实际意义的变化？"
                ),
                comparison_id=comparison.comparison_id,
                trend_id=trend.trend_id if trend is not None else None,
                direction=("increasing" if comparison.share_change_pp > 0 else "decreasing"),
                evidence_grade=grade,
                representative_project_ids=_representative_projects(
                    projects=projects, definition=definition
                ),
                limitations=comparison.limitations,
            )
        )
    return sorted(
        candidates,
        key=lambda item: (
            {"strong": 0, "moderate": 1, "watch": 2, "insufficient": 3}[item.evidence_grade],
            item.metric_id,
        ),
    )


def build_research_analytics(
    *,
    dataset: CanonicalDataset,
    guardrails: TrendGuardrails,
    registry_path: Path | None = None,
    known_limitations: list[str],
) -> ResearchAnalyticsPayload:
    resolved_registry_path = registry_path or (
        Path(__file__).resolve().parents[4] / "config/analytics/metrics.json"
    )
    registry = load_metric_registry(
        resolved_registry_path, taxonomy_version=dataset.taxonomy_version
    )
    projects = _approved_projects(dataset)
    code_revision = _code_revision(resolved_registry_path, guardrails)
    analytics_run_id = _analytics_run_id(
        dataset=dataset, registry=registry, code_revision=code_revision
    )
    period_populations, definitions, observations, series = _build_measurements(
        dataset=dataset,
        projects=projects,
        registry=registry,
        analytics_run_id=analytics_run_id,
        guardrails=guardrails,
    )
    comparisons = _build_comparisons(
        analytics_run_id=analytics_run_id,
        definitions=definitions,
        observations=observations,
        series=series,
        guardrails=guardrails,
    )
    rolling_windows = _build_rolling_windows(
        analytics_run_id=analytics_run_id,
        definitions=definitions,
        observations=observations,
        series=series,
    )
    trends = _build_trends(
        analytics_run_id=analytics_run_id,
        projects=projects,
        definitions=definitions,
        observations=observations,
        series=series,
        comparisons=comparisons,
        guardrails=guardrails,
    )
    matrices = _research_matrices(projects)
    candidates = _build_candidates(
        analytics_run_id=analytics_run_id,
        projects=projects,
        definitions=definitions,
        comparisons=comparisons,
        trends=trends,
    )
    chart_datasets, chart_specs = compile_chart_contracts(
        analytics_run_id=analytics_run_id,
        generated_at=dataset.generated_at,
        definitions=definitions,
        observations=observations,
        period_populations=period_populations,
        comparisons=comparisons,
        candidates=candidates,
        matrices=matrices,
    )
    retained_observations = [
        item for item in observations if item.period.grain == "snapshot" or item.count > 0
    ]
    retained_observation_ids = {item.observation_id for item in retained_observations}
    retained_series = [
        item.model_copy(
            update={
                "observation_ids": [
                    observation_id
                    for observation_id in item.observation_ids
                    if observation_id in retained_observation_ids
                ]
            }
        )
        for item in series
    ]
    return ResearchAnalyticsPayload(
        run=AnalyticsRunIdentity(
            analytics_run_id=analytics_run_id,
            run_type="snapshot",
            source_revision=dataset.source_revision,
            project_dataset_version=dataset.data_version,
            insight_dataset_version=_insight_dataset_version(projects),
            taxonomy_version=dataset.taxonomy_version,
            metric_registry_version=registry.document.registry_version,
            statistical_method_version=registry.document.statistical_method_version,
            quality_policy_version=dataset.quality_policy_version,
            code_revision=code_revision,
            generated_at=dataset.generated_at,
        ),
        temporal_semantics=temporal_semantics(),
        period_populations=sorted(
            period_populations,
            key=lambda item: (item.period.start, item.period.grain),
        ),
        metric_definitions=definitions,
        observations=retained_observations,
        series=retained_series,
        rolling_windows=rolling_windows,
        comparisons=comparisons,
        trends=trends,
        matrices=matrices,
        insight_candidates=candidates,
        chart_datasets=chart_datasets,
        chart_specs=chart_specs,
        known_limitations=[
            *known_limitations,
            "时间趋势反映上游新增收录样本构成，不代表完整市场或项目创建率。",
            "未经外部证据包支持，不把社会或市场原因表述为已验证事实。",
        ],
    )

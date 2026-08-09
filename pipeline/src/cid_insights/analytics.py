from __future__ import annotations

import hashlib
from collections import Counter, defaultdict
from collections.abc import Callable
from datetime import date
from pathlib import Path

from cid_insights.contracts.metrics import (
    AnalyticsGuardrails,
    AnalyticsMeta,
    AnalyticsPayload,
    AssociationRule,
    CrossTabCell,
    CrossTabulation,
    InsightCandidate,
    InsightPeriodMetrics,
    SimilarProject,
    TrendCoverageSegment,
    TrendWindowCoverage,
)
from cid_insights.contracts.review import TrendGuardrails
from cid_insights.contracts.serving import CanonicalDataset, CanonicalProject
from cid_insights.research_analytics import build_research_analytics
from cid_insights.trend_windows import build_trend_periods

DimensionValues = Callable[[CanonicalProject], set[str]]


def _analysis_values(project: CanonicalProject, attribute: str) -> set[str]:
    analysis = project.latest_analysis
    if analysis is None:
        return set()
    value = getattr(analysis.taxonomy, attribute)
    return {value} if isinstance(value, str) else set(value)


def _product_values(project: CanonicalProject, attribute: str) -> set[str]:
    analysis = project.latest_analysis
    if analysis is None:
        return set()
    value = getattr(analysis.product_model, attribute)
    if hasattr(value, "value"):
        return {value.value}
    return set(value)


def _business_values(project: CanonicalProject, attribute: str) -> set[str]:
    analysis = project.latest_analysis
    if analysis is None:
        return set()
    business = analysis.business_and_technology
    if attribute == "open_source":
        return set() if business.open_source == "unknown" else {business.open_source}
    if attribute == "pricing_model":
        return set(business.pricing_model)
    if attribute == "monetization_status":
        commercial_model = business.commercial_model
        if commercial_model is None or commercial_model.monetization_status == "unknown":
            return set()
        return {commercial_model.monetization_status}
    raise ValueError(f"unsupported business dimension: {attribute}")


DIMENSIONS: dict[str, DimensionValues] = {
    "source_board": lambda project: set(project.source_boards),
    "primary_domain": lambda project: _analysis_values(project, "primary_domain"),
    "target_user": lambda project: _analysis_values(project, "user_tags"),
    "primary_jtbd": lambda project: _analysis_values(project, "primary_jtbd"),
    "capability": lambda project: _analysis_values(project, "capability_tags"),
    "human_need": lambda project: _analysis_values(project, "human_need_tags"),
    "technical_domain": lambda project: _analysis_values(project, "technical_domain_tags"),
    "technical_layer": lambda project: _analysis_values(project, "technical_layer_tags"),
    "technology": lambda project: _analysis_values(project, "technology_tags"),
    "product_form": lambda project: _product_values(project, "product_forms"),
    "ai_role": lambda project: _product_values(project, "ai_role"),
    "delivery_mode": lambda project: _product_values(project, "delivery_mode"),
    "open_source": lambda project: _business_values(project, "open_source"),
    "pricing_model": lambda project: _business_values(project, "pricing_model"),
    "monetization_status": lambda project: _business_values(project, "monetization_status"),
}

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
    (
        "primary_domain__monetization_status",
        "primary_domain",
        "monetization_status",
    ),
    ("capability__delivery_mode", "capability", "delivery_mode"),
    ("source_board__primary_domain", "source_board", "primary_domain"),
)

INSIGHT_DIMENSIONS = (
    "primary_domain",
    "ai_role",
    "product_form",
    "delivery_mode",
    "human_need",
    "technical_domain",
    "technical_layer",
    "technology",
    "open_source",
    "pricing_model",
    "monetization_status",
)


def _analyzed_projects(dataset: CanonicalDataset) -> list[CanonicalProject]:
    return [
        project
        for project in dataset.projects
        if project.analysis_status == "approved" and project.latest_analysis is not None
    ]


def _cross_tabulation(
    *,
    projects: list[CanonicalProject],
    matrix_id: str,
    x_dimension: str,
    y_dimension: str,
    minimum_projects_per_cell: int,
) -> CrossTabulation:
    x_projects: dict[str, set[str]] = defaultdict(set)
    cell_projects: dict[tuple[str, str], set[str]] = defaultdict(set)
    for project in projects:
        x_values = DIMENSIONS[x_dimension](project)
        y_values = DIMENSIONS[y_dimension](project)
        for x_value in x_values:
            x_projects[x_value].add(project.project_id)
            for y_value in y_values:
                cell_projects[(x_value, y_value)].add(project.project_id)

    cells = [
        CrossTabCell(
            x_value=x_value,
            y_value=y_value,
            count=len(project_ids),
            share_of_x=len(project_ids) / len(x_projects[x_value]),
            eligible_for_insight=len(project_ids) >= minimum_projects_per_cell,
            project_ids=sorted(project_ids),
        )
        for (x_value, y_value), project_ids in sorted(cell_projects.items())
    ]
    eligible_cell_count = sum(cell.eligible_for_insight for cell in cells)
    return CrossTabulation(
        matrix_id=matrix_id,
        x_dimension=x_dimension,
        y_dimension=y_dimension,
        sample_size=len(projects),
        eligible_cell_count=eligible_cell_count,
        suppressed_cell_count=len(cells) - eligible_cell_count,
        cells=cells,
    )


def _association_rules(
    *,
    projects: list[CanonicalProject],
    matrices: list[CrossTabulation],
    minimum_projects_per_cell: int,
) -> list[AssociationRule]:
    project_count = len(projects)
    if not project_count:
        return []
    dimension_counts = {
        dimension: Counter(
            value for project in projects for value in DIMENSIONS[dimension](project)
        )
        for dimension in {matrix.x_dimension for matrix in matrices}
        | {matrix.y_dimension for matrix in matrices}
    }
    rules: list[AssociationRule] = []
    for matrix in matrices:
        for cell in matrix.cells:
            if cell.count < minimum_projects_per_cell:
                continue
            support = cell.count / project_count
            for (
                antecedent_dimension,
                antecedent_value,
                consequent_dimension,
                consequent_value,
            ) in (
                (
                    matrix.x_dimension,
                    cell.x_value,
                    matrix.y_dimension,
                    cell.y_value,
                ),
                (
                    matrix.y_dimension,
                    cell.y_value,
                    matrix.x_dimension,
                    cell.x_value,
                ),
            ):
                antecedent_count = dimension_counts[antecedent_dimension][antecedent_value]
                consequent_share = (
                    dimension_counts[consequent_dimension][consequent_value] / project_count
                )
                confidence = cell.count / antecedent_count
                lift = confidence / consequent_share if consequent_share else 0
                rules.append(
                    AssociationRule(
                        antecedent_dimension=antecedent_dimension,
                        antecedent_value=antecedent_value,
                        consequent_dimension=consequent_dimension,
                        consequent_value=consequent_value,
                        support_count=cell.count,
                        support=support,
                        confidence=confidence,
                        lift=lift,
                        project_ids=cell.project_ids,
                    )
                )
    return sorted(
        rules,
        key=lambda rule: (
            -rule.lift,
            -rule.support_count,
            rule.antecedent_dimension,
            rule.antecedent_value,
            rule.consequent_dimension,
            rule.consequent_value,
        ),
    )


def _jaccard(left: set[str], right: set[str]) -> float:
    union = left | right
    return len(left & right) / len(union) if union else 0


def _project_similarity(
    left: CanonicalProject,
    right: CanonicalProject,
) -> tuple[float, list[str]]:
    left_analysis = left.latest_analysis
    right_analysis = right.latest_analysis
    if left_analysis is None or right_analysis is None:
        return 0, []

    same_jtbd = left_analysis.taxonomy.primary_jtbd == right_analysis.taxonomy.primary_jtbd
    same_domain = left_analysis.taxonomy.primary_domain == right_analysis.taxonomy.primary_domain
    components = (
        (
            0.25,
            1.0 if same_jtbd else 0.0,
            (f"共同任务：{left_analysis.taxonomy.primary_jtbd}" if same_jtbd else None),
        ),
        (
            0.15,
            _jaccard(
                set(left_analysis.taxonomy.user_tags),
                set(right_analysis.taxonomy.user_tags),
            ),
            "目标用户重合",
        ),
        (
            0.15,
            _jaccard(
                set(left_analysis.taxonomy.capability_tags),
                set(right_analysis.taxonomy.capability_tags),
            ),
            "核心能力重合",
        ),
        (
            0.10,
            _jaccard(
                set(left_analysis.product_model.product_forms),
                set(right_analysis.product_model.product_forms),
            ),
            "产品形态重合",
        ),
        (
            0.10,
            1.0 if same_domain else 0.0,
            (f"共同领域：{left_analysis.taxonomy.primary_domain}" if same_domain else None),
        ),
        (
            0.10,
            _jaccard(
                set(left_analysis.taxonomy.human_need_tags),
                set(right_analysis.taxonomy.human_need_tags),
            ),
            "人类需要重合",
        ),
        (
            0.05,
            _jaccard(
                set(left_analysis.taxonomy.technical_domain_tags),
                set(right_analysis.taxonomy.technical_domain_tags),
            ),
            "技术范畴重合",
        ),
        (
            0.05,
            _jaccard(
                set(left_analysis.taxonomy.technical_layer_tags),
                set(right_analysis.taxonomy.technical_layer_tags),
            ),
            "技术层级重合",
        ),
        (
            0.05,
            _jaccard(
                set(left_analysis.taxonomy.technology_tags),
                set(right_analysis.taxonomy.technology_tags),
            ),
            "技术标签重合",
        ),
    )
    score = sum(weight * component for weight, component, _ in components)
    shared_signals = [
        label for _, component, label in components if component > 0 and label is not None
    ]
    return score, shared_signals


def _similar_projects(
    projects: list[CanonicalProject],
    *,
    minimum_score: float = 0.25,
    limit_per_project: int = 5,
) -> list[SimilarProject]:
    candidates: dict[str, list[SimilarProject]] = defaultdict(list)
    for index, left in enumerate(projects):
        for right in projects[index + 1 :]:
            score, shared_signals = _project_similarity(left, right)
            if score < minimum_score or not shared_signals:
                continue
            candidates[left.project_id].append(
                SimilarProject(
                    project_id=left.project_id,
                    similar_project_id=right.project_id,
                    score=score,
                    shared_signals=shared_signals,
                )
            )
            candidates[right.project_id].append(
                SimilarProject(
                    project_id=right.project_id,
                    similar_project_id=left.project_id,
                    score=score,
                    shared_signals=shared_signals,
                )
            )
    return [
        similarity
        for project_id in sorted(candidates)
        for similarity in sorted(
            candidates[project_id],
            key=lambda candidate: (
                -candidate.score,
                candidate.similar_project_id,
            ),
        )[:limit_per_project]
    ]


def _period_projects(
    projects: list[CanonicalProject],
    *,
    start: date,
    end: date,
) -> list[CanonicalProject]:
    return [
        project
        for project in projects
        if project.first_collected_on is not None and start <= project.first_collected_on <= end
    ]


def _trend_window_coverage(
    *,
    dataset: CanonicalDataset,
    analyzed_projects: list[CanonicalProject],
    guardrails: TrendGuardrails,
) -> list[TrendWindowCoverage]:
    collection_dates = [
        project.first_collected_on
        for project in dataset.projects
        if project.first_collected_on is not None
    ]
    if not collection_dates:
        return []
    window_periods, segment_periods = build_trend_periods(
        latest_collection_date=max(collection_dates),
        guardrails=guardrails,
    )
    minimum_project_count = guardrails.minimum_projects_per_cell * 2
    windows: list[TrendWindowCoverage] = []
    for period in window_periods:
        window = period.window
        start = period.start
        end = period.end
        total_count = len(_period_projects(dataset.projects, start=start, end=end))
        analyzed_count = len(_period_projects(analyzed_projects, start=start, end=end))
        analysis_coverage = analyzed_count / total_count if total_count else 0
        minimum_project_count_met = analyzed_count >= minimum_project_count
        minimum_analysis_coverage_met = (
            analysis_coverage >= guardrails.minimum_analysis_coverage_per_period
        )
        segments = []
        for segment_period in (segment for segment in segment_periods if segment.window == window):
            segment_total_count = len(
                _period_projects(
                    dataset.projects,
                    start=segment_period.start,
                    end=segment_period.end,
                )
            )
            segment_analyzed_count = len(
                _period_projects(
                    analyzed_projects,
                    start=segment_period.start,
                    end=segment_period.end,
                )
            )
            segment_coverage = (
                segment_analyzed_count / segment_total_count if segment_total_count else 0
            )
            segments.append(
                TrendCoverageSegment(
                    start=segment_period.start,
                    end=segment_period.end,
                    total_project_count=segment_total_count,
                    analyzed_project_count=segment_analyzed_count,
                    analysis_coverage=segment_coverage,
                    minimum_analysis_coverage_met=(
                        segment_total_count == 0
                        or segment_coverage >= guardrails.minimum_analysis_coverage_per_period
                    ),
                )
            )
        temporal_balance_met = all(segment.minimum_analysis_coverage_met for segment in segments)
        windows.append(
            TrendWindowCoverage(
                window=window,
                start=start,
                end=end,
                total_project_count=total_count,
                analyzed_project_count=analyzed_count,
                analysis_coverage=analysis_coverage,
                minimum_project_count_met=minimum_project_count_met,
                minimum_analysis_coverage_met=minimum_analysis_coverage_met,
                temporal_balance_met=temporal_balance_met,
                segments=segments,
                eligible_for_comparison=(
                    minimum_project_count_met
                    and minimum_analysis_coverage_met
                    and temporal_balance_met
                ),
            )
        )
    return windows


def _insight_id(
    *,
    dimension: str,
    value: str,
    recent_end: date,
) -> str:
    identity = f"share-change-v1\n{dimension}\n{value}\n{recent_end.isoformat()}"
    return f"insight-{hashlib.sha256(identity.encode()).hexdigest()[:20]}"


def _insight_candidates(
    *,
    analyzed_projects: list[CanonicalProject],
    guardrails: TrendGuardrails,
    trend_windows: list[TrendWindowCoverage],
) -> list[InsightCandidate]:
    if len(trend_windows) != 2 or not all(
        window.eligible_for_comparison for window in trend_windows
    ):
        return []
    windows_by_name = {window.window: window for window in trend_windows}
    recent_window = windows_by_name["recent"]
    comparison_window = windows_by_name["comparison"]
    recent_start = recent_window.start
    recent_end = recent_window.end
    comparison_start = comparison_window.start
    comparison_end = comparison_window.end
    recent_projects = _period_projects(
        analyzed_projects,
        start=recent_start,
        end=recent_end,
    )
    previous_projects = _period_projects(
        analyzed_projects,
        start=comparison_start,
        end=comparison_end,
    )
    candidates: list[InsightCandidate] = []
    for dimension in INSIGHT_DIMENSIONS:
        recent_by_value: dict[str, list[CanonicalProject]] = defaultdict(list)
        previous_counts: Counter[str] = Counter()
        for project in recent_projects:
            for value in DIMENSIONS[dimension](project):
                recent_by_value[value].append(project)
        for project in previous_projects:
            previous_counts.update(DIMENSIONS[dimension](project))

        for value, matching_recent_projects in sorted(recent_by_value.items()):
            recent_count = len(matching_recent_projects)
            previous_count = previous_counts[value]
            if recent_count < guardrails.minimum_projects_per_cell:
                continue
            recent_share = recent_count / len(recent_projects)
            previous_share = previous_count / len(previous_projects)
            share_change = recent_share - previous_share
            absolute_change = recent_count - previous_count
            if abs(share_change) < 0.05 and abs(absolute_change) < 2:
                continue
            if share_change < 0 and previous_count < guardrails.minimum_projects_per_cell:
                continue
            candidates.append(
                InsightCandidate(
                    insight_id=_insight_id(
                        dimension=dimension,
                        value=value,
                        recent_end=recent_end,
                    ),
                    insight_type="share_change",
                    dimension=dimension,
                    value=value,
                    direction=("increasing" if share_change >= 0 else "decreasing"),
                    recent_start=recent_start,
                    recent_end=recent_end,
                    comparison_start=comparison_start,
                    comparison_end=comparison_end,
                    metrics=InsightPeriodMetrics(
                        recent_count=recent_count,
                        previous_count=previous_count,
                        recent_sample_size=len(recent_projects),
                        previous_sample_size=len(previous_projects),
                        recent_share=recent_share,
                        previous_share=previous_share,
                        absolute_change=absolute_change,
                        share_change=share_change,
                    ),
                    strength=(
                        "moderate"
                        if abs(share_change) >= 0.10 and max(recent_count, previous_count) >= 10
                        else "weak"
                    ),
                    representative_project_ids=[
                        project.project_id
                        for project in sorted(
                            matching_recent_projects,
                            key=lambda project: (
                                project.first_collected_on or date.min,
                                project.project_id,
                            ),
                            reverse=True,
                        )[:5]
                    ],
                    limitations=[
                        "时间窗口使用上游收录日期，不代表项目发布日期。",
                        (
                            "候选只基于已通过质量审查的项目分析：近期覆盖 "
                            f"{recent_window.analyzed_project_count}/"
                            f"{recent_window.total_project_count}"
                            f"（{recent_window.analysis_coverage:.1%}），对照期覆盖 "
                            f"{comparison_window.analyzed_project_count}/"
                            f"{comparison_window.total_project_count}"
                            f"（{comparison_window.analysis_coverage:.1%}）；"
                            "仍可能受当前研究样本选择影响，不能代表完整市场规模。"
                        ),
                    ],
                )
            )
    return sorted(
        candidates,
        key=lambda candidate: (
            -abs(candidate.metrics.share_change),
            -abs(candidate.metrics.absolute_change),
            candidate.dimension,
            candidate.value,
        ),
    )


def build_analytics_payload(
    *,
    dataset: CanonicalDataset,
    guardrails: TrendGuardrails,
    limitations: list[str],
    metric_registry_path: Path | None = None,
) -> AnalyticsPayload:
    analyzed_projects = _analyzed_projects(dataset)
    trend_windows = _trend_window_coverage(
        dataset=dataset,
        analyzed_projects=analyzed_projects,
        guardrails=guardrails,
    )
    matrices = [
        _cross_tabulation(
            projects=analyzed_projects,
            matrix_id=matrix_id,
            x_dimension=x_dimension,
            y_dimension=y_dimension,
            minimum_projects_per_cell=guardrails.minimum_projects_per_cell,
        )
        for matrix_id, x_dimension, y_dimension in MATRIX_DEFINITIONS
    ]
    return AnalyticsPayload(
        meta=AnalyticsMeta(
            generated_at=dataset.generated_at,
            source_snapshot_id=dataset.source_snapshot_id,
            source_revision=dataset.source_revision,
            data_version=dataset.data_version,
            taxonomy_version=dataset.taxonomy_version,
            quality_policy_version=dataset.quality_policy_version,
            sample_size=len(dataset.projects),
            analyzed_sample_size=len(analyzed_projects),
            limitations=limitations,
        ),
        guardrails=AnalyticsGuardrails(
            minimum_projects_per_cell=guardrails.minimum_projects_per_cell,
            minimum_periods_for_line_chart=(guardrails.minimum_periods_for_line_chart),
            recent_window_days=guardrails.default_recent_window_days,
            comparison_window_days=guardrails.default_comparison_window_days,
            minimum_projects_per_period=guardrails.minimum_projects_per_cell * 2,
            minimum_analysis_coverage_per_period=(guardrails.minimum_analysis_coverage_per_period),
            balance_segment_days=guardrails.balance_segment_days,
        ),
        trend_windows=trend_windows,
        matrices=matrices,
        association_rules=_association_rules(
            projects=analyzed_projects,
            matrices=matrices,
            minimum_projects_per_cell=guardrails.minimum_projects_per_cell,
        ),
        similar_projects=_similar_projects(analyzed_projects),
        insight_candidates=_insight_candidates(
            analyzed_projects=analyzed_projects,
            guardrails=guardrails,
            trend_windows=trend_windows,
        ),
        research=build_research_analytics(
            dataset=dataset,
            guardrails=guardrails,
            registry_path=metric_registry_path,
            known_limitations=limitations,
        ),
    )

from __future__ import annotations

from datetime import datetime

from cid_insights.contracts.research_analytics import (
    ChartDataset,
    ChartEncoding,
    ChartSpec,
    ComparisonResult,
    MetricDefinition,
    MetricObservation,
    ResearchInsightCandidate,
    ResearchMatrix,
)

PUBLIC_WEEKLY_DIMENSIONS = frozenset(
    {"primary_domain", "ai_role", "human_need", "technical_domain", "technical_layer"}
)


def compile_chart_contracts(
    *,
    analytics_run_id: str,
    generated_at: datetime,
    definitions: list[MetricDefinition],
    observations: list[MetricObservation],
    comparisons: list[ComparisonResult],
    candidates: list[ResearchInsightCandidate],
    matrices: list[ResearchMatrix],
) -> tuple[list[ChartDataset], list[ChartSpec]]:
    definitions_by_id = {item.metric_id: item for item in definitions}
    datasets: list[ChartDataset] = []
    specs: list[ChartSpec] = []

    snapshot_dimensions = sorted(
        {
            definition.dimension
            for definition in definitions
            if definition.period_grain == "snapshot" and definition.dimension is not None
        }
    )
    for dimension in snapshot_dimensions:
        dimension_observations = [
            observation
            for observation in observations
            if observation.period.grain == "snapshot"
            and definitions_by_id[observation.metric_id].dimension == dimension
            and definitions_by_id[observation.metric_id].dimension_value != "unknown"
        ]
        dimension_observations.sort(key=lambda item: (-item.count, item.metric_id))
        dataset_id = f"chart-dataset-snapshot-{dimension}"
        metric_ids = [item.metric_id for item in dimension_observations]
        datasets.append(
            ChartDataset(
                dataset_id=dataset_id,
                analytics_run_id=analytics_run_id,
                columns=[
                    "category",
                    "count",
                    "denominator",
                    "share",
                    "ci_low",
                    "ci_high",
                    "coverage",
                    "unknown_count",
                ],
                rows=[
                    {
                        "category": definitions_by_id[item.metric_id].dimension_value,
                        "count": item.count,
                        "denominator": item.denominator,
                        "share": item.value,
                        "ci_low": item.uncertainty.low,
                        "ci_high": item.uncertainty.high,
                        "coverage": item.coverage,
                        "unknown_count": item.unknown_count,
                    }
                    for item in dimension_observations
                ],
                metric_ids=metric_ids,
                generated_at=generated_at,
            )
        )
        specs.append(
            ChartSpec(
                chart_id=f"chart-snapshot-{dimension}",
                dataset_id=dataset_id,
                family="bar",
                variant="sorted_horizontal_bar",
                question=f"当前已审核项目的{dimension}构成是什么？",
                title=dimension,
                subtitle="项目可追溯；比例基于全部合格项目，unknown 保留在分母中。",
                renderer="svg",
                x=ChartEncoding(field="share", type="quantitative", unit="percent"),
                y=ChartEncoding(field="category", type="category"),
                drilldown=True,
                accessibility_summary=(
                    f"按占比从高到低展示 {dimension}，同时提供样本量、区间和数据表。"
                ),
                analytics_run_id=analytics_run_id,
                metric_ids=metric_ids,
                limitations=["构成描述公开收录样本，不代表市场份额。"],
            )
        )

    temporal_groups: dict[tuple[str, str], list[MetricObservation]] = {}
    for observation in observations:
        definition = definitions_by_id[observation.metric_id]
        if observation.period.grain not in {"iso_week", "calendar_month"}:
            continue
        if definition.dimension is None:
            continue
        temporal_groups.setdefault((observation.period.grain, definition.dimension), []).append(
            observation
        )
    for (grain, dimension), group in sorted(temporal_groups.items()):
        if grain == "iso_week" and dimension not in PUBLIC_WEEKLY_DIMENSIONS:
            continue
        dataset_id = f"chart-dataset-{grain}-{dimension}"
        group.sort(key=lambda item: (item.period.start, item.metric_id))
        metric_ids = sorted({item.metric_id for item in group})
        datasets.append(
            ChartDataset(
                dataset_id=dataset_id,
                analytics_run_id=analytics_run_id,
                columns=[
                    "period",
                    "period_status",
                    "category",
                    "count",
                    "denominator",
                    "share",
                    "ci_low",
                    "ci_high",
                    "coverage",
                    "unknown_count",
                ],
                rows=[
                    {
                        "period": item.period.period_id,
                        "period_status": item.period.status,
                        "category": definitions_by_id[item.metric_id].dimension_value,
                        "count": item.count,
                        "denominator": item.denominator,
                        "share": item.value,
                        "ci_low": item.uncertainty.low,
                        "ci_high": item.uncertainty.high,
                        "coverage": item.coverage,
                        "unknown_count": item.unknown_count,
                    }
                    for item in group
                ],
                metric_ids=metric_ids,
                generated_at=generated_at,
            )
        )
        specs.append(
            ChartSpec(
                chart_id=f"chart-{grain}-{dimension}",
                dataset_id=dataset_id,
                family="trend",
                variant="line_with_interval",
                question=f"新增收录项目的 {dimension} 构成如何随时间变化？",
                title=f"{dimension} 构成变化",
                subtitle=(
                    f"按{'ISO 周' if grain == 'iso_week' else '自然月'}统计；"
                    "未结束周期单独标记，不参与正式比较。"
                ),
                renderer="svg",
                x=ChartEncoding(field="period", type="time"),
                y=ChartEncoding(field="share", type="quantitative", unit="percent"),
                series_field="category",
                uncertainty_low_field="ci_low",
                uncertainty_high_field="ci_high",
                zoom=True,
                drilldown=True,
                accessibility_summary=(
                    f"展示 {dimension} 各类别在新增收录样本中的周期占比与 Wilson 区间。"
                ),
                analytics_run_id=analytics_run_id,
                metric_ids=metric_ids,
                limitations=["时间轴是上游收录日期，不是项目发布日期。"],
            )
        )

    candidate_by_comparison = {item.comparison_id: item for item in candidates}
    forest_comparisons = [
        item for item in comparisons if item.comparison_id in candidate_by_comparison
    ]
    if forest_comparisons:
        dataset_id = "chart-dataset-validated-signals"
        datasets.append(
            ChartDataset(
                dataset_id=dataset_id,
                analytics_run_id=analytics_run_id,
                columns=[
                    "comparison_id",
                    "metric_id",
                    "share_change_pp",
                    "ci_low_pp",
                    "ci_high_pp",
                    "evidence_grade",
                ],
                rows=[
                    {
                        "comparison_id": item.comparison_id,
                        "metric_id": item.metric_id,
                        "share_change_pp": item.share_change_pp,
                        "ci_low_pp": (
                            item.difference_uncertainty.low * 100
                            if item.difference_uncertainty.low is not None
                            else None
                        ),
                        "ci_high_pp": (
                            item.difference_uncertainty.high * 100
                            if item.difference_uncertainty.high is not None
                            else None
                        ),
                        "evidence_grade": candidate_by_comparison[
                            item.comparison_id
                        ].evidence_grade,
                    }
                    for item in forest_comparisons
                ],
                metric_ids=[item.metric_id for item in forest_comparisons],
                generated_at=generated_at,
            )
        )
        specs.append(
            ChartSpec(
                chart_id="chart-validated-signals",
                dataset_id=dataset_id,
                family="forest",
                variant="effect_with_interval",
                question="哪些新增样本构成变化具有实际幅度和可靠统计证据？",
                title="经验证的变化信号",
                subtitle="点为占比变化（百分点），区间跨越 0 时应谨慎解释。",
                renderer="svg",
                x=ChartEncoding(
                    field="share_change_pp", type="quantitative", unit="percentage_point"
                ),
                y=ChartEncoding(field="metric_id", type="category"),
                uncertainty_low_field="ci_low_pp",
                uncertainty_high_field="ci_high_pp",
                drilldown=True,
                accessibility_summary="以森林图展示候选变化的效应量、区间和证据等级。",
                analytics_run_id=analytics_run_id,
                metric_ids=[item.metric_id for item in forest_comparisons],
                limitations=["统计支持与实际意义必须同时成立。"],
            )
        )

    for matrix in matrices:
        dataset_id = f"chart-dataset-matrix-{matrix.matrix_id}"
        datasets.append(
            ChartDataset(
                dataset_id=dataset_id,
                analytics_run_id=analytics_run_id,
                columns=["x", "y", "count", "row_share", "lift", "project_ids"],
                rows=[
                    {
                        "x": cell.x_value,
                        "y": cell.y_value,
                        "count": cell.count,
                        "row_share": cell.row_share,
                        "lift": cell.lift,
                        "project_ids": cell.project_ids,
                    }
                    for cell in matrix.cells
                ],
                metric_ids=[],
                generated_at=generated_at,
            )
        )
        specs.append(
            ChartSpec(
                chart_id=f"chart-matrix-{matrix.matrix_id}",
                dataset_id=dataset_id,
                family="matrix",
                variant="heatmap",
                question=matrix.question,
                title=matrix.matrix_id,
                subtitle="单元格显示共现项目数；lift 只表示关联，不表示因果。",
                renderer="svg" if len(matrix.cells) <= 1000 else "canvas",
                x=ChartEncoding(field="x", type="category"),
                y=ChartEncoding(field="y", type="category"),
                drilldown=True,
                accessibility_summary="二维交叉矩阵，可通过数据表和项目下钻读取全部单元格。",
                analytics_run_id=analytics_run_id,
                metric_ids=[],
                limitations=["共现关系不能解释为因果关系。"],
            )
        )

    return datasets, specs

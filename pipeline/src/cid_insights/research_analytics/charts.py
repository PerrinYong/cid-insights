from __future__ import annotations

from datetime import datetime

from cid_insights.contracts.research_analytics import (
    ChartDataset,
    ChartEncoding,
    ChartProvenance,
    ChartSpec,
    ComparisonResult,
    MetricDefinition,
    MetricObservation,
    PeriodPopulation,
    ResearchInsightCandidate,
    ResearchMatrix,
)

PUBLIC_WEEKLY_DIMENSIONS = frozenset(
    {
        "source_board",
        "primary_domain",
        "ai_role",
        "human_need",
        "technical_domain",
        "technical_layer",
    }
)


def _provenance(
    *,
    analytics_run_id: str,
    definitions_by_id: dict[str, MetricDefinition],
    metric_ids: list[str],
) -> ChartProvenance:
    selected = [definitions_by_id[metric_id] for metric_id in metric_ids]
    taxonomy_versions = sorted(
        {
            definition.taxonomy_version
            for definition in (selected or list(definitions_by_id.values()))
        }
    )
    return ChartProvenance(
        analytics_run_id=analytics_run_id,
        metric_versions={item.metric_id: item.metric_version for item in selected},
        taxonomy_versions=taxonomy_versions,
    )


def compile_chart_contracts(
    *,
    analytics_run_id: str,
    generated_at: datetime,
    definitions: list[MetricDefinition],
    observations: list[MetricObservation],
    period_populations: list[PeriodPopulation],
    comparisons: list[ComparisonResult],
    candidates: list[ResearchInsightCandidate],
    matrices: list[ResearchMatrix],
) -> tuple[list[ChartDataset], list[ChartSpec]]:
    definitions_by_id = {item.metric_id: item for item in definitions}
    datasets: list[ChartDataset] = []
    specs: list[ChartSpec] = []

    for grain, public_grain in (("iso_week", "ISO 周"), ("calendar_month", "自然月")):
        populations = [item for item in period_populations if item.period.grain == grain]
        if not populations:
            continue
        dataset_id = f"chart-dataset-{grain}-source-activity"
        datasets.append(
            ChartDataset(
                dataset_id=dataset_id,
                analytics_run_id=analytics_run_id,
                columns=[
                    "period",
                    "period_status",
                    "total_project_count",
                    "analyzed_project_count",
                    "analysis_coverage",
                    "developer_count",
                    "repeat_developer_count",
                    "repeat_developer_share",
                    "source_board_project_counts",
                    "project_ids",
                ],
                rows=[
                    {
                        "period": item.period.period_id,
                        "period_status": item.period.status,
                        "total_project_count": item.total_project_count,
                        "analyzed_project_count": item.analyzed_project_count,
                        "analysis_coverage": item.analysis_coverage,
                        "developer_count": item.developer_count,
                        "repeat_developer_count": item.repeat_developer_count,
                        "repeat_developer_share": item.repeat_developer_share,
                        "source_board_project_counts": item.source_board_project_counts,
                        "project_ids": item.project_ids,
                    }
                    for item in populations
                ],
                metric_ids=[],
                generated_at=generated_at,
            )
        )
        specs.append(
            ChartSpec(
                chart_id=f"chart-{grain}-source-activity",
                dataset_id=dataset_id,
                family="trend",
                variant="source_activity",
                question=f"每{public_grain}上游新增收录和分析覆盖如何变化？",
                title=f"{public_grain}收录活动",
                subtitle="同时保留新增项目、已分析项目、开发者与重复开发者口径。",
                renderer="svg",
                x=ChartEncoding(field="period", type="time"),
                y=ChartEncoding(field="total_project_count", type="quantitative", unit="count"),
                zoom=True,
                drilldown=True,
                accessibility_summary=(
                    f"按{public_grain}展示上游新增项目数、已分析项目数及分析覆盖率。"
                ),
                methodology="按上游新增收录日期聚合规范项目；未结束周期标记为 partial。",
                denominator_description="每个周期内上游新增收录的全部规范项目。",
                time_basis="upstream_added_at / Asia/Shanghai",
                provenance=_provenance(
                    analytics_run_id=analytics_run_id,
                    definitions_by_id=definitions_by_id,
                    metric_ids=[],
                ),
                analytics_run_id=analytics_run_id,
                metric_ids=[],
                limitations=["收录活动不等于项目创建或发布活动。"],
            )
        )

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
                    "project_ids",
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
                        "project_ids": item.project_ids,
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
                methodology="项目计数与占比；区间使用 Wilson 95% 置信区间。",
                denominator_description="全部通过当前质量门禁的项目级 Insight。",
                time_basis="all-time snapshot by upstream_added_at",
                provenance=_provenance(
                    analytics_run_id=analytics_run_id,
                    definitions_by_id=definitions_by_id,
                    metric_ids=metric_ids,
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
                    "ci_span",
                    "coverage",
                    "unknown_count",
                    "project_ids",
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
                        "ci_span": (
                            item.uncertainty.high - item.uncertainty.low
                            if item.uncertainty.low is not None
                            and item.uncertainty.high is not None
                            else None
                        ),
                        "coverage": item.coverage,
                        "unknown_count": item.unknown_count,
                        "project_ids": item.project_ids,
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
                methodology="周期占比与 Wilson 95% 置信区间；正式趋势另经 GEE 与敏感性门禁。",
                denominator_description="对应周期内通过当前质量门禁的项目级 Insight。",
                time_basis=f"{grain} by upstream_added_at / Asia/Shanghai",
                provenance=_provenance(
                    analytics_run_id=analytics_run_id,
                    definitions_by_id=definitions_by_id,
                    metric_ids=metric_ids,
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
                    "project_ids",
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
                        "project_ids": candidate_by_comparison[
                            item.comparison_id
                        ].representative_project_ids,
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
                methodology="两期占比差、Newcombe 95% 区间与 BH FDR；证据等级含敏感性结果。",
                denominator_description="近期与基线完整周期内通过当前质量门禁的项目级 Insight。",
                time_basis="completed rolling periods by upstream_added_at / Asia/Shanghai",
                provenance=_provenance(
                    analytics_run_id=analytics_run_id,
                    definitions_by_id=definitions_by_id,
                    metric_ids=[item.metric_id for item in forest_comparisons],
                ),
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
                methodology="项目级共现计数、行列占比、support 与 lift。",
                denominator_description="同时具有两维分类的全部通过质量门禁项目。",
                time_basis="all-time snapshot by upstream_added_at",
                provenance=_provenance(
                    analytics_run_id=analytics_run_id,
                    definitions_by_id=definitions_by_id,
                    metric_ids=[],
                ),
                analytics_run_id=analytics_run_id,
                metric_ids=[],
                limitations=["共现关系不能解释为因果关系。"],
            )
        )

    return datasets, specs

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Literal

from cid_insights.contracts.serving import AnalysisHealthMetric, CountMetric
from cid_insights.document_blocks import format_summary_ratio, synchronize_marked_block
from cid_insights.readme_summary import load_current_serving_payloads

OWNER_STATUS_START_MARKER = "<!-- cid-insights:owner-status:start -->"
OWNER_STATUS_END_MARKER = "<!-- cid-insights:owner-status:end -->"


def _metric(
    metrics: Sequence[CountMetric | AnalysisHealthMetric],
    metric_id: str,
) -> CountMetric | AnalysisHealthMetric:
    try:
        return next(metric for metric in metrics if metric.metric_id == metric_id)
    except StopIteration as error:
        raise ValueError(f"publication is missing required Owner metric: {metric_id}") from error


def _fraction(metric: CountMetric | AnalysisHealthMetric) -> tuple[int, int]:
    if metric.numerator is None or metric.denominator is None:
        raise ValueError(f"Owner metric lacks a numerator or denominator: {metric.metric_id}")
    return metric.numerator, metric.denominator


def _count(value: int | float) -> str:
    if int(value) != value:
        raise ValueError(f"Owner count must be an integer: {value}")
    return f"{int(value):,}"


def render_owner_status(public_data_root: Path) -> str:
    (
        overview,
        analytics,
        _reports,
        analysis_health,
        data_health,
        _version_history,
    ) = load_current_serving_payloads(public_data_root)

    projects_total = _metric(overview.metrics, "projects_total")
    developers_total = _metric(overview.metrics, "developers_total")
    analysis_coverage = _metric(overview.metrics, "analysis_coverage")
    analyzed_count, project_count = _fraction(analysis_coverage)
    evidence_coverage = _metric(overview.metrics, "evidence_coverage")
    supported_claim_count, claim_count = _fraction(evidence_coverage)
    evidence_items = _metric(analysis_health.metrics, "evidence_items")
    evidence_snapshot_coverage = _metric(
        analysis_health.metrics,
        "evidence_snapshot_coverage",
    )
    snapshotted_evidence_count, snapshot_evidence_denominator = _fraction(
        evidence_snapshot_coverage
    )
    source_parse_coverage = _metric(data_health.metrics, "source_parse_coverage")
    parsed_source_count, detected_source_count = _fraction(source_parse_coverage)
    unparsed_source_entries = _metric(data_health.metrics, "unparsed_source_entries")
    link_check_coverage = _metric(data_health.metrics, "link_check_coverage")
    checked_links, link_total = _fraction(link_check_coverage)
    reachable_link_share = _metric(data_health.metrics, "reachable_link_share")
    reachable_links, checked_link_denominator = _fraction(reachable_link_share)
    provisional_unreachable_links = _metric(
        data_health.metrics,
        "provisional_unreachable_links",
    )
    generated_at = overview.meta.generated_at.isoformat(timespec="seconds").replace("+00:00", "Z")
    source_snapshot_generated_at = (
        overview.meta.source_snapshot_generated_at.isoformat(timespec="seconds").replace(
            "+00:00", "Z"
        )
        if overview.meta.source_snapshot_generated_at is not None
        else "未记录"
    )

    lines = [
        OWNER_STATUS_START_MARKER,
        (
            "> 本区块由当前已校验 Serving 版本确定性生成。运行队列和剩余覆盖以 "
            "`inspect-runs`、`inspect-coverage` 的实时输出为准。"
        ),
        "",
        "| 项目 | 当前值 | 说明 |",
        "| --- | ---: | --- |",
        (
            f"| 正式项目 / 开发者 | {_count(projects_total.value)} / "
            f"{_count(developers_total.value)} | 规范化并完成项目身份去重 |"
        ),
        (
            f"| Source Record | {_count(parsed_source_count)} / "
            f"{_count(detected_source_count)} | "
            f"{_count(unparsed_source_entries.value)} 条未结构化记录 |"
        ),
        (
            f"| 正式分析覆盖 | {_count(analyzed_count)} / {_count(project_count)}"
            f"（{format_summary_ratio(analysis_coverage.value)}） | "
            "只统计质量与输入新鲜度均合格的资产 |"
        ),
        (
            f"| 声明证据覆盖 | {_count(supported_claim_count)} / {_count(claim_count)}"
            f"（{format_summary_ratio(evidence_coverage.value)}） | "
            f"{_count(evidence_items.value)} 条 Evidence |"
        ),
        (
            f"| 证据来源快照覆盖 | {_count(snapshotted_evidence_count)} / "
            f"{_count(snapshot_evidence_denominator)}"
            f"（{format_summary_ratio(evidence_snapshot_coverage.value)}） | "
            "保存并校验当时读取的来源内容 |"
        ),
        (
            f"| 链接检查覆盖 | {_count(checked_links)} / {_count(link_total)}"
            f"（{format_summary_ratio(link_check_coverage.value)}） | "
            f"{_count(reachable_links)} / {_count(checked_link_denominator)} "
            "站点存在或限制自动检查；"
            f"{_count(provisional_unreachable_links.value)} 待复查 |"
        ),
        (
            f"| 达到门槛的变化候选 | {_count(len(analytics.insight_candidates))} | "
            "低覆盖或小样本时由程序抑制 |"
        ),
        "",
        (
            f"数据版本 `{overview.meta.data_version}` · "
            f"来源 revision `{overview.meta.source_revision}` · "
            f"Taxonomy `{overview.meta.taxonomy_version}` · "
            f"质量策略 `{overview.meta.quality_policy_version}` · "
            f"来源快照 `{source_snapshot_generated_at}` · "
            f"结果生成 `{generated_at}`"
        ),
        OWNER_STATUS_END_MARKER,
    ]
    return "\n".join(lines)


def synchronize_owner_status(
    *,
    public_data_root: Path,
    document_path: Path,
    check: bool = False,
) -> Literal["updated", "unchanged"]:
    return synchronize_marked_block(
        document_path=document_path,
        generated_block=render_owner_status(public_data_root),
        start_marker=OWNER_STATUS_START_MARKER,
        end_marker=OWNER_STATUS_END_MARKER,
        document_label="Owner status document",
        block_label="owner status",
        stale_message=("Owner status summary is stale; run `cid-insights render-owner-status`"),
        check=check,
    )

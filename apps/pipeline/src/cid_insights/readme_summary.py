from __future__ import annotations

import os
import tempfile
from pathlib import Path
from typing import Literal

from cid_insights.contracts.metrics import AnalyticsPayload
from cid_insights.contracts.serving import (
    AnalysisHealthMetric,
    AnalysisHealthPayload,
    CountMetric,
    CurrentServingVersion,
    DataHealthPayload,
    OverviewPayload,
    ReportsPayload,
    VersionHistoryPayload,
)
from cid_insights.serving import validate_serving_bundle

SUMMARY_START_MARKER = "<!-- cid-insights:summary:start -->"
SUMMARY_END_MARKER = "<!-- cid-insights:summary:end -->"


def _overview_metric(payload: OverviewPayload, metric_id: str) -> CountMetric:
    try:
        return next(metric for metric in payload.metrics if metric.metric_id == metric_id)
    except StopIteration as error:
        raise ValueError(f"overview is missing required README metric: {metric_id}") from error


def _health_metric(
    payload: AnalysisHealthPayload | DataHealthPayload,
    metric_id: str,
) -> AnalysisHealthMetric:
    try:
        return next(metric for metric in payload.metrics if metric.metric_id == metric_id)
    except StopIteration as error:
        raise ValueError(
            f"{payload.meta.data_version} is missing required README metric: {metric_id}"
        ) from error


def _metric_fraction(metric: CountMetric | AnalysisHealthMetric) -> tuple[int, int]:
    if metric.numerator is None or metric.denominator is None:
        raise ValueError(f"README metric lacks a numerator or denominator: {metric.metric_id}")
    return metric.numerator, metric.denominator


def _format_count(value: int | float) -> str:
    if int(value) != value:
        raise ValueError(f"README count must be an integer: {value}")
    return f"{int(value):,}"


def _format_ratio(value: int | float) -> str:
    return f"{float(value):.1%}"


def _load_current_payloads(
    public_data_root: Path,
) -> tuple[
    OverviewPayload,
    AnalyticsPayload,
    ReportsPayload,
    AnalysisHealthPayload,
    DataHealthPayload,
    VersionHistoryPayload,
]:
    resolved_root = public_data_root.resolve()
    pointer_path = resolved_root / "current.json"
    pointer = CurrentServingVersion.model_validate_json(pointer_path.read_text(encoding="utf-8"))
    version_directory = (resolved_root / pointer.data_version).resolve()
    manifest_path = (resolved_root / pointer.manifest_path).resolve()
    if version_directory.parent != resolved_root:
        raise ValueError("current data version resolves outside the public data root")
    if manifest_path.parent != version_directory or manifest_path.name != "manifest.json":
        raise ValueError("current manifest does not belong to the selected data version")

    manifest = validate_serving_bundle(manifest_path)
    if manifest.data_version != pointer.data_version:
        raise ValueError("current pointer and serving manifest reference different versions")
    required_payload_paths = {
        "overview.json",
        "analytics.json",
        "reports.json",
        "analysis-health.json",
        "data-health.json",
        "version-history.json",
    }
    declared_payload_paths = {serving_file.path for serving_file in manifest.files}
    missing_payload_paths = required_payload_paths - declared_payload_paths
    if missing_payload_paths:
        raise ValueError(
            "README source payloads are not declared by the serving manifest: "
            + ", ".join(sorted(missing_payload_paths))
        )

    overview = OverviewPayload.model_validate_json(
        (version_directory / "overview.json").read_text(encoding="utf-8")
    )
    analytics = AnalyticsPayload.model_validate_json(
        (version_directory / "analytics.json").read_text(encoding="utf-8")
    )
    reports = ReportsPayload.model_validate_json(
        (version_directory / "reports.json").read_text(encoding="utf-8")
    )
    analysis_health = AnalysisHealthPayload.model_validate_json(
        (version_directory / "analysis-health.json").read_text(encoding="utf-8")
    )
    data_health = DataHealthPayload.model_validate_json(
        (version_directory / "data-health.json").read_text(encoding="utf-8")
    )
    version_history = VersionHistoryPayload.model_validate_json(
        (version_directory / "version-history.json").read_text(encoding="utf-8")
    )
    referenced_versions = {
        overview.meta.data_version,
        analytics.meta.data_version,
        reports.meta.data_version,
        analysis_health.meta.data_version,
        data_health.meta.data_version,
        version_history.current_data_version,
    }
    if referenced_versions != {pointer.data_version}:
        raise ValueError("README source payloads reference different data versions")
    return (
        overview,
        analytics,
        reports,
        analysis_health,
        data_health,
        version_history,
    )


def render_readme_summary(public_data_root: Path) -> str:
    (
        overview,
        analytics,
        reports,
        analysis_health,
        data_health,
        version_history,
    ) = _load_current_payloads(public_data_root)

    projects_total = _overview_metric(overview, "projects_total")
    developers_total = _overview_metric(overview, "developers_total")
    recent_projects = _overview_metric(overview, "recent_30_days")
    analysis_coverage = _overview_metric(overview, "analysis_coverage")
    evidence_coverage = _overview_metric(overview, "evidence_coverage")
    analyzed_count, project_count = _metric_fraction(analysis_coverage)
    supported_claim_count, claim_count = _metric_fraction(evidence_coverage)

    evidence_items = _health_metric(analysis_health, "evidence_items")
    human_review_rate = _health_metric(analysis_health, "human_review_rate")
    reviewed_count, reviewed_denominator = _metric_fraction(human_review_rate)
    link_check_coverage = _health_metric(data_health, "link_check_coverage")
    reachable_link_share = _health_metric(data_health, "reachable_link_share")
    checked_links, link_total = _metric_fraction(link_check_coverage)
    reachable_links, checked_link_denominator = _metric_fraction(reachable_link_share)

    generated_at = overview.meta.generated_at.isoformat(timespec="seconds").replace("+00:00", "Z")
    report_summary = (
        reports.reports[0].summary
        if reports.reports
        else "当前审核样本尚未达到确定性报告发布门槛。"
    )
    report_summary = report_summary.replace("|", "｜")
    limitation = overview.meta.limitations[0].replace("|", "｜")

    lines = [
        SUMMARY_START_MARKER,
        "## 当前公开数据摘要",
        "",
        ("> 本区块由当前已校验 Serving 版本确定性生成；数字来自程序计算，不由 ChatGPT 自由撰写。"),
        "",
        "| 指标 | 当前结果 | 口径 |",
        "| --- | ---: | --- |",
        (
            f"| 正式项目 / 开发者 | {_format_count(projects_total.value)} / "
            f"{_format_count(developers_total.value)} | 规范化并完成项目身份去重 |"
        ),
        (
            f"| 最近 30 天收录 | {_format_count(recent_projects.value)} | "
            "上游收录日期，不是项目发布日期 |"
        ),
        (
            f"| 正式分析覆盖 | {_format_count(analyzed_count)} / "
            f"{_format_count(project_count)}（{_format_ratio(analysis_coverage.value)}） | "
            "仅统计通过质量审查且输入仍然新鲜的分析 |"
        ),
        (
            f"| 声明证据覆盖 | {_format_count(supported_claim_count)} / "
            f"{_format_count(claim_count)}（{_format_ratio(evidence_coverage.value)}） | "
            f"{_format_count(evidence_items.value)} 条 Evidence 记录 |"
        ),
        (
            f"| 可追溯人工复核 | {_format_count(reviewed_count)} / "
            f"{_format_count(reviewed_denominator)}"
            f"（{_format_ratio(human_review_rate.value)}） | "
            "只统计随正式分析保存的 Review Resolution |"
        ),
        (
            f"| 链接检查覆盖 | {_format_count(checked_links)} / "
            f"{_format_count(link_total)}（{_format_ratio(link_check_coverage.value)}） | "
            f"已检查链接中 {_format_count(reachable_links)} / "
            f"{_format_count(checked_link_denominator)} 可达"
            f"（{_format_ratio(reachable_link_share.value)}） |"
        ),
        (
            f"| 达到门槛的变化候选 | {_format_count(len(analytics.insight_candidates))} | "
            "同时披露两期基数、占比、覆盖率和样本限制 |"
        ),
        (
            f"| 已校验发布版本 | {_format_count(len(version_history.versions))} | "
            "版本历史描述数据资产成熟度，不是生态趋势 |"
        ),
        "",
        f"**近期审核样本：** {report_summary}",
        "",
        (
            f"数据版本 `{overview.meta.data_version}` · "
            f"来源 revision `{overview.meta.source_revision[:8]}` · "
            f"Taxonomy `{overview.meta.taxonomy_version}` · "
            f"质量策略 `{overview.meta.quality_policy_version}` · "
            f"生成时间 `{generated_at}`"
        ),
        "",
        f"**解释边界：** {limitation}",
        SUMMARY_END_MARKER,
    ]
    return "\n".join(lines)


def _replace_summary_block(readme_text: str, summary_block: str) -> str:
    if readme_text.count(SUMMARY_START_MARKER) != 1:
        raise ValueError("README must contain exactly one summary start marker")
    if readme_text.count(SUMMARY_END_MARKER) != 1:
        raise ValueError("README must contain exactly one summary end marker")
    start = readme_text.index(SUMMARY_START_MARKER)
    end = readme_text.index(SUMMARY_END_MARKER, start) + len(SUMMARY_END_MARKER)
    return f"{readme_text[:start]}{summary_block}{readme_text[end:]}"


def synchronize_readme_summary(
    *,
    public_data_root: Path,
    readme_path: Path,
    check: bool = False,
) -> Literal["updated", "unchanged"]:
    raw_readme = readme_path.read_bytes()
    newline = "\r\n" if b"\r\n" in raw_readme else "\n"
    readme_text = raw_readme.decode("utf-8").replace("\r\n", "\n")
    expected_text = _replace_summary_block(
        readme_text,
        render_readme_summary(public_data_root),
    )
    expected_bytes = expected_text.replace("\n", newline).encode("utf-8")
    if expected_bytes == raw_readme:
        return "unchanged"
    if check:
        raise ValueError("README data summary is stale; run `cid-insights render-readme-summary`")

    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb",
            prefix=f".{readme_path.name}.",
            suffix=".tmp",
            dir=readme_path.parent,
            delete=False,
        ) as temporary_file:
            temporary_file.write(expected_bytes)
            temporary_path = Path(temporary_file.name)
        os.chmod(temporary_path, readme_path.stat().st_mode)
        os.replace(temporary_path, readme_path)
    finally:
        if temporary_path is not None and temporary_path.exists():
            temporary_path.unlink()
    return "updated"

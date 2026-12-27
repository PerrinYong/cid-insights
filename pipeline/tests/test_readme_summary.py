from pathlib import Path

import pytest
from cid_insights.contracts.serving import (
    AnalysisHealthPayload,
    CurrentServingVersion,
    DataHealthPayload,
    OverviewPayload,
)
from cid_insights.document_blocks import format_summary_ratio
from cid_insights.readme_summary import (
    SUMMARY_END_MARKER,
    SUMMARY_START_MARKER,
    render_readme_summary,
    synchronize_readme_summary,
)

PUBLIC_DATA_ROOT = Path("data/serving")
pytestmark = pytest.mark.skipif(
    not (PUBLIC_DATA_ROOT / "current.json").is_file(),
    reason="requires the private compiled full Serving publication",
)


def _current_overview() -> OverviewPayload:
    pointer = CurrentServingVersion.model_validate_json(
        (PUBLIC_DATA_ROOT / "current.json").read_text(encoding="utf-8")
    )
    return OverviewPayload.model_validate_json(
        (PUBLIC_DATA_ROOT / pointer.manifest_path)
        .with_name("overview.json")
        .read_text(encoding="utf-8")
    )


def _current_data_health() -> DataHealthPayload:
    pointer = CurrentServingVersion.model_validate_json(
        (PUBLIC_DATA_ROOT / "current.json").read_text(encoding="utf-8")
    )
    return DataHealthPayload.model_validate_json(
        (PUBLIC_DATA_ROOT / pointer.manifest_path)
        .with_name("data-health.json")
        .read_text(encoding="utf-8")
    )


def _current_analysis_health() -> AnalysisHealthPayload:
    pointer = CurrentServingVersion.model_validate_json(
        (PUBLIC_DATA_ROOT / "current.json").read_text(encoding="utf-8")
    )
    return AnalysisHealthPayload.model_validate_json(
        (PUBLIC_DATA_ROOT / pointer.manifest_path)
        .with_name("analysis-health.json")
        .read_text(encoding="utf-8")
    )


def test_readme_summary_is_derived_from_the_verified_full_serving_bundle() -> None:
    summary = render_readme_summary(PUBLIC_DATA_ROOT)
    overview = _current_overview()
    projects_total = next(
        metric for metric in overview.metrics if metric.metric_id == "projects_total"
    )
    developers_total = next(
        metric for metric in overview.metrics if metric.metric_id == "developers_total"
    )
    analysis_coverage = next(
        metric for metric in overview.metrics if metric.metric_id == "analysis_coverage"
    )
    provisional_unreachable_links = next(
        metric
        for metric in _current_data_health().metrics
        if metric.metric_id == "provisional_unreachable_links"
    )
    evidence_snapshot_coverage = next(
        metric
        for metric in _current_analysis_health().metrics
        if metric.metric_id == "evidence_snapshot_coverage"
    )

    assert summary.startswith(SUMMARY_START_MARKER)
    assert summary.endswith(SUMMARY_END_MARKER)
    assert (
        f"| 正式项目 / 开发者 | {projects_total.value:,.0f} / {developers_total.value:,.0f} |"
    ) in summary
    assert (
        f"| 正式分析覆盖 | {analysis_coverage.numerator:,} / "
        f"{analysis_coverage.denominator:,}（{format_summary_ratio(analysis_coverage.value)}） |"
    ) in summary
    assert f"`{overview.meta.data_version}`" in summary
    assert f"{provisional_unreachable_links.value:,.0f} 待复查" in summary
    assert (
        f"| 证据来源快照覆盖 | {evidence_snapshot_coverage.numerator:,} / "
        f"{evidence_snapshot_coverage.denominator:,}"
        f"（{format_summary_ratio(evidence_snapshot_coverage.value)}） |"
    ) in summary
    assert "站点存在或限制自动检查" in summary
    assert "所有数字均可由公开数据复算，不是由 ChatGPT 估算" in summary
    assert "来源快照 `" in summary
    assert "结果生成 `" in summary


def test_readme_summary_synchronization_is_bounded_idempotent_and_checkable(
    tmp_path: Path,
) -> None:
    readme_path = tmp_path / "README.md"
    readme_path.write_text(
        "\n".join(
            [
                "# Product",
                "",
                SUMMARY_START_MARKER,
                "stale summary",
                SUMMARY_END_MARKER,
                "",
                "Owner-maintained content.",
                "",
            ]
        ),
        encoding="utf-8",
    )

    assert (
        synchronize_readme_summary(
            public_data_root=PUBLIC_DATA_ROOT,
            readme_path=readme_path,
        )
        == "updated"
    )
    updated_readme = readme_path.read_text(encoding="utf-8")
    assert _current_overview().meta.data_version in updated_readme
    assert updated_readme.endswith("Owner-maintained content.\n")
    assert (
        synchronize_readme_summary(
            public_data_root=PUBLIC_DATA_ROOT,
            readme_path=readme_path,
            check=True,
        )
        == "unchanged"
    )

    current_data_version = _current_overview().meta.data_version
    readme_path.write_text(
        updated_readme.replace(current_data_version, "stale-data-version"),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="README data summary is stale"):
        synchronize_readme_summary(
            public_data_root=PUBLIC_DATA_ROOT,
            readme_path=readme_path,
            check=True,
        )


def test_readme_summary_requires_one_bounded_generated_section(tmp_path: Path) -> None:
    readme_path = tmp_path / "README.md"
    readme_path.write_text("# Product\n", encoding="utf-8")

    with pytest.raises(ValueError, match="exactly one summary start marker"):
        synchronize_readme_summary(
            public_data_root=PUBLIC_DATA_ROOT,
            readme_path=readme_path,
        )

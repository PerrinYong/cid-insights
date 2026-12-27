from pathlib import Path

import pytest
from cid_insights.contracts.serving import (
    AnalysisHealthPayload,
    CurrentServingVersion,
    DataHealthPayload,
    OverviewPayload,
)
from cid_insights.document_blocks import format_summary_ratio
from cid_insights.owner_status import (
    OWNER_STATUS_END_MARKER,
    OWNER_STATUS_START_MARKER,
    render_owner_status,
    synchronize_owner_status,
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


def test_owner_status_is_derived_from_the_verified_publication() -> None:
    status = render_owner_status(PUBLIC_DATA_ROOT)
    overview = _current_overview()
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

    assert status.startswith(OWNER_STATUS_START_MARKER)
    assert status.endswith(OWNER_STATUS_END_MARKER)
    assert (
        f"| 正式分析覆盖 | {analysis_coverage.numerator:,} / "
        f"{analysis_coverage.denominator:,}（{format_summary_ratio(analysis_coverage.value)}） |"
    ) in status
    assert overview.meta.source_revision in status
    assert overview.meta.data_version in status
    assert "来源快照" in status
    assert "结果生成" in status
    assert (
        overview.meta.source_snapshot_generated_at is not None
        and overview.meta.source_snapshot_generated_at.isoformat(timespec="seconds").replace(
            "+00:00", "Z"
        )
        in status
    )
    assert f"{provisional_unreachable_links.value:,.0f} 待复查" in status
    assert (
        f"| 证据来源快照覆盖 | {evidence_snapshot_coverage.numerator:,} / "
        f"{evidence_snapshot_coverage.denominator:,}"
        f"（{format_summary_ratio(evidence_snapshot_coverage.value)}） |"
    ) in status
    assert "站点存在或限制自动检查" in status
    assert "inspect-runs" in status


def test_owner_status_synchronization_is_bounded_idempotent_and_checkable(
    tmp_path: Path,
) -> None:
    document_path = tmp_path / "current-state.md"
    document_path.write_text(
        "\n".join(
            [
                "# Current state",
                "",
                OWNER_STATUS_START_MARKER,
                "stale status",
                OWNER_STATUS_END_MARKER,
                "",
                "Owner-maintained content.",
                "",
            ]
        ),
        encoding="utf-8",
    )

    assert (
        synchronize_owner_status(
            public_data_root=PUBLIC_DATA_ROOT,
            document_path=document_path,
        )
        == "updated"
    )
    updated_document = document_path.read_text(encoding="utf-8")
    assert _current_overview().meta.data_version in updated_document
    assert updated_document.endswith("Owner-maintained content.\n")
    assert (
        synchronize_owner_status(
            public_data_root=PUBLIC_DATA_ROOT,
            document_path=document_path,
            check=True,
        )
        == "unchanged"
    )

    document_path.write_text(
        updated_document.replace(
            _current_overview().meta.data_version,
            "stale-data-version",
        ),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="Owner status summary is stale"):
        synchronize_owner_status(
            public_data_root=PUBLIC_DATA_ROOT,
            document_path=document_path,
            check=True,
        )

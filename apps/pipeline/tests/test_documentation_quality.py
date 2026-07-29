from __future__ import annotations

import re
from pathlib import Path
from urllib.parse import unquote

from cid_insights.contracts.serving import (
    CurrentServingVersion,
    DataHealthPayload,
    OverviewPayload,
)

EVERGREEN_DOCUMENTS = (
    Path("docs/engineering/testing.md"),
    Path("docs/planning/roadmap.md"),
)
DOCUMENT_ROOTS = (
    Path("README.md"),
    Path("CHANGELOG.md"),
    Path("apps/pipeline/README.md"),
)
PUBLIC_DATA_ROOT = Path("apps/web/public/data")

VOLATILE_PUBLICATION_CLAIMS = (
    re.compile(r"正式样本达到\s*\d"),
    re.compile(r"当前\s*\d[\d,]*\s*个.*正式"),
    re.compile(r"\d[\d,]*\s*个正式分析资产"),
    re.compile(r"目前有\s*\d+\s*/\s*\d+"),
    re.compile(r"近期窗口为\s*\d+\s*/\s*\d+"),
    re.compile(r"data-[0-9a-f]{20}"),
)


def test_evergreen_documents_do_not_copy_volatile_publication_counts() -> None:
    violations: list[str] = []
    for document_path in EVERGREEN_DOCUMENTS:
        document = document_path.read_text(encoding="utf-8")
        for pattern in VOLATILE_PUBLICATION_CLAIMS:
            match = pattern.search(document)
            if match is not None:
                violations.append(f"{document_path}: {match.group(0)}")

    assert not violations, (
        "Long-lived strategy documents must link to current-state.md or the verified "
        f"Serving data instead of copying volatile publication counts: {violations}"
    )


def _current_publication() -> tuple[
    CurrentServingVersion,
    OverviewPayload,
    DataHealthPayload,
]:
    pointer = CurrentServingVersion.model_validate_json(
        (PUBLIC_DATA_ROOT / "current.json").read_text(encoding="utf-8")
    )
    version_directory = PUBLIC_DATA_ROOT / pointer.data_version
    return (
        pointer,
        OverviewPayload.model_validate_json(
            (version_directory / "overview.json").read_text(encoding="utf-8")
        ),
        DataHealthPayload.model_validate_json(
            (version_directory / "data-health.json").read_text(encoding="utf-8")
        ),
    )


def test_current_state_tracks_the_verified_publication() -> None:
    pointer, overview, data_health = _current_publication()
    current_state = Path("docs/planning/current-state.md").read_text(encoding="utf-8")
    projects_total = next(
        metric for metric in overview.metrics if metric.metric_id == "projects_total"
    )
    developers_total = next(
        metric for metric in overview.metrics if metric.metric_id == "developers_total"
    )
    analysis_coverage = next(
        metric for metric in overview.metrics if metric.metric_id == "analysis_coverage"
    )
    source_parse_coverage = next(
        metric for metric in data_health.metrics if metric.metric_id == "source_parse_coverage"
    )
    link_check_coverage = next(
        metric for metric in data_health.metrics if metric.metric_id == "link_check_coverage"
    )
    reachable_link_share = next(
        metric for metric in data_health.metrics if metric.metric_id == "reachable_link_share"
    )

    expected_fragments = (
        f"> 当前来源 revision：`{overview.meta.source_revision}`",
        f"> 当前公开数据版本：`{pointer.data_version}`",
        f"| 正式项目 | {projects_total.value:,.0f} |",
        f"| 开发者 | {developers_total.value:,.0f} |",
        f"| Source Record | {source_parse_coverage.numerator:,} |",
        f"| 正式分析 | {analysis_coverage.numerator:,} |",
        (
            f"| 链接检查覆盖 | {link_check_coverage.numerator:,} / "
            f"{link_check_coverage.denominator:,} | "
            f"{reachable_link_share.numerator:,} 个可达 |"
        ),
    )
    missing = [fragment for fragment in expected_fragments if fragment not in current_state]
    assert not missing, f"current-state.md is stale relative to the publication: {missing}"


def test_changelog_does_not_claim_implemented_analytics_are_missing() -> None:
    changelog = Path("CHANGELOG.md").read_text(encoding="utf-8")

    assert "尚未实现 DuckDB / Parquet 持久分析表" not in changelog


def test_local_document_links_resolve() -> None:
    documentation_paths = [
        *DOCUMENT_ROOTS,
        *sorted(Path("docs").rglob("*.md")),
    ]
    missing_links: list[str] = []
    for document_path in documentation_paths:
        document = document_path.read_text(encoding="utf-8")
        for raw_target in re.findall(r"\[[^\]]+\]\(([^)]+)\)", document):
            target = raw_target.split("#", maxsplit=1)[0].strip().strip("<>")
            if not target or "://" in target or target.startswith(("mailto:", "data:")):
                continue
            resolved_target = document_path.parent / unquote(target)
            if not resolved_target.exists():
                missing_links.append(f"{document_path}: {raw_target}")

    assert not missing_links, f"documentation contains broken local links: {missing_links}"

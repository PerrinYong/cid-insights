from __future__ import annotations

import re
from pathlib import Path
from urllib.parse import unquote

EVERGREEN_DOCUMENTS = (
    Path("docs/engineering/testing.md"),
    Path("docs/planning/roadmap.md"),
)
DOCUMENT_ROOTS = (
    Path("README.md"),
    Path("CHANGELOG.md"),
    Path("pipeline/README.md"),
)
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


def test_current_state_contains_one_bounded_release_snapshot() -> None:
    document = Path("docs/planning/current-state.md").read_text(encoding="utf-8")

    assert document.count("<!-- cid-insights:owner-status:start -->") == 1
    assert document.count("<!-- cid-insights:owner-status:end -->") == 1
    assert "执行进度" in document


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

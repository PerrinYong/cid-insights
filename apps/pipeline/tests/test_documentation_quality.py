from __future__ import annotations

import re
from pathlib import Path

EVERGREEN_DOCUMENTS = (
    Path("docs/engineering/testing.md"),
    Path("docs/planning/roadmap.md"),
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

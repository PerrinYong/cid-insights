from __future__ import annotations

import os
import tempfile
from pathlib import Path
from typing import Literal


def format_summary_ratio(value: int | float) -> str:
    """Avoid reporting complete coverage when a small gap rounds away."""
    rounded = f"{value:.1%}"
    if value < 1 and rounded == "100.0%":
        precise = f"{value:.2%}"
        return precise if precise != "100.00%" else ">99.99%"
    return rounded


def replace_marked_block(
    *,
    document_text: str,
    generated_block: str,
    start_marker: str,
    end_marker: str,
    document_label: str,
    block_label: str,
) -> str:
    if document_text.count(start_marker) != 1:
        raise ValueError(f"{document_label} must contain exactly one {block_label} start marker")
    if document_text.count(end_marker) != 1:
        raise ValueError(f"{document_label} must contain exactly one {block_label} end marker")
    start = document_text.index(start_marker)
    end = document_text.index(end_marker, start) + len(end_marker)
    return f"{document_text[:start]}{generated_block}{document_text[end:]}"


def synchronize_marked_block(
    *,
    document_path: Path,
    generated_block: str,
    start_marker: str,
    end_marker: str,
    document_label: str,
    block_label: str,
    stale_message: str,
    check: bool = False,
) -> Literal["updated", "unchanged"]:
    raw_document = document_path.read_bytes()
    newline = "\r\n" if b"\r\n" in raw_document else "\n"
    document_text = raw_document.decode("utf-8").replace("\r\n", "\n")
    expected_text = replace_marked_block(
        document_text=document_text,
        generated_block=generated_block,
        start_marker=start_marker,
        end_marker=end_marker,
        document_label=document_label,
        block_label=block_label,
    )
    expected_bytes = expected_text.replace("\n", newline).encode("utf-8")
    if expected_bytes == raw_document:
        return "unchanged"
    if check:
        raise ValueError(stale_message)

    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb",
            prefix=f".{document_path.name}.",
            suffix=".tmp",
            dir=document_path.parent,
            delete=False,
        ) as temporary_file:
            temporary_file.write(expected_bytes)
            temporary_path = Path(temporary_file.name)
        os.chmod(temporary_path, document_path.stat().st_mode)
        os.replace(temporary_path, document_path)
    finally:
        if temporary_path is not None and temporary_path.exists():
            temporary_path.unlink()
    return "updated"

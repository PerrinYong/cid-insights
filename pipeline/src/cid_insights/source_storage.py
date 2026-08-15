from __future__ import annotations

import hashlib
import shutil
from pathlib import Path

from cid_insights.contracts.source import UpstreamSnapshot


def validate_current_source_directory(
    source_directory: Path,
    *,
    expected_snapshot_id: str | None = None,
) -> Path:
    manifest_path = source_directory / "snapshot.json"
    snapshot = UpstreamSnapshot.model_validate_json(manifest_path.read_text(encoding="utf-8"))
    if expected_snapshot_id is not None and snapshot.snapshot_id != expected_snapshot_id:
        raise ValueError("raw source snapshot does not match the normalized current source")
    root = source_directory.resolve()
    for source_file in snapshot.files:
        file_path = (source_directory / source_file.storage_path).resolve()
        try:
            file_path.relative_to(root)
        except ValueError as error:
            raise ValueError(
                "raw source storage path escapes the current source directory"
            ) from error
        if not file_path.is_file():
            raise FileNotFoundError(f"raw source file is missing: {source_file.storage_path}")
        if file_path.stat().st_size != source_file.byte_count:
            raise ValueError(f"raw source byte count differs: {source_file.storage_path}")
        digest = hashlib.sha256(file_path.read_bytes()).hexdigest()
        if digest != source_file.sha256:
            raise ValueError(f"raw source checksum differs: {source_file.storage_path}")
    return manifest_path


def promote_current_source_directory(
    *,
    source_directory: Path,
    current_directory: Path,
    expected_snapshot_id: str,
) -> Path:
    """Validate a candidate raw source and atomically replace the current directory."""
    validate_current_source_directory(
        source_directory,
        expected_snapshot_id=expected_snapshot_id,
    )
    current_directory.parent.mkdir(parents=True, exist_ok=True)
    staged = current_directory.with_name(f".{current_directory.name}.tmp")
    previous = current_directory.with_name(f".{current_directory.name}.previous")
    shutil.rmtree(staged, ignore_errors=True)
    shutil.rmtree(previous, ignore_errors=True)
    shutil.copytree(source_directory, staged)
    validate_current_source_directory(staged, expected_snapshot_id=expected_snapshot_id)
    if current_directory.exists():
        current_directory.replace(previous)
    try:
        staged.replace(current_directory)
    except Exception:
        if previous.exists() and not current_directory.exists():
            previous.replace(current_directory)
        raise
    shutil.rmtree(previous, ignore_errors=True)
    return current_directory / "snapshot.json"

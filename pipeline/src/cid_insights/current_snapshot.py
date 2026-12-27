"""Single-current local snapshots. Published browser URLs remain versioned."""

from __future__ import annotations

import re
import shutil
from collections.abc import Callable
from pathlib import Path

from cid_insights.contracts.analytical import AnalyticalSnapshotManifest
from cid_insights.contracts.serving import CurrentServingVersion, ServingManifest

ManifestValidator = Callable[[Path], ServingManifest | AnalyticalSnapshotManifest]
CURRENT_MANIFEST = "current/manifest.json"


def read_current_snapshot(root: Path) -> tuple[str, Path]:
    """Resolve the pointer, accepting only stable and legacy object paths."""
    pointer = CurrentServingVersion.model_validate_json(
        (root / "current.json").read_text(encoding="utf-8")
    )
    if not re.fullmatch(r"data-[0-9a-f]{20}", pointer.data_version):
        raise ValueError("Invalid local snapshot data version")
    if pointer.manifest_path not in {CURRENT_MANIFEST, f"{pointer.data_version}/manifest.json"}:
        raise ValueError("Current manifest does not belong to the selected data version")
    manifest_path = root / pointer.manifest_path
    if manifest_path.resolve() != root.resolve() / pointer.manifest_path:
        raise ValueError("Current manifest must not follow a link outside its object directory")
    return pointer.data_version, manifest_path


def _write_pointer(root: Path, version: str) -> None:
    pointer = CurrentServingVersion(data_version=version, manifest_path=CURRENT_MANIFEST)
    temporary = root / ".current.json.tmp"
    try:
        temporary.write_text(pointer.model_dump_json(indent=2) + "\n", encoding="utf-8")
        temporary.replace(root / "current.json")
    finally:
        temporary.unlink(missing_ok=True)


def migrate_current_snapshot(root: Path, validate_manifest: ManifestValidator) -> Path:
    """Validate and rename the one selected legacy directory without copying its payload."""
    version, manifest = read_current_snapshot(root)
    if validate_manifest(manifest).data_version != version:
        raise ValueError("Current pointer and snapshot manifest reference different versions")
    destination = root / "current"
    if manifest.parent == destination:
        return manifest
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(f"Cannot migrate onto an unreferenced directory: {destination}")
    manifest.parent.rename(destination)
    try:
        _write_pointer(root, version)
    except BaseException:
        destination.rename(manifest.parent)
        raise
    return root / CURRENT_MANIFEST


def reuse_current_snapshot(
    root: Path, version: str, validate_manifest: ManifestValidator
) -> Path | None:
    if not (root / "current.json").exists():
        if (root / "current").exists() or (root / "current").is_symlink():
            raise FileExistsError(f"Unreferenced current snapshot in {root}")
        return None
    previous_version, path = read_current_snapshot(root)
    if previous_version == version or path.parent.name != "current":
        path = migrate_current_snapshot(root, validate_manifest)
    return path if previous_version == version else None


def promote_current_snapshot(root: Path, staged: Path, version: str) -> Path:
    """Swap a prevalidated local candidate; restore the old object on pointer failure."""
    current = root / "current"
    previous = root / ".current.previous"
    if previous.exists() or previous.is_symlink():
        raise FileExistsError(f"Inspect a previous interrupted snapshot swap: {previous}")
    if current.exists():
        old_version, old_manifest = read_current_snapshot(root)
        if old_manifest.parent != current or not old_manifest.is_file():
            raise ValueError(f"Cannot replace an unreferenced snapshot: {current}")
        if old_version == version:
            raise ValueError(f"Current snapshot already exists: {version}")
        current.rename(previous)
    try:
        staged.rename(current)
        try:
            _write_pointer(root, version)
        except BaseException:
            current.rename(staged)
            raise
    except BaseException:
        if previous.exists():
            previous.rename(current)
        raise
    if previous.exists():
        shutil.rmtree(previous)
    return root / CURRENT_MANIFEST

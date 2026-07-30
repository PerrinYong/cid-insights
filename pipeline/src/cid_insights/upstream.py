from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath

from cid_insights.contracts.source import (
    SourceFileSnapshot,
    SourceManifest,
    UpstreamSnapshot,
)

DEFAULT_REPOSITORY_URL_TEMPLATE = "https://github.com/{repository}.git"


def load_source_manifest(manifest_path: Path) -> SourceManifest:
    return SourceManifest.model_validate_json(manifest_path.read_text(encoding="utf-8"))


def _validated_source_path(repository_root: Path, configured_path: str) -> Path:
    relative_path = PurePosixPath(configured_path)
    if relative_path.is_absolute() or ".." in relative_path.parts:
        raise ValueError(f"source path must remain inside the repository: {configured_path}")
    resolved_path = (repository_root / Path(*relative_path.parts)).resolve()
    if not resolved_path.is_relative_to(repository_root.resolve()):
        raise ValueError(f"source path escapes repository root: {configured_path}")
    if not resolved_path.is_file():
        raise FileNotFoundError(f"configured source file does not exist: {configured_path}")
    return resolved_path


def _git_output(repository_root: Path, *arguments: str) -> str:
    completed = subprocess.run(
        ["git", "-C", str(repository_root), *arguments],
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    return completed.stdout.strip()


def _capture_from_repository(
    *,
    manifest: SourceManifest,
    repository_root: Path,
    repository_url: str,
    snapshots_root: Path,
) -> UpstreamSnapshot:
    revision = _git_output(repository_root, "rev-parse", "HEAD")
    if len(revision) != 40:
        raise ValueError(f"expected a full Git revision, received: {revision}")

    snapshot_id = f"source-{revision[:16]}"
    snapshot_directory = snapshots_root / snapshot_id
    snapshot_manifest_path = snapshot_directory / "snapshot.json"
    if snapshot_manifest_path.exists():
        snapshot = UpstreamSnapshot.model_validate_json(
            snapshot_manifest_path.read_text(encoding="utf-8")
        )
        if snapshot.revision != revision:
            raise ValueError(f"snapshot directory has conflicting revision: {snapshot_directory}")
        for source_file in snapshot.files:
            stored_path = snapshot_directory / source_file.storage_path
            if not stored_path.is_file():
                raise FileNotFoundError(f"snapshot file is missing: {stored_path}")
            stored_sha256 = hashlib.sha256(stored_path.read_bytes()).hexdigest()
            if stored_sha256 != source_file.sha256:
                raise ValueError(f"snapshot file checksum mismatch: {stored_path}")
        return snapshot

    copied_files: list[SourceFileSnapshot] = []
    for source in manifest.sources:
        source_path = _validated_source_path(repository_root, source.path)
        raw_bytes = source_path.read_bytes()
        storage_path = Path("files") / Path(*PurePosixPath(source.path).parts)
        destination_path = snapshot_directory / storage_path
        destination_path.parent.mkdir(parents=True, exist_ok=True)
        destination_path.write_bytes(raw_bytes)
        copied_files.append(
            SourceFileSnapshot(
                source_id=source.id,
                source_path=source.path,
                audience=source.audience,
                archived=source.archived,
                sha256=hashlib.sha256(raw_bytes).hexdigest(),
                byte_count=len(raw_bytes),
                storage_path=storage_path.as_posix(),
            )
        )

    snapshot = UpstreamSnapshot(
        snapshot_id=snapshot_id,
        repository=manifest.repository,
        repository_url=repository_url,
        branch=manifest.branch,
        revision=revision,
        fetched_at=datetime.now(timezone.utc),
        files=copied_files,
    )
    snapshot_directory.mkdir(parents=True, exist_ok=True)
    snapshot_manifest_path.write_text(
        json.dumps(snapshot.model_dump(mode="json"), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return snapshot


def capture_upstream_snapshot(
    *,
    manifest: SourceManifest,
    snapshots_root: Path,
    repository_url: str | None = None,
    local_repository: Path | None = None,
) -> UpstreamSnapshot:
    resolved_repository_url = repository_url or DEFAULT_REPOSITORY_URL_TEMPLATE.format(
        repository=manifest.repository
    )
    snapshots_root.mkdir(parents=True, exist_ok=True)

    if local_repository is not None:
        return _capture_from_repository(
            manifest=manifest,
            repository_root=local_repository,
            repository_url=resolved_repository_url,
            snapshots_root=snapshots_root,
        )

    with tempfile.TemporaryDirectory(prefix="cid-insights-upstream-") as temporary_directory:
        checkout_path = Path(temporary_directory) / "repository"
        subprocess.run(
            [
                "git",
                "clone",
                "--depth",
                "1",
                "--branch",
                manifest.branch,
                "--single-branch",
                resolved_repository_url,
                str(checkout_path),
            ],
            check=True,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        try:
            return _capture_from_repository(
                manifest=manifest,
                repository_root=checkout_path,
                repository_url=resolved_repository_url,
                snapshots_root=snapshots_root,
            )
        finally:
            shutil.rmtree(checkout_path, ignore_errors=True)

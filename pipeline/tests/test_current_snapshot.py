import json
from pathlib import Path

import pytest
from cid_insights.current_snapshot import (
    migrate_current_snapshot,
    promote_current_snapshot,
    read_current_snapshot,
    reuse_current_snapshot,
)
from cid_insights.serving import validate_serving_bundle

VERSION = "data-" + "a" * 20
NEXT = "data-" + "b" * 20


def _bundle(directory: Path, version: str) -> Path:
    directory.mkdir()
    manifest = directory / "manifest.json"
    manifest.write_text(
        json.dumps(
            {
                "data_version": version,
                "generated_at": "2026-12-01T00:00:00Z",
                "files": [],
            }
        ),
        encoding="utf-8",
    )
    return manifest


def _legacy(root: Path) -> Path:
    (root / "current.json").write_text(
        json.dumps({"data_version": VERSION, "manifest_path": f"{VERSION}/manifest.json"}),
        encoding="utf-8",
    )
    return _bundle(root / VERSION, VERSION)


def test_legacy_pointer_migrates_without_recompiling_or_copying(tmp_path: Path):
    old = _legacy(tmp_path)
    identity = old.stat().st_ino
    assert read_current_snapshot(tmp_path) == (VERSION, old)
    stable = tmp_path / "current/manifest.json"
    assert reuse_current_snapshot(tmp_path, VERSION, validate_serving_bundle) == stable
    assert read_current_snapshot(tmp_path) == (VERSION, stable)
    assert stable.stat().st_ino == identity
    assert not old.parent.exists()
    assert migrate_current_snapshot(tmp_path, validate_serving_bundle) == stable


@pytest.mark.parametrize("legacy", [True, False])
def test_pointer_failure_restores_previous_directory(tmp_path: Path, monkeypatch, legacy):
    manifest = _legacy(tmp_path)
    if not legacy:
        manifest = migrate_current_snapshot(tmp_path, validate_serving_bundle)
    before = manifest.read_bytes()
    original = Path.replace

    def fail_pointer(source, target):
        if target == tmp_path / "current.json":
            raise PermissionError("current pointer locked")
        return original(source, target)

    monkeypatch.setattr(Path, "replace", fail_pointer)
    with pytest.raises(PermissionError, match="current pointer locked"):
        if legacy:
            migrate_current_snapshot(tmp_path, validate_serving_bundle)
        else:
            candidate = _bundle(tmp_path / ".staging-test", NEXT)
            promote_current_snapshot(tmp_path, candidate.parent, NEXT)
    assert read_current_snapshot(tmp_path) == (VERSION, manifest)
    assert manifest.read_bytes() == before
    assert not (tmp_path / ".current.previous").exists()
    assert not (tmp_path / ".current.json.tmp").exists()


def test_migration_rejects_mismatched_version_and_unsafe_pointer(tmp_path: Path):
    manifest = _legacy(tmp_path)
    pointer = tmp_path / "current.json"
    pointer.write_text(
        json.dumps({"data_version": VERSION, "manifest_path": "../outside/manifest.json"}),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="selected data version"):
        migrate_current_snapshot(tmp_path, validate_serving_bundle)
    pointer.write_text(
        json.dumps({"data_version": VERSION, "manifest_path": f"{VERSION}/manifest.json"}),
        encoding="utf-8",
    )
    manifest.write_text(
        manifest.read_text(encoding="utf-8").replace(VERSION, NEXT), encoding="utf-8"
    )
    with pytest.raises(ValueError, match="different versions"):
        migrate_current_snapshot(tmp_path, validate_serving_bundle)
    assert manifest.exists()

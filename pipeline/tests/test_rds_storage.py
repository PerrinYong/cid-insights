from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

import pytest
from cid_insights.storage.rds import (
    DEFAULT_MIGRATIONS_ROOT,
    RdsConfigurationError,
    RdsSettings,
    _document_identity,
    locate_upstream_snapshot,
    rds_is_required,
)


def test_rds_settings_are_loaded_without_exposing_credentials(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    certificate_path = tmp_path / "rds-ca.pem"
    certificate_path.write_text("test certificate", encoding="utf-8")
    monkeypatch.setenv(
        "CID_RDS_DSN",
        "postgresql://cid_writer:secret@rds.internal:5432/cid_insights",
    )
    monkeypatch.setenv("CID_RDS_SSLMODE", "verify-full")
    monkeypatch.setenv("CID_RDS_SSLROOTCERT", str(certificate_path))
    monkeypatch.setenv("CID_RDS_CONNECT_TIMEOUT_SECONDS", "15")

    settings = RdsSettings.from_environment()

    assert settings.sslmode == "verify-full"
    assert settings.sslrootcert == certificate_path
    assert settings.connect_timeout_seconds == 15
    assert settings.connection_arguments()["application_name"] == "cid-insights-pipeline"


def test_rds_settings_require_a_dsn(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("CID_RDS_DSN", raising=False)

    with pytest.raises(RdsConfigurationError, match="CID_RDS_DSN"):
        RdsSettings.from_environment()


@pytest.mark.parametrize(
    ("configured_value", "expected"),
    [
        ("true", True),
        ("1", True),
        ("false", False),
        ("", False),
    ],
)
def test_rds_required_flag_is_strict(
    monkeypatch: pytest.MonkeyPatch,
    configured_value: str,
    expected: bool,
) -> None:
    monkeypatch.setenv("CID_RDS_REQUIRED", configured_value)

    assert rds_is_required() is expected


def test_initial_migration_covers_every_persistence_layer() -> None:
    migration = DEFAULT_MIGRATIONS_ROOT.joinpath("0001_initial.sql").read_text(encoding="utf-8")

    for schema in ("cid_raw", "cid_core", "cid_insight", "cid_analytics", "cid_ops"):
        assert schema in migration
    for table in (
        "source_snapshots",
        "source_files",
        "projects",
        "source_records",
        "project_analyses",
        "evidence_items",
        "publication_versions",
        "publication_documents",
        "metric_snapshots",
        "insight_candidates",
    ):
        assert table in migration
    assert "DROP TABLE" not in migration.upper()
    assert re.search(r"\bTRUNCATE\s+TABLE\b", migration, re.IGNORECASE) is None
    assert "PRIMARY KEY (snapshot_id, source_record_id)" in migration
    assert "PRIMARY KEY (snapshot_id, issue_id)" in migration
    assert "CREATE OR REPLACE VIEW cid_core.current_projects" in migration


def test_macro_insight_migration_is_additive() -> None:
    migration = DEFAULT_MIGRATIONS_ROOT.joinpath("0002_macro_insights.sql").read_text(
        encoding="utf-8"
    )

    assert "macro_insight_jobs" in migration
    assert "macro_insight_reports" in migration
    assert "current_macro_insight_reports" in migration
    assert "DROP TABLE" not in migration.upper()
    assert re.search(r"\bTRUNCATE\s+TABLE\b", migration, re.IGNORECASE) is None


def test_api_submission_migration_is_additive() -> None:
    migration = DEFAULT_MIGRATIONS_ROOT.joinpath("0003_api_submissions.sql").read_text(
        encoding="utf-8"
    )

    assert "api_submissions" in migration
    for kind in (
        "raw_snapshot",
        "normalized_snapshot",
        "project_insight",
        "publication",
        "macro_insight",
    ):
        assert kind in migration
    assert "UNIQUE (submission_kind, idempotency_key)" in migration
    assert "DROP TABLE" not in migration.upper()
    assert re.search(r"\bTRUNCATE\s+TABLE\b", migration, re.IGNORECASE) is None


def test_upstream_snapshot_lookup_allows_different_capture_times(tmp_path: Path) -> None:
    snapshot_id = "source-abc123"
    manifest = {
        "schema_version": "1.0",
        "snapshot_id": snapshot_id,
        "repository": "owner/repository",
        "repository_url": "https://example.com/repository.git",
        "branch": "main",
        "revision": "a" * 40,
        "fetched_at": "2026-07-30T00:00:00Z",
        "files": [
            {
                "source_id": "consumer",
                "source_path": "README.md",
                "audience": "general",
                "archived": False,
                "sha256": "b" * 64,
                "byte_count": 10,
                "storage_path": "files/README.md",
            }
        ],
    }
    selected_manifest_contents: list[str] = []
    for index, run_id in enumerate(("run-a", "run-b")):
        snapshot_root = (
            tmp_path / "data" / "runs" / run_id / "input" / "source-snapshots" / snapshot_id
        )
        snapshot_root.mkdir(parents=True)
        manifest["fetched_at"] = f"2026-07-30T00:00:0{index}Z"
        manifest_content = json.dumps(manifest)
        selected_manifest_contents.append(manifest_content)
        snapshot_root.joinpath("snapshot.json").write_text(
            manifest_content,
            encoding="utf-8",
        )

    selected = locate_upstream_snapshot(
        workspace_root=tmp_path,
        source_snapshot_id=snapshot_id,
        runs_root=tmp_path / "data/runs",
    )

    assert selected.name == "snapshot.json"
    assert hashlib.sha256(selected.read_bytes()).hexdigest() in {
        hashlib.sha256(content.encode()).hexdigest() for content in selected_manifest_contents
    }

    conflicting_manifest = json.loads(selected_manifest_contents[0])
    conflicting_manifest["files"][0]["sha256"] = "c" * 64
    selected.parent.joinpath("snapshot.json").write_text(
        json.dumps(conflicting_manifest),
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="conflicting raw snapshot"):
        locate_upstream_snapshot(
            workspace_root=tmp_path,
            source_snapshot_id=snapshot_id,
            runs_root=tmp_path / "data/runs",
        )


def test_serving_paths_map_to_stable_database_document_identities() -> None:
    assert _document_identity("overview.json") == ("overview", "root")
    assert _document_identity("analysis-health.json") == ("analysis_health", "root")
    assert _document_identity("projects/project-abc.json") == (
        "project_detail",
        "project-abc",
    )

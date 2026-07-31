from __future__ import annotations

import hashlib
import json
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
        "mysql://cid_writer:secret@rds.internal:3306/cid_insights",
    )
    monkeypatch.setenv("CID_RDS_SSLMODE", "verify-full")
    monkeypatch.setenv("CID_RDS_SSLROOTCERT", str(certificate_path))
    monkeypatch.setenv("CID_RDS_CONNECT_TIMEOUT_SECONDS", "15")

    settings = RdsSettings.from_environment()

    assert settings.sslmode == "verify-full"
    assert settings.sslrootcert == certificate_path
    assert settings.connect_timeout_seconds == 15
    arguments = settings.connection_arguments()
    assert arguments["host"] == "rds.internal"
    assert arguments["database"] == "cid_insights"
    assert arguments["charset"] == "utf8mb4"
    assert arguments["ssl"]["check_hostname"] is True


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


def test_domain_migration_covers_incremental_source_project_and_insight_layers() -> None:
    migration = DEFAULT_MIGRATIONS_ROOT.joinpath("0001_domain.sql").read_text(encoding="utf-8")

    for table in (
        "raw_content_blobs",
        "raw_source_revisions",
        "raw_source_files",
        "core_projects",
        "core_project_versions",
        "core_source_records",
        "insight_project_analyses",
        "insight_evidence_items",
    ):
        assert table in migration
    assert "DROP TABLE" not in migration.upper()
    assert "TRUNCATE TABLE" not in migration.upper()
    assert "ENGINE=InnoDB" in migration
    assert "JSONB" not in migration


def test_analytics_report_and_web_release_migration_avoids_full_release_history() -> None:
    migration = DEFAULT_MIGRATIONS_ROOT.joinpath("0002_analytics_reports_web.sql").read_text(
        encoding="utf-8"
    )

    assert "analytics_runs" in migration
    assert "analytics_metrics" in migration
    assert "analytics_chart_datasets" in migration
    assert "report_insight_reports" in migration
    assert "web_releases" in migration
    assert "web_current_documents" in migration
    assert "publication_documents" not in migration
    assert "DROP TABLE" not in migration.upper()
    assert "TRUNCATE TABLE" not in migration.upper()


def test_operations_migration_has_idempotent_submission_ledger() -> None:
    migration = DEFAULT_MIGRATIONS_ROOT.joinpath("0003_operations.sql").read_text(encoding="utf-8")

    assert "ops_sync_runs" in migration
    assert "ops_api_submissions" in migration
    assert "UNIQUE KEY uq_ops_submission_key (submission_kind, idempotency_key)" in migration
    assert "DROP TABLE" not in migration.upper()
    assert "TRUNCATE TABLE" not in migration.upper()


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

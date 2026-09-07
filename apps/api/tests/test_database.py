from __future__ import annotations

from pathlib import Path

import pytest
from cid_insights_api.cli import build_parser
from cid_insights_api.database.mysql import (
    DEFAULT_MIGRATIONS_ROOT,
    MySqlConfigurationError,
    MySqlSettings,
    _document_identity,
)


def test_product_cli_owns_database_operations() -> None:
    parser = build_parser()

    assert parser.parse_args(["database-migrate"]).command == "database-migrate"
    assert parser.parse_args(["database-status"]).command == "database-status"


def test_mysql_migrations_use_stable_lf_bytes() -> None:
    migrations = sorted(DEFAULT_MIGRATIONS_ROOT.glob("*.sql"))

    assert migrations
    for migration in migrations:
        assert b"\r" not in migration.read_bytes(), migration.name


def test_mysql_settings_are_loaded_without_exposing_credentials(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    certificate_path = tmp_path / "rds-ca.pem"
    certificate_path.write_text("test certificate", encoding="utf-8")
    monkeypatch.setenv(
        "CID_MYSQL_DSN",
        "mysql://cid_writer:secret@rds.internal:3306/cid_insights",
    )
    monkeypatch.setenv("CID_MYSQL_SSLMODE", "verify-full")
    monkeypatch.setenv("CID_MYSQL_SSLROOTCERT", str(certificate_path))
    monkeypatch.setenv("CID_MYSQL_CONNECT_TIMEOUT_SECONDS", "15")

    settings = MySqlSettings.from_environment()

    assert settings.sslmode == "verify-full"
    assert settings.sslrootcert == certificate_path
    assert settings.connect_timeout_seconds == 15
    arguments = settings.connection_arguments()
    assert arguments["host"] == "rds.internal"
    assert arguments["database"] == "cid_insights"
    assert arguments["charset"] == "utf8mb4"
    assert arguments["ssl"]["check_hostname"] is True


def test_mysql_settings_require_a_dsn(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("CID_MYSQL_DSN", raising=False)

    with pytest.raises(MySqlConfigurationError, match="CID_MYSQL_DSN"):
        MySqlSettings.from_environment()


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

    assert "ops_api_submissions" in migration
    assert "UNIQUE KEY uq_ops_submission_key (submission_kind, idempotency_key)" in migration
    assert "DROP TABLE" not in migration.upper()
    assert "TRUNCATE TABLE" not in migration.upper()


def test_research_measurement_migration_persists_population_and_inference_gates() -> None:
    migration = DEFAULT_MIGRATIONS_ROOT.joinpath(
        "0006_research_measurement_contract.sql"
    ).read_text(encoding="utf-8")

    for column in (
        "total_project_count",
        "analyzed_project_count",
        "analysis_coverage",
        "repeat_developer_share",
        "source_board_project_counts",
        "recent_coverage",
        "baseline_coverage",
        "precision_met",
        "coverage_met",
        "comparison_id",
        "analytics_rolling_windows",
    ):
        assert column in migration
    assert "DROP TABLE" not in migration.upper()
    assert "TRUNCATE TABLE" not in migration.upper()


def test_macro_validation_migration_replaces_owner_approval_storage() -> None:
    migration = DEFAULT_MIGRATIONS_ROOT.joinpath("0007_automatic_macro_validation.sql").read_text(
        encoding="utf-8"
    )

    assert "review_status validation_status" in migration
    assert "DROP COLUMN owner_review" in migration
    assert "THEN 'validated'" in migration
    assert "ELSE 'legacy_unvalidated'" in migration


def test_metric_identifier_migration_accepts_unicode_dimension_values() -> None:
    migration = DEFAULT_MIGRATIONS_ROOT.joinpath("0008_unicode_metric_identifiers.sql").read_text(
        encoding="utf-8"
    )

    for table in (
        "analytics_metric_definitions",
        "analytics_metric_observations",
        "analytics_comparisons",
        "analytics_trend_results",
        "analytics_rolling_windows",
    ):
        assert f"ALTER TABLE {table}" in migration
    assert migration.count("CHARACTER SET utf8mb4 COLLATE utf8mb4_bin") == 5
    assert "DROP TABLE" not in migration.upper()
    assert "TRUNCATE TABLE" not in migration.upper()


def test_derived_analytics_identifier_migration_accepts_unicode_values() -> None:
    migration = DEFAULT_MIGRATIONS_ROOT.joinpath(
        "0009_unicode_derived_analytics_identifiers.sql"
    ).read_text(encoding="utf-8")

    for column in ("comparison_id", "trend_id", "rolling_window_id"):
        assert f"COLUMN {column}" in migration
    assert migration.count("CHARACTER SET utf8mb4 COLLATE utf8mb4_bin") == 4
    assert "DROP TABLE" not in migration.upper()
    assert "TRUNCATE TABLE" not in migration.upper()


def test_web_release_staging_migration_supports_bounded_atomic_publication() -> None:
    migration = DEFAULT_MIGRATIONS_ROOT.joinpath("0010_staged_web_release_documents.sql").read_text(
        encoding="utf-8"
    )

    assert "web_release_staged_documents" in migration
    assert "PRIMARY KEY (release_id, source_path)" in migration
    assert "payload JSON NOT NULL" in migration
    assert "DROP TABLE" not in migration.upper()
    assert "TRUNCATE TABLE" not in migration.upper()


def test_versioned_web_release_documents_are_content_deduplicated() -> None:
    migration = DEFAULT_MIGRATIONS_ROOT.joinpath(
        "0011_versioned_web_release_documents.sql"
    ).read_text(encoding="utf-8")

    assert "web_release_document_blobs" in migration
    assert "web_release_documents" in migration
    assert "PRIMARY KEY (release_id, source_path)" in migration
    assert "PRIMARY KEY" in migration and "sha256 CHAR(64)" in migration
    assert "INSERT IGNORE INTO web_release_document_blobs" in migration
    assert "FROM web_current_documents" in migration
    assert "DROP TABLE" not in migration.upper()
    assert "TRUNCATE TABLE" not in migration.upper()


def test_serving_paths_map_to_stable_database_document_identities() -> None:
    assert _document_identity("overview.json") == ("overview", "root")
    assert _document_identity("analysis-health.json") == ("analysis_health", "root")
    assert _document_identity("projects/project-abc.json") == (
        "project_detail",
        "project-abc",
    )

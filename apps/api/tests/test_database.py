from __future__ import annotations

import hashlib
import inspect
import json
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import pytest
from cid_insights.contracts.source import (
    IssueSeverity,
    ParsedSourceSnapshot,
    ProjectStatus,
    SourceParseIssue,
    SourceRecord,
)
from cid_insights_api.cli import build_parser
from cid_insights_api.database.mysql import (
    DEFAULT_MIGRATIONS_ROOT,
    MySqlConfigurationError,
    MySqlSettings,
    _document_identity,
    upsert_core_snapshot,
    upsert_metrics_from_document,
)
from cid_insights_api.store import MySqlApiStore, _compiled_document_rows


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


def test_core_snapshot_uses_batched_upserts() -> None:
    class RecordingCursor:
        def __init__(self) -> None:
            self.executed: list[tuple[str, object | None]] = []
            self.batches: list[tuple[str, list[tuple[Any, ...]]]] = []

        def __enter__(self) -> RecordingCursor:
            return self

        def __exit__(self, *_args: object) -> None:
            return None

        def execute(self, query: str, values: object | None = None) -> None:
            self.executed.append((query, values))

        def executemany(self, query: str, values: list[tuple[Any, ...]]) -> None:
            self.batches.append((query, values))

    class RecordingConnection:
        def __init__(self) -> None:
            self.recording_cursor = RecordingCursor()

        def cursor(self) -> RecordingCursor:
            return self.recording_cursor

    snapshot = ParsedSourceSnapshot(
        source_snapshot_id="source-test",
        source_revision="a" * 40,
        parsed_at=datetime(2026, 9, 11, tzinfo=UTC),
        records=[
            SourceRecord(
                source_record_id="record-a1",
                source_snapshot_id="source-test",
                source_revision="a" * 40,
                source_id="source-a",
                source_path="source.md",
                source_board="board-a",
                archived_source=False,
                line_start=1,
                line_end=2,
                collected_on=date(2026, 9, 11),
                developer_id="developer-a1",
                developer_name="Developer",
                project_id="project-a1",
                project_name="Project",
                project_url="https://example.com/project",
                canonical_project_url="https://example.com/project",
                project_status=ProjectStatus.ACTIVE,
                project_description="Description",
                raw_markdown="raw",
            )
        ],
        issues=[
            SourceParseIssue(
                issue_id="issue-a1",
                source_id="source-a",
                source_path="source.md",
                line_number=3,
                severity=IssueSeverity.WARNING,
                code="test_issue",
                message="Issue",
                raw_markdown="raw issue",
            )
        ],
    )
    connection = RecordingConnection()

    upsert_core_snapshot(connection, snapshot)  # type: ignore[arg-type]

    cursor = connection.recording_cursor
    assert len(cursor.executed) == 4
    assert all(query.startswith("UPDATE ") for query, _values in cursor.executed)
    assert [len(values) for _query, values in cursor.batches] == [1, 1, 1, 1, 1]
    assert [
        table
        for table in (
            "core_developers",
            "core_projects",
            "core_project_versions",
            "core_source_records",
            "core_parse_issues",
        )
        if any(table in query for query, _values in cursor.batches)
    ] == [
        "core_developers",
        "core_projects",
        "core_project_versions",
        "core_source_records",
        "core_parse_issues",
    ]


def test_analytics_metrics_use_one_batched_upsert() -> None:
    class RecordingCursor:
        def __init__(self) -> None:
            self.executed: list[tuple[str, object | None]] = []
            self.batches: list[tuple[str, list[tuple[Any, ...]]]] = []

        def __enter__(self) -> RecordingCursor:
            return self

        def __exit__(self, *_args: object) -> None:
            return None

        def execute(self, query: str, values: object | None = None) -> None:
            self.executed.append((query, values))

        def executemany(self, query: str, values: list[tuple[Any, ...]]) -> None:
            self.batches.append((query, values))

    class RecordingConnection:
        def __init__(self) -> None:
            self.recording_cursor = RecordingCursor()

        def cursor(self) -> RecordingCursor:
            return self.recording_cursor

    connection = RecordingConnection()
    document = {
        "metrics": [
            {"metric_id": "project_count", "label": "项目数", "value": 2},
            {"metric_id": "coverage", "label": "覆盖率", "value": 0.5},
        ]
    }

    written = upsert_metrics_from_document(
        connection,  # type: ignore[arg-type]
        "analytics-test",
        "overview",
        document,
    )

    cursor = connection.recording_cursor
    assert written == 2
    assert cursor.executed == []
    assert len(cursor.batches) == 1
    assert "analytics_metrics" in cursor.batches[0][0]
    assert len(cursor.batches[0][1]) == 2


def test_analytics_submission_batches_all_repeated_row_families() -> None:
    source = inspect.getsource(MySqlApiStore.submit_analytics)

    assert source.count("cursor.execute(") == 3
    assert source.count("cursor.executemany(") == 11


def test_oversized_compiled_analytics_document_is_losslessly_fragmented() -> None:
    content = json.dumps(
        {
            "meta": {"schema_version": "1.0"},
            "observations": [{"index": index, "value": "x" * 20} for index in range(20)],
        },
        separators=(",", ":"),
    )

    rows = list(
        _compiled_document_rows(
            "analytics-test",
            "analytics.json",
            content,
            max_fragment_bytes=180,
        )
    )
    assert rows == list(
        _compiled_document_rows(
            "analytics-test",
            "analytics.json",
            content,
            parsed=json.loads(content),
            max_fragment_bytes=180,
        )
    )

    manifest = json.loads(rows[0][5])
    fragments = [json.loads(row[5]) for row in rows[1:]]
    assert rows[0][2] == "compiled_document_manifest"
    assert all(row[2] == "compiled_document_fragment" for row in rows[1:])
    assert manifest["fragment_count"] == len(fragments)
    assert manifest["source_sha256"] == hashlib.sha256(content.encode()).hexdigest()
    observation_items = [
        item
        for fragment in fragments
        if fragment["pointer"] == "/observations"
        for item in fragment.get("items", [])
    ]
    assert observation_items == json.loads(content)["observations"]


def test_web_release_document_batch_uses_set_lookup_and_batched_upsert() -> None:
    source = inspect.getsource(MySqlApiStore.submit_web_release_documents)

    assert source.count("cursor.execute(") == 1
    assert source.count("cursor.executemany(") == 1
    assert "source_path IN" in source
    assert "cursor.fetchall()" in source


def test_web_release_commit_reuses_content_addressed_blobs_and_maps_the_full_manifest() -> None:
    source = inspect.getsource(MySqlApiStore.submit_web_release)

    assert "FROM web_release_document_blobs" in source
    assert "available_hashes" in source
    assert "cursor.executemany(" in source
    assert "for item in manifest.files" in source
    assert "JOIN web_release_document_blobs b ON b.sha256=d.sha256" in source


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

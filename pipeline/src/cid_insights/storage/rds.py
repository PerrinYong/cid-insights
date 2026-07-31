from __future__ import annotations

import hashlib
import json
import os
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from psycopg import Connection, connect
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from cid_insights.contracts.files import (
    analysis_bundle_sha256,
    load_analysis_bundle,
)
from cid_insights.contracts.serving import ServingManifest
from cid_insights.contracts.source import ParsedSourceSnapshot, UpstreamSnapshot
from cid_insights.macro_insights import (
    MACRO_JOB_FILENAME,
    macro_bundle_sha256,
    validate_macro_insight_bundle,
)
from cid_insights.source_records import representative_source_records

MINIMUM_POSTGRESQL_VERSION = 160000
DEFAULT_MIGRATIONS_ROOT = Path(__file__).with_name("migrations")


class RdsConfigurationError(ValueError):
    """Raised when RDS environment configuration is incomplete or unsafe."""


@dataclass(frozen=True)
class RdsSettings:
    dsn: str
    sslmode: str = "verify-full"
    sslrootcert: Path | None = None
    connect_timeout_seconds: int = 10
    application_name: str = "cid-insights-pipeline"

    @classmethod
    def from_environment(cls) -> RdsSettings:
        dsn = os.environ.get("CID_RDS_DSN", "").strip()
        if not dsn:
            raise RdsConfigurationError("CID_RDS_DSN is required for RDS operations")
        sslmode = os.environ.get("CID_RDS_SSLMODE", "verify-full").strip().lower()
        allowed_ssl_modes = {
            "disable",
            "allow",
            "prefer",
            "require",
            "verify-ca",
            "verify-full",
        }
        if sslmode not in allowed_ssl_modes:
            raise RdsConfigurationError(f"unsupported CID_RDS_SSLMODE: {sslmode}")
        certificate_value = os.environ.get("CID_RDS_SSLROOTCERT", "").strip()
        certificate_path = Path(certificate_value) if certificate_value else None
        if certificate_path is not None and not certificate_path.is_file():
            raise RdsConfigurationError(f"CID_RDS_SSLROOTCERT does not exist: {certificate_path}")
        timeout_value = os.environ.get("CID_RDS_CONNECT_TIMEOUT_SECONDS", "10")
        try:
            connect_timeout_seconds = int(timeout_value)
        except ValueError as error:
            raise RdsConfigurationError(
                "CID_RDS_CONNECT_TIMEOUT_SECONDS must be an integer"
            ) from error
        if not 1 <= connect_timeout_seconds <= 120:
            raise RdsConfigurationError("CID_RDS_CONNECT_TIMEOUT_SECONDS must be between 1 and 120")
        return cls(
            dsn=dsn,
            sslmode=sslmode,
            sslrootcert=certificate_path,
            connect_timeout_seconds=connect_timeout_seconds,
        )

    def connection_arguments(self) -> dict[str, Any]:
        arguments: dict[str, Any] = {
            "sslmode": self.sslmode,
            "connect_timeout": self.connect_timeout_seconds,
            "application_name": self.application_name,
        }
        if self.sslrootcert is not None:
            arguments["sslrootcert"] = str(self.sslrootcert)
        return arguments


def rds_is_required() -> bool:
    value = os.environ.get("CID_RDS_REQUIRED", "false").strip().lower()
    if value in {"1", "true", "yes", "on"}:
        return True
    if value in {"0", "false", "no", "off", ""}:
        return False
    raise RdsConfigurationError("CID_RDS_REQUIRED must be true or false")


def rds_is_configured() -> bool:
    return bool(os.environ.get("CID_RDS_DSN", "").strip())


def _connect(settings: RdsSettings, *, autocommit: bool = False) -> Connection[Any]:
    return connect(
        settings.dsn,
        autocommit=autocommit,
        row_factory=dict_row,
        **settings.connection_arguments(),
    )


def _require_supported_postgresql(connection: Connection[Any]) -> int:
    row = connection.execute("SHOW server_version_num").fetchone()
    if row is None:
        raise RuntimeError("PostgreSQL did not return server_version_num")
    version = int(row["server_version_num"])
    if version < MINIMUM_POSTGRESQL_VERSION:
        raise RuntimeError(
            f"CID Insights requires PostgreSQL 16 or later; connected server reports {version}"
        )
    return version


def _migration_files(migrations_root: Path) -> list[Path]:
    migration_paths = sorted(migrations_root.glob("*.sql"))
    if not migration_paths:
        raise FileNotFoundError(f"no RDS migrations found in {migrations_root}")
    return migration_paths


def _migration_checksum(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def migrate_rds(
    settings: RdsSettings,
    *,
    migrations_root: Path = DEFAULT_MIGRATIONS_ROOT,
) -> dict[str, Any]:
    with _connect(settings, autocommit=True) as connection:
        server_version = _require_supported_postgresql(connection)
        connection.execute("CREATE SCHEMA IF NOT EXISTS cid_ops")
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS cid_ops.schema_migrations (
                version TEXT PRIMARY KEY,
                checksum CHAR(64) NOT NULL,
                applied_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
            )
            """
        )
        applied_rows = connection.execute(
            "SELECT version, checksum FROM cid_ops.schema_migrations"
        ).fetchall()
        applied = {row["version"]: row["checksum"] for row in applied_rows}
        newly_applied: list[str] = []
        for migration_path in _migration_files(migrations_root):
            version = migration_path.stem
            checksum = _migration_checksum(migration_path)
            previous_checksum = applied.get(version)
            if previous_checksum is not None:
                if previous_checksum != checksum:
                    raise RuntimeError(
                        f"applied RDS migration changed on disk: {migration_path.name}"
                    )
                continue
            with connection.transaction():
                connection.execute(migration_path.read_text(encoding="utf-8"))
                connection.execute(
                    """
                    INSERT INTO cid_ops.schema_migrations (version, checksum)
                    VALUES (%s, %s)
                    """,
                    (version, checksum),
                )
            newly_applied.append(version)
        return {
            "server_version_num": server_version,
            "applied_migration_count": len(applied) + len(newly_applied),
            "newly_applied": newly_applied,
        }


def _load_parsed_snapshot(path: Path) -> ParsedSourceSnapshot:
    return ParsedSourceSnapshot.model_validate_json(path.read_text(encoding="utf-8"))


def locate_upstream_snapshot(
    *,
    workspace_root: Path,
    source_snapshot_id: str,
    runs_root: Path,
) -> Path:
    candidates = sorted(
        runs_root.glob(f"*/input/source-snapshots/{source_snapshot_id}/snapshot.json")
    )
    if not candidates:
        raise FileNotFoundError(f"raw upstream snapshot is unavailable for {source_snapshot_id}")
    snapshots = [
        UpstreamSnapshot.model_validate_json(path.read_text(encoding="utf-8"))
        for path in candidates
    ]
    identities = {
        (
            snapshot.snapshot_id,
            snapshot.repository,
            snapshot.repository_url,
            snapshot.branch,
            snapshot.revision,
            tuple(
                sorted(
                    (
                        source_file.source_id,
                        source_file.source_path,
                        source_file.audience,
                        source_file.archived,
                        source_file.sha256,
                        source_file.byte_count,
                    )
                    for source_file in snapshot.files
                )
            ),
        )
        for snapshot in snapshots
    }
    if len(identities) != 1:
        raise ValueError(f"conflicting raw snapshot manifests found for {source_snapshot_id}")
    selected = candidates[-1]
    selected.resolve().relative_to(workspace_root.resolve())
    return selected


def _json(value: Any) -> Jsonb:
    if hasattr(value, "model_dump"):
        return Jsonb(value.model_dump(mode="json"))
    return Jsonb(value)


def _require_immutable_checksum(
    connection: Connection[Any],
    *,
    query: str,
    parameters: tuple[Any, ...],
    expected_checksum: str,
    label: str,
) -> None:
    row = connection.execute(query, parameters).fetchone()
    if row is not None and row["checksum"] != expected_checksum:
        raise ValueError(f"immutable RDS asset changed for {label}")


def _upsert_raw_snapshot(
    connection: Connection[Any],
    *,
    snapshot_manifest_path: Path,
) -> tuple[str, int]:
    snapshot = UpstreamSnapshot.model_validate_json(
        snapshot_manifest_path.read_text(encoding="utf-8")
    )
    manifest_checksum = hashlib.sha256(snapshot_manifest_path.read_bytes()).hexdigest()
    _require_immutable_checksum(
        connection,
        query=(
            "SELECT manifest_sha256 AS checksum "
            "FROM cid_raw.source_snapshots WHERE snapshot_id = %s"
        ),
        parameters=(snapshot.snapshot_id,),
        expected_checksum=manifest_checksum,
        label=snapshot.snapshot_id,
    )
    connection.execute(
        """
        INSERT INTO cid_raw.source_snapshots (
            snapshot_id, repository, repository_url, branch, revision,
            fetched_at, manifest_sha256, manifest
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (snapshot_id) DO UPDATE SET
            synced_at = clock_timestamp()
        """,
        (
            snapshot.snapshot_id,
            snapshot.repository,
            snapshot.repository_url,
            snapshot.branch,
            snapshot.revision,
            snapshot.fetched_at,
            manifest_checksum,
            _json(snapshot),
        ),
    )
    snapshot_root = snapshot_manifest_path.parent
    for source_file in snapshot.files:
        content_path = snapshot_root / source_file.storage_path
        content = content_path.read_bytes()
        if len(content) != source_file.byte_count:
            raise ValueError(f"raw byte_count mismatch: {content_path}")
        if hashlib.sha256(content).hexdigest() != source_file.sha256:
            raise ValueError(f"raw sha256 mismatch: {content_path}")
        _require_immutable_checksum(
            connection,
            query=(
                "SELECT sha256 AS checksum FROM cid_raw.source_files "
                "WHERE snapshot_id = %s AND source_id = %s"
            ),
            parameters=(snapshot.snapshot_id, source_file.source_id),
            expected_checksum=source_file.sha256,
            label=f"{snapshot.snapshot_id}/{source_file.source_id}",
        )
        connection.execute(
            """
            INSERT INTO cid_raw.source_files (
                snapshot_id, source_id, source_path, audience, archived,
                sha256, byte_count, content
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (snapshot_id, source_id) DO UPDATE SET
                synced_at = clock_timestamp()
            """,
            (
                snapshot.snapshot_id,
                source_file.source_id,
                source_file.source_path,
                source_file.audience,
                source_file.archived,
                source_file.sha256,
                source_file.byte_count,
                content,
            ),
        )
    return snapshot.snapshot_id, len(snapshot.files)


def _developer_payloads(snapshot: ParsedSourceSnapshot) -> dict[str, dict[str, Any]]:
    grouped: dict[str, list[Any]] = {}
    for record in snapshot.records:
        grouped.setdefault(record.developer_id, []).append(record)
    developers: dict[str, dict[str, Any]] = {}
    for developer_id, records in grouped.items():
        ordered = sorted(records, key=lambda record: record.source_record_id)
        developers[developer_id] = {
            "developer_id": developer_id,
            "name": ordered[0].developer_name,
            "location": next(
                (record.developer_location for record in ordered if record.developer_location),
                None,
            ),
            "github_url": next(
                (record.developer_github_url for record in ordered if record.developer_github_url),
                None,
            ),
            "links": sorted({link for record in ordered for link in record.developer_links}),
        }
    return developers


def upsert_core_snapshot(
    connection: Connection[Any],
    snapshot: ParsedSourceSnapshot,
) -> tuple[int, int, int, int]:
    developers = _developer_payloads(snapshot)
    connection.execute("UPDATE cid_core.developers SET is_current = FALSE")
    for developer in developers.values():
        connection.execute(
            """
            INSERT INTO cid_core.developers (
                developer_id, name, location, github_url, links, payload
            )
            VALUES (%s, %s, %s, %s, %s, %s)
            ON CONFLICT (developer_id) DO UPDATE SET
                name = EXCLUDED.name,
                location = EXCLUDED.location,
                github_url = EXCLUDED.github_url,
                links = EXCLUDED.links,
                payload = EXCLUDED.payload,
                is_current = TRUE,
                updated_at = clock_timestamp()
            """,
            (
                developer["developer_id"],
                developer["name"],
                developer["location"],
                developer["github_url"],
                _json(developer["links"]),
                _json(developer),
            ),
        )

    representatives = representative_source_records(snapshot)
    connection.execute("UPDATE cid_core.projects SET is_current = FALSE")
    records_by_project: dict[str, list[Any]] = {}
    for record in snapshot.records:
        records_by_project.setdefault(record.project_id, []).append(record)
    for project_id, representative in representatives.items():
        project_records = records_by_project[project_id]
        collected_dates = [record.collected_on for record in project_records if record.collected_on]
        attributes = {
            "source_record_ids": sorted(record.source_record_id for record in project_records),
            "source_boards": sorted({record.source_board for record in project_records}),
            "more_information_urls": sorted(
                {url for record in project_records for url in record.more_information_urls}
            ),
        }
        connection.execute(
            """
            INSERT INTO cid_core.projects (
                project_id, developer_id, name, canonical_url, primary_url,
                status, description, source_board, first_collected_on,
                source_snapshot_id, attributes, payload
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (project_id) DO UPDATE SET
                developer_id = EXCLUDED.developer_id,
                name = EXCLUDED.name,
                canonical_url = EXCLUDED.canonical_url,
                primary_url = EXCLUDED.primary_url,
                status = EXCLUDED.status,
                description = EXCLUDED.description,
                source_board = EXCLUDED.source_board,
                first_collected_on = EXCLUDED.first_collected_on,
                source_snapshot_id = EXCLUDED.source_snapshot_id,
                attributes = EXCLUDED.attributes,
                payload = EXCLUDED.payload,
                is_current = TRUE,
                updated_at = clock_timestamp()
            """,
            (
                project_id,
                representative.developer_id,
                representative.project_name,
                representative.canonical_project_url,
                representative.project_url,
                representative.project_status.value,
                representative.project_description,
                representative.source_board,
                min(collected_dates) if collected_dates else None,
                snapshot.source_snapshot_id,
                _json(attributes),
                _json(representative),
            ),
        )

    for record in snapshot.records:
        connection.execute(
            """
            INSERT INTO cid_core.source_records (
                source_record_id, snapshot_id, project_id, developer_id,
                source_revision, source_id, source_path, source_board,
                line_start, line_end, collected_on, raw_markdown, payload
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (snapshot_id, source_record_id) DO UPDATE SET
                project_id = EXCLUDED.project_id,
                developer_id = EXCLUDED.developer_id,
                payload = EXCLUDED.payload,
                synced_at = clock_timestamp()
            """,
            (
                record.source_record_id,
                snapshot.source_snapshot_id,
                record.project_id,
                record.developer_id,
                record.source_revision,
                record.source_id,
                record.source_path,
                record.source_board,
                record.line_start,
                record.line_end,
                record.collected_on,
                record.raw_markdown,
                _json(record),
            ),
        )

    for issue in snapshot.issues:
        connection.execute(
            """
            INSERT INTO cid_core.parse_issues (
                issue_id, snapshot_id, source_id, source_path, line_number,
                severity, code, message, raw_markdown, payload
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (snapshot_id, issue_id) DO UPDATE SET
                severity = EXCLUDED.severity,
                code = EXCLUDED.code,
                message = EXCLUDED.message,
                payload = EXCLUDED.payload,
                synced_at = clock_timestamp()
            """,
            (
                issue.issue_id,
                snapshot.source_snapshot_id,
                issue.source_id,
                issue.source_path,
                issue.line_number,
                issue.severity.value,
                issue.code,
                issue.message,
                issue.raw_markdown,
                _json(issue),
            ),
        )
    return len(developers), len(representatives), len(snapshot.records), len(snapshot.issues)


def _relative_path(path: Path, workspace_root: Path) -> str:
    try:
        return path.resolve().relative_to(workspace_root.resolve()).as_posix()
    except ValueError:
        return str(path.resolve())


def _analysis_directories(analysis_root: Path) -> list[Path]:
    return sorted(
        path.parent for path in analysis_root.glob("project-*/analysis-*/project-analysis.json")
    )


def _upsert_analyses(
    connection: Connection[Any],
    *,
    workspace_root: Path,
    analysis_root: Path,
) -> tuple[int, int]:
    loaded: list[tuple[Path, Any]] = [
        (directory, load_analysis_bundle(directory))
        for directory in _analysis_directories(analysis_root)
    ]
    bundles_by_id = {bundle.analysis.analysis_id: bundle for _, bundle in loaded}
    latest_by_project: dict[str, str] = {}
    for _, bundle in loaded:
        current_id = latest_by_project.get(bundle.analysis.project_id)
        if current_id is None:
            latest_by_project[bundle.analysis.project_id] = bundle.analysis.analysis_id
            continue
        current_bundle = bundles_by_id[current_id]
        if (
            bundle.analysis.analyzed_at,
            bundle.analysis.analysis_id,
        ) > (
            current_bundle.analysis.analyzed_at,
            current_bundle.analysis.analysis_id,
        ):
            latest_by_project[bundle.analysis.project_id] = bundle.analysis.analysis_id

    connection.execute("UPDATE cid_insight.project_analyses SET is_current = FALSE")
    evidence_count = 0
    for directory, bundle in loaded:
        analysis = bundle.analysis
        run = bundle.run
        bundle_checksum = analysis_bundle_sha256(directory)
        if bundle_checksum is None:
            raise ValueError(f"analysis bundle is incomplete: {directory}")
        _require_immutable_checksum(
            connection,
            query=(
                "SELECT bundle_sha256 AS checksum "
                "FROM cid_insight.project_analyses WHERE analysis_id = %s"
            ),
            parameters=(analysis.analysis_id,),
            expected_checksum=bundle_checksum,
            label=analysis.analysis_id,
        )
        execution_payload = (
            bundle.execution.model_dump(mode="json") if bundle.execution is not None else None
        )
        source_snapshot_payload = (
            bundle.source_snapshots.model_dump(mode="json")
            if bundle.source_snapshots is not None
            else None
        )
        connection.execute(
            """
            INSERT INTO cid_insight.project_analyses (
                analysis_id, project_id, analyzed_at, agent, model,
                execution_surface, reasoning_effort, prompt_version,
                analysis_schema_version, taxonomy_version, source_fingerprint,
                status, analysis_confidence, evidence_coverage, bundle_sha256,
                artifact_path, analysis, evidence, agent_run, analysis_job,
                execution, source_snapshots, research_attempts,
                review_resolution, brief_markdown, is_current
            )
            VALUES (
                %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
                %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
            )
            ON CONFLICT (analysis_id) DO UPDATE SET
                status = EXCLUDED.status,
                analysis_confidence = EXCLUDED.analysis_confidence,
                evidence_coverage = EXCLUDED.evidence_coverage,
                bundle_sha256 = EXCLUDED.bundle_sha256,
                analysis = EXCLUDED.analysis,
                evidence = EXCLUDED.evidence,
                agent_run = EXCLUDED.agent_run,
                analysis_job = EXCLUDED.analysis_job,
                execution = EXCLUDED.execution,
                source_snapshots = EXCLUDED.source_snapshots,
                research_attempts = EXCLUDED.research_attempts,
                review_resolution = EXCLUDED.review_resolution,
                brief_markdown = EXCLUDED.brief_markdown,
                is_current = EXCLUDED.is_current,
                synced_at = clock_timestamp()
            """,
            (
                analysis.analysis_id,
                analysis.project_id,
                analysis.analyzed_at,
                run.agent,
                run.model,
                run.execution_surface,
                run.reasoning_effort,
                run.prompt_version,
                run.analysis_schema_version,
                run.taxonomy_version,
                run.source_fingerprint,
                run.status,
                analysis.quality.analysis_confidence,
                analysis.quality.evidence_coverage,
                bundle_checksum,
                _relative_path(directory, workspace_root),
                _json(analysis),
                _json(bundle.evidence),
                _json(run),
                _json(bundle.job) if bundle.job is not None else None,
                Jsonb(execution_payload) if execution_payload is not None else None,
                Jsonb(source_snapshot_payload) if source_snapshot_payload is not None else None,
                _json(bundle.research_attempts) if bundle.research_attempts is not None else None,
                _json(bundle.review_resolution) if bundle.review_resolution is not None else None,
                directory.joinpath("project-brief.md").read_text(encoding="utf-8"),
                latest_by_project[analysis.project_id] == analysis.analysis_id,
            ),
        )
        connection.execute(
            "DELETE FROM cid_insight.evidence_items WHERE analysis_id = %s",
            (analysis.analysis_id,),
        )
        for evidence in bundle.evidence.evidence:
            connection.execute(
                """
                INSERT INTO cid_insight.evidence_items (
                    analysis_id, evidence_id, source_type, source_url,
                    source_snapshot_id, accessed_at, strength, supports,
                    excerpt, payload
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    analysis.analysis_id,
                    evidence.evidence_id,
                    evidence.source_type,
                    str(evidence.source_url),
                    evidence.source_snapshot_id,
                    evidence.accessed_at,
                    evidence.strength.value,
                    _json(evidence.supports),
                    evidence.excerpt,
                    _json(evidence),
                ),
            )
            evidence_count += 1
        connection.execute(
            """
            DELETE FROM cid_insight.evidence_source_snapshots
            WHERE analysis_id = %s
            """,
            (analysis.analysis_id,),
        )
        if bundle.source_snapshots is not None:
            snapshots_by_id = {
                snapshot.snapshot_id: snapshot for snapshot in bundle.source_snapshots.snapshots
            }
            for snapshot_id, source_snapshot in snapshots_by_id.items():
                content = (directory / source_snapshot.content_path).read_bytes()
                connection.execute(
                    """
                    INSERT INTO cid_insight.evidence_source_snapshots (
                        analysis_id, snapshot_id, source_url, captured_at,
                        content_format, content_sha256, byte_count, truncated,
                        content, payload
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        analysis.analysis_id,
                        snapshot_id,
                        str(source_snapshot.source_url),
                        source_snapshot.captured_at,
                        source_snapshot.content_format,
                        source_snapshot.content_sha256,
                        source_snapshot.byte_count,
                        source_snapshot.truncated,
                        content,
                        _json(source_snapshot),
                    ),
                )
    return len(loaded), evidence_count


def _document_identity(path: str) -> tuple[str, str]:
    document_path = Path(path)
    if document_path.parts[0] == "projects":
        return "project_detail", document_path.stem
    return document_path.stem.replace("-", "_"), "root"


def upsert_metrics_from_document(
    connection: Connection[Any],
    *,
    data_version: str,
    document_type: str,
    payload: dict[str, Any],
) -> int:
    metrics = payload.get("metrics")
    if not isinstance(metrics, list):
        return 0
    inserted = 0
    for metric in metrics:
        if not isinstance(metric, dict) or not isinstance(metric.get("metric_id"), str):
            continue
        connection.execute(
            """
            INSERT INTO cid_analytics.metric_snapshots (
                data_version, namespace, metric_id, label, value, numerator,
                denominator, unit, dimensions, payload
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, '{}'::jsonb, %s)
            ON CONFLICT (data_version, namespace, metric_id, dimensions)
            DO UPDATE SET
                label = EXCLUDED.label,
                value = EXCLUDED.value,
                numerator = EXCLUDED.numerator,
                denominator = EXCLUDED.denominator,
                unit = EXCLUDED.unit,
                payload = EXCLUDED.payload
            """,
            (
                data_version,
                document_type,
                metric["metric_id"],
                metric.get("label", metric["metric_id"]),
                metric.get("value"),
                metric.get("numerator"),
                metric.get("denominator"),
                metric.get("unit", "unknown"),
                _json(metric),
            ),
        )
        inserted += 1
    return inserted


def _upsert_publication(
    connection: Connection[Any],
    *,
    serving_manifest_path: Path,
) -> tuple[str, int, int, int]:
    manifest = ServingManifest.model_validate_json(
        serving_manifest_path.read_text(encoding="utf-8")
    )
    manifest_checksum = hashlib.sha256(serving_manifest_path.read_bytes()).hexdigest()
    version_root = serving_manifest_path.parent
    _require_immutable_checksum(
        connection,
        query=(
            "SELECT manifest_sha256 AS checksum "
            "FROM cid_analytics.publication_versions WHERE data_version = %s"
        ),
        parameters=(manifest.data_version,),
        expected_checksum=manifest_checksum,
        label=manifest.data_version,
    )
    connection.execute("UPDATE cid_analytics.publication_versions SET is_current = FALSE")
    connection.execute(
        """
        INSERT INTO cid_analytics.publication_versions (
            data_version, generated_at, manifest_sha256, manifest, is_current
        )
        VALUES (%s, %s, %s, %s, TRUE)
        ON CONFLICT (data_version) DO UPDATE SET
            is_current = TRUE,
            synced_at = clock_timestamp()
        """,
        (
            manifest.data_version,
            manifest.generated_at,
            manifest_checksum,
            _json(manifest),
        ),
    )
    connection.execute(
        "DELETE FROM cid_analytics.metric_snapshots WHERE data_version = %s",
        (manifest.data_version,),
    )
    connection.execute(
        "DELETE FROM cid_analytics.insight_candidates WHERE data_version = %s",
        (manifest.data_version,),
    )
    document_count = 0
    metric_count = 0
    insight_count = 0
    for serving_file in manifest.files:
        file_path = version_root / serving_file.path
        content = file_path.read_bytes()
        if len(content) != serving_file.byte_count:
            raise ValueError(f"serving byte_count mismatch: {file_path}")
        if hashlib.sha256(content).hexdigest() != serving_file.sha256:
            raise ValueError(f"serving sha256 mismatch: {file_path}")
        payload = json.loads(content)
        document_type, document_key = _document_identity(serving_file.path)
        _require_immutable_checksum(
            connection,
            query=(
                "SELECT sha256 AS checksum "
                "FROM cid_analytics.publication_documents "
                "WHERE data_version = %s AND document_type = %s AND document_key = %s"
            ),
            parameters=(manifest.data_version, document_type, document_key),
            expected_checksum=serving_file.sha256,
            label=f"{manifest.data_version}/{serving_file.path}",
        )
        connection.execute(
            """
            INSERT INTO cid_analytics.publication_documents (
                data_version, document_type, document_key, source_path,
                sha256, byte_count, payload
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (data_version, document_type, document_key)
            DO UPDATE SET
                synced_at = clock_timestamp()
            """,
            (
                manifest.data_version,
                document_type,
                document_key,
                serving_file.path,
                serving_file.sha256,
                serving_file.byte_count,
                Jsonb(payload),
            ),
        )
        document_count += 1
        metric_count += upsert_metrics_from_document(
            connection,
            data_version=manifest.data_version,
            document_type=document_type,
            payload=payload,
        )
        if document_type == "analytics":
            for candidate in payload.get("insight_candidates", []):
                canonical = json.dumps(
                    candidate,
                    ensure_ascii=False,
                    sort_keys=True,
                    separators=(",", ":"),
                )
                candidate_id = (
                    "insight-" + hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:24]
                )
                connection.execute(
                    """
                    INSERT INTO cid_analytics.insight_candidates (
                        data_version, insight_id, insight_type, subject,
                        strength, payload
                    )
                    VALUES (%s, %s, %s, %s, %s, %s)
                    """,
                    (
                        manifest.data_version,
                        candidate_id,
                        candidate.get("insight_type", "unknown"),
                        Jsonb(candidate.get("subject", {})),
                        candidate.get("strength", "unknown"),
                        Jsonb(candidate),
                    ),
                )
                insight_count += 1
    return manifest.data_version, document_count, metric_count, insight_count


def _upsert_macro_insights(
    connection: Connection[Any],
    *,
    workspace_root: Path,
    macro_insight_root: Path,
) -> int:
    if not macro_insight_root.is_dir():
        return 0
    loaded = []
    for directory in sorted(path for path in macro_insight_root.iterdir() if path.is_dir()):
        job_path = directory / MACRO_JOB_FILENAME
        if not job_path.is_file():
            continue
        bundle = validate_macro_insight_bundle(
            repository_root=workspace_root,
            job_path=job_path,
            output_directory=directory,
        )
        loaded.append((directory, bundle))

    latest_by_scope: dict[tuple[str, str | None], tuple[datetime, str]] = {}
    for _, bundle in loaded:
        scope = (bundle.report.report_type, bundle.report.topic)
        candidate = (bundle.report.generated_at, bundle.report.report_id)
        current = latest_by_scope.get(scope)
        if current is None or candidate > current:
            latest_by_scope[scope] = candidate

    connection.execute("UPDATE cid_analytics.macro_insight_reports SET is_current = FALSE")
    for directory, bundle in loaded:
        job = bundle.job
        report = bundle.report
        run = bundle.run
        job_checksum = hashlib.sha256(
            directory.joinpath(MACRO_JOB_FILENAME).read_bytes()
        ).hexdigest()
        bundle_checksum = macro_bundle_sha256(directory)
        _require_immutable_checksum(
            connection,
            query=(
                "SELECT job_sha256 AS checksum "
                "FROM cid_analytics.macro_insight_jobs WHERE macro_job_id = %s"
            ),
            parameters=(job.macro_job_id,),
            expected_checksum=job_checksum,
            label=job.macro_job_id,
        )
        _require_immutable_checksum(
            connection,
            query=(
                "SELECT bundle_sha256 AS checksum "
                "FROM cid_analytics.macro_insight_reports WHERE report_id = %s"
            ),
            parameters=(report.report_id,),
            expected_checksum=bundle_checksum,
            label=report.report_id,
        )
        artifact_path = _relative_path(directory, workspace_root)
        connection.execute(
            """
            INSERT INTO cid_analytics.macro_insight_jobs (
                macro_job_id, report_id, data_version, report_type,
                period_start, period_end, topic, prompt_version,
                report_schema_version, taxonomy_version,
                quality_policy_version, triggered_via, requested_at,
                job_sha256, artifact_path, payload
            )
            VALUES (
                %s, %s, %s, %s, %s, %s, %s, %s,
                %s, %s, %s, %s, %s, %s, %s, %s
            )
            ON CONFLICT (macro_job_id) DO UPDATE SET
                synced_at = clock_timestamp()
            """,
            (
                job.macro_job_id,
                job.report_id,
                job.data_version,
                job.report_type,
                job.period_start,
                job.period_end,
                job.topic,
                job.prompt_version,
                job.report_schema_version,
                job.taxonomy_version,
                job.quality_policy_version,
                job.triggered_via,
                job.requested_at,
                job_checksum,
                artifact_path,
                _json(job),
            ),
        )
        scope = (report.report_type, report.topic)
        connection.execute(
            """
            INSERT INTO cid_analytics.macro_insight_reports (
                report_id, macro_job_id, data_version, report_type,
                period_start, period_end, topic, generated_at, agent, model,
                execution_surface, reasoning_effort, prompt_version,
                report_schema_version, review_status, bundle_sha256,
                artifact_path, report, metric_evidence, agent_run,
                report_markdown, is_current
            )
            VALUES (
                %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
                %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
            )
            ON CONFLICT (report_id) DO UPDATE SET
                review_status = EXCLUDED.review_status,
                is_current = EXCLUDED.is_current,
                synced_at = clock_timestamp()
            """,
            (
                report.report_id,
                job.macro_job_id,
                report.data_version,
                report.report_type,
                report.period_start,
                report.period_end,
                report.topic,
                report.generated_at,
                run.agent,
                run.model,
                run.execution_surface,
                run.reasoning_effort,
                run.prompt_version,
                run.report_schema_version,
                report.review_status,
                bundle_checksum,
                artifact_path,
                _json(report),
                _json(bundle.evidence),
                _json(run),
                directory.joinpath("macro-report.md").read_text(encoding="utf-8"),
                latest_by_scope[scope] == (report.generated_at, report.report_id),
            ),
        )
    return len(loaded)


def synchronize_rds(
    settings: RdsSettings,
    *,
    workspace_root: Path = Path("."),
    parsed_snapshot_path: Path = Path("data/current/source-snapshot.json"),
    runs_root: Path = Path("data/runs"),
    analysis_root: Path = Path("data/analysis-artifacts"),
    macro_insight_root: Path = Path("data/macro-insights"),
    serving_manifest_path: Path | None = None,
) -> dict[str, Any]:
    workspace_root = workspace_root.resolve()
    parsed_snapshot_path = (
        parsed_snapshot_path
        if parsed_snapshot_path.is_absolute()
        else workspace_root / parsed_snapshot_path
    )
    runs_root = runs_root if runs_root.is_absolute() else workspace_root / runs_root
    analysis_root = analysis_root if analysis_root.is_absolute() else workspace_root / analysis_root
    macro_insight_root = (
        macro_insight_root
        if macro_insight_root.is_absolute()
        else workspace_root / macro_insight_root
    )
    if serving_manifest_path is not None and not serving_manifest_path.is_absolute():
        serving_manifest_path = workspace_root / serving_manifest_path
    parsed_snapshot = _load_parsed_snapshot(parsed_snapshot_path)
    raw_manifest_path = locate_upstream_snapshot(
        workspace_root=workspace_root,
        source_snapshot_id=parsed_snapshot.source_snapshot_id,
        runs_root=runs_root,
    )
    if serving_manifest_path is None:
        pointer = json.loads(
            workspace_root.joinpath("data/serving/current.json").read_text(encoding="utf-8")
        )
        serving_manifest_path = workspace_root / "data/serving" / pointer["manifest_path"]

    migrate_rds(settings)
    sync_id = str(uuid.uuid4())
    started_at = datetime.now(UTC)
    with _connect(settings, autocommit=True) as connection:
        _require_supported_postgresql(connection)
        connection.execute(
            """
            INSERT INTO cid_ops.sync_runs (
                sync_id, started_at, status, source_snapshot_id
            )
            VALUES (%s, %s, 'running', %s)
            """,
            (sync_id, started_at, parsed_snapshot.source_snapshot_id),
        )
        try:
            with connection.transaction():
                source_snapshot_id, source_file_count = _upsert_raw_snapshot(
                    connection,
                    snapshot_manifest_path=raw_manifest_path,
                )
                (
                    developer_count,
                    project_count,
                    source_record_count,
                    parse_issue_count,
                ) = upsert_core_snapshot(connection, parsed_snapshot)
                analysis_count, evidence_count = _upsert_analyses(
                    connection,
                    workspace_root=workspace_root,
                    analysis_root=analysis_root,
                )
                (
                    data_version,
                    publication_document_count,
                    metric_count,
                    insight_candidate_count,
                ) = _upsert_publication(
                    connection,
                    serving_manifest_path=serving_manifest_path,
                )
                macro_insight_count = _upsert_macro_insights(
                    connection,
                    workspace_root=workspace_root,
                    macro_insight_root=macro_insight_root,
                )
            counts = {
                "source_files": source_file_count,
                "developers": developer_count,
                "projects": project_count,
                "source_records": source_record_count,
                "parse_issues": parse_issue_count,
                "analyses": analysis_count,
                "evidence_items": evidence_count,
                "publication_documents": publication_document_count,
                "metrics": metric_count,
                "insight_candidates": insight_candidate_count,
                "macro_insights": macro_insight_count,
            }
            connection.execute(
                """
                UPDATE cid_ops.sync_runs SET
                    completed_at = clock_timestamp(),
                    status = 'succeeded',
                    source_snapshot_id = %s,
                    data_version = %s,
                    counts = %s
                WHERE sync_id = %s
                """,
                (source_snapshot_id, data_version, Jsonb(counts), sync_id),
            )
            return {
                "sync_id": sync_id,
                "source_snapshot_id": source_snapshot_id,
                "data_version": data_version,
                "counts": counts,
            }
        except Exception as error:
            connection.execute(
                """
                UPDATE cid_ops.sync_runs SET
                    completed_at = clock_timestamp(),
                    status = 'failed',
                    error_message = %s
                WHERE sync_id = %s
                """,
                (str(error)[:2000], sync_id),
            )
            raise


def inspect_rds(settings: RdsSettings) -> dict[str, Any]:
    with _connect(settings, autocommit=True) as connection:
        server_version = _require_supported_postgresql(connection)
        migration_count = connection.execute(
            "SELECT count(*) AS count FROM cid_ops.schema_migrations"
        ).fetchone()["count"]
        current_publication = connection.execute(
            """
            SELECT data_version, generated_at
            FROM cid_analytics.publication_versions
            WHERE is_current
            """
        ).fetchone()
        table_counts: dict[str, int] = {}
        for table_name in (
            "cid_raw.source_snapshots",
            "cid_raw.source_files",
            "cid_core.developers",
            "cid_core.projects",
            "cid_core.source_records",
            "cid_insight.project_analyses",
            "cid_insight.evidence_items",
            "cid_analytics.publication_versions",
            "cid_analytics.publication_documents",
            "cid_analytics.metric_snapshots",
            "cid_analytics.insight_candidates",
            "cid_analytics.macro_insight_jobs",
            "cid_analytics.macro_insight_reports",
            "cid_ops.api_submissions",
        ):
            table_counts[table_name] = connection.execute(
                f"SELECT count(*) AS count FROM {table_name}"
            ).fetchone()["count"]
        return {
            "server_version_num": server_version,
            "migration_count": migration_count,
            "current_publication": current_publication,
            "table_counts": table_counts,
        }

from __future__ import annotations

import hashlib
import json
import os
import re
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, unquote, urlparse

import pymysql
from pymysql.cursors import DictCursor

from cid_insights.contracts.source import ParsedSourceSnapshot, UpstreamSnapshot

MINIMUM_MYSQL_VERSION = (8, 0)
DEFAULT_MIGRATIONS_ROOT = Path(__file__).with_name("migrations")


class RdsConfigurationError(ValueError):
    """Raised when the Alibaba Cloud RDS MySQL configuration is invalid."""


@dataclass(frozen=True)
class RdsSettings:
    """Connection settings retained under the stable RDS-facing public name."""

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
        parsed = urlparse(dsn)
        if parsed.scheme not in {"mysql", "mysql+pymysql"}:
            raise RdsConfigurationError("CID_RDS_DSN must use mysql:// or mysql+pymysql://")
        if not parsed.hostname or not parsed.path.strip("/"):
            raise RdsConfigurationError("CID_RDS_DSN must include a host and database name")
        sslmode = os.environ.get("CID_RDS_SSLMODE", "verify-full").strip().lower()
        if sslmode not in {"disable", "require", "verify-ca", "verify-full"}:
            raise RdsConfigurationError(f"unsupported CID_RDS_SSLMODE: {sslmode}")
        certificate_value = os.environ.get("CID_RDS_SSLROOTCERT", "").strip()
        certificate_path = Path(certificate_value) if certificate_value else None
        if certificate_path is not None and not certificate_path.is_file():
            raise RdsConfigurationError(f"CID_RDS_SSLROOTCERT does not exist: {certificate_path}")
        try:
            timeout = int(os.environ.get("CID_RDS_CONNECT_TIMEOUT_SECONDS", "10"))
        except ValueError as error:
            raise RdsConfigurationError(
                "CID_RDS_CONNECT_TIMEOUT_SECONDS must be an integer"
            ) from error
        if not 1 <= timeout <= 120:
            raise RdsConfigurationError("CID_RDS_CONNECT_TIMEOUT_SECONDS must be between 1 and 120")
        return cls(
            dsn=dsn,
            sslmode=sslmode,
            sslrootcert=certificate_path,
            connect_timeout_seconds=timeout,
        )

    def connection_arguments(self) -> dict[str, Any]:
        parsed = urlparse(self.dsn)
        query = parse_qs(parsed.query)
        arguments: dict[str, Any] = {
            "host": parsed.hostname,
            "port": parsed.port or 3306,
            "user": unquote(parsed.username or ""),
            "password": unquote(parsed.password or ""),
            "database": unquote(parsed.path.lstrip("/")),
            "charset": query.get("charset", ["utf8mb4"])[0],
            "connect_timeout": self.connect_timeout_seconds,
            "cursorclass": DictCursor,
            "autocommit": False,
        }
        if self.sslmode != "disable":
            ssl: dict[str, Any] = {"check_hostname": self.sslmode == "verify-full"}
            if self.sslrootcert is not None:
                ssl["ca"] = str(self.sslrootcert)
            arguments["ssl"] = ssl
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


@contextmanager
def mysql_connection(settings: RdsSettings) -> Iterator[pymysql.Connection]:
    connection = pymysql.connect(**settings.connection_arguments())
    try:
        yield connection
    finally:
        connection.close()


def _mysql_version(connection: pymysql.Connection) -> str:
    with connection.cursor() as cursor:
        cursor.execute("SELECT VERSION() AS version")
        row = cursor.fetchone()
    if row is None:
        raise RuntimeError("MySQL did not return a server version")
    version = str(row["version"])
    match = re.match(r"^(\d+)\.(\d+)", version)
    if match is None or tuple(map(int, match.groups())) < MINIMUM_MYSQL_VERSION:
        raise RuntimeError(f"CID Insights requires MySQL 8.0 or later; server reports {version}")
    return version


def _migration_files(migrations_root: Path) -> list[Path]:
    paths = sorted(migrations_root.glob("*.sql"))
    if not paths:
        raise FileNotFoundError(f"no RDS migrations found in {migrations_root}")
    return paths


def _sql_statements(script: str) -> list[str]:
    """Split simple migration SQL; migrations intentionally contain no procedures."""
    statements: list[str] = []
    buffer: list[str] = []
    for line in script.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("--"):
            continue
        buffer.append(line)
        if stripped.endswith(";"):
            statements.append("\n".join(buffer).rstrip().removesuffix(";"))
            buffer = []
    if buffer:
        statements.append("\n".join(buffer))
    return statements


def migrate_rds(
    settings: RdsSettings,
    *,
    migrations_root: Path = DEFAULT_MIGRATIONS_ROOT,
) -> dict[str, Any]:
    with mysql_connection(settings) as connection:
        server_version = _mysql_version(connection)
        with connection.cursor() as cursor:
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS ops_schema_migrations (
                    version VARCHAR(160) CHARACTER SET ascii PRIMARY KEY,
                    checksum CHAR(64) CHARACTER SET ascii NOT NULL,
                    applied_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                """
            )
            cursor.execute("SELECT version, checksum FROM ops_schema_migrations")
            applied = {row["version"]: row["checksum"] for row in cursor.fetchall()}
        connection.commit()
        newly_applied: list[str] = []
        for migration_path in _migration_files(migrations_root):
            version = migration_path.stem
            checksum = hashlib.sha256(migration_path.read_bytes()).hexdigest()
            if version in applied:
                if applied[version] != checksum:
                    raise RuntimeError(f"applied RDS migration changed: {migration_path.name}")
                continue
            try:
                with connection.cursor() as cursor:
                    for statement in _sql_statements(migration_path.read_text(encoding="utf-8")):
                        cursor.execute(statement)
                    cursor.execute(
                        "INSERT INTO ops_schema_migrations (version, checksum) VALUES (%s, %s)",
                        (version, checksum),
                    )
                connection.commit()
            except Exception:
                connection.rollback()
                raise
            newly_applied.append(version)
        return {
            "server_version": server_version,
            "applied_migration_count": len(applied) + len(newly_applied),
            "newly_applied": newly_applied,
        }


def locate_upstream_snapshot(
    *,
    workspace_root: Path,
    source_snapshot_id: str,
    runs_root: Path,
) -> Path:
    del workspace_root  # Retained in the stable call signature.
    candidates = sorted(
        runs_root.glob(f"*/input/source-snapshots/{source_snapshot_id}/snapshot.json")
    )
    if not candidates:
        raise FileNotFoundError(f"raw upstream snapshot is unavailable for {source_snapshot_id}")
    snapshots = [
        UpstreamSnapshot.model_validate_json(path.read_text(encoding="utf-8"))
        for path in candidates
    ]
    fingerprints = set()
    for snapshot in snapshots:
        identity = snapshot.model_dump(mode="json")
        identity.pop("fetched_at", None)
        fingerprints.add(
            hashlib.sha256(json.dumps(identity, sort_keys=True).encode("utf-8")).hexdigest()
        )
    if len(fingerprints) != 1:
        raise ValueError(f"conflicting raw snapshots found for {source_snapshot_id}")
    return candidates[-1]


def _json_text(value: Any) -> str:
    if hasattr(value, "model_dump"):
        value = value.model_dump(mode="json")
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        default=lambda item: (
            item.model_dump(mode="json") if hasattr(item, "model_dump") else str(item)
        ),
    )


def _payload_sha256(value: Any) -> str:
    return hashlib.sha256(_json_text(value).encode("utf-8")).hexdigest()


def _naive_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value
    return value.astimezone(UTC).replace(tzinfo=None)


def upsert_core_snapshot(connection: pymysql.Connection, snapshot: ParsedSourceSnapshot) -> None:
    developers: dict[str, dict[str, Any]] = {}
    projects: dict[str, dict[str, Any]] = {}
    for record in snapshot.records:
        developers[record.developer_id] = {
            "developer_id": record.developer_id,
            "name": record.developer_name,
            "location": record.developer_location,
            "github_url": record.developer_github_url,
            "links": record.developer_links,
        }
        project = projects.setdefault(
            record.project_id,
            {
                "project_id": record.project_id,
                "developer_id": record.developer_id,
                "name": record.project_name,
                "canonical_url": record.canonical_project_url,
                "primary_url": record.project_url,
                "lifecycle_status": record.project_status.value,
                "description": record.project_description,
                "source_board": record.source_board,
                "first_collected_on": record.collected_on,
                "source_snapshot_id": snapshot.source_snapshot_id,
                "attributes": {"source_boards": [], "more_information_urls": []},
            },
        )
        project["attributes"]["source_boards"].append(record.source_board)
        project["attributes"]["more_information_urls"].extend(record.more_information_urls)
        if record.collected_on and (
            project["first_collected_on"] is None
            or record.collected_on < project["first_collected_on"]
        ):
            project["first_collected_on"] = record.collected_on

    with connection.cursor() as cursor:
        cursor.execute("UPDATE core_developers SET is_current = FALSE")
        cursor.execute("UPDATE core_projects SET is_current = FALSE")
        cursor.execute("UPDATE core_source_records SET is_current = FALSE")
        cursor.execute("UPDATE core_parse_issues SET is_current = FALSE")
        for developer in developers.values():
            payload = _json_text(developer)
            cursor.execute(
                """
                INSERT INTO core_developers
                    (developer_id, name, location, github_url, links, payload, payload_sha256)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE name=VALUES(name), location=VALUES(location),
                    github_url=VALUES(github_url), links=VALUES(links), payload=VALUES(payload),
                    payload_sha256=VALUES(payload_sha256), is_current=TRUE,
                    updated_at=CURRENT_TIMESTAMP(6)
                """,
                (
                    developer["developer_id"],
                    developer["name"],
                    developer["location"],
                    developer["github_url"],
                    _json_text(developer["links"]),
                    payload,
                    hashlib.sha256(payload.encode()).hexdigest(),
                ),
            )
        for project in projects.values():
            project["attributes"]["source_boards"] = sorted(
                set(project["attributes"]["source_boards"])
            )
            project["attributes"]["more_information_urls"] = sorted(
                set(project["attributes"]["more_information_urls"])
            )
            payload = _json_text(project)
            checksum = hashlib.sha256(payload.encode()).hexdigest()
            values = (
                project["project_id"],
                project["developer_id"],
                project["name"],
                project["canonical_url"],
                project["primary_url"],
                project["lifecycle_status"],
                project["description"],
                project["source_board"],
                project["first_collected_on"],
                snapshot.source_snapshot_id,
                _json_text(project["attributes"]),
                payload,
                checksum,
            )
            cursor.execute(
                """
                INSERT INTO core_projects
                    (project_id, developer_id, name, canonical_url, primary_url,
                     lifecycle_status, description, source_board, first_collected_on,
                     source_snapshot_id, attributes, payload, payload_sha256)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                ON DUPLICATE KEY UPDATE developer_id=VALUES(developer_id), name=VALUES(name),
                    canonical_url=VALUES(canonical_url), primary_url=VALUES(primary_url),
                    lifecycle_status=VALUES(lifecycle_status), description=VALUES(description),
                    source_board=VALUES(source_board),
                    first_collected_on=VALUES(first_collected_on),
                    source_snapshot_id=VALUES(source_snapshot_id), attributes=VALUES(attributes),
                    payload=VALUES(payload), payload_sha256=VALUES(payload_sha256), is_current=TRUE,
                    updated_at=CURRENT_TIMESTAMP(6)
                """,
                values,
            )
            cursor.execute(
                """
                INSERT IGNORE INTO core_project_versions
                    (project_id, payload_sha256, source_snapshot_id, payload)
                VALUES (%s, %s, %s, %s)
                """,
                (project["project_id"], checksum, snapshot.source_snapshot_id, payload),
            )
        for record in snapshot.records:
            payload = _json_text(record)
            cursor.execute(
                """
                INSERT INTO core_source_records
                    (source_record_id, snapshot_id, project_id, developer_id, source_revision,
                     source_id, source_path, source_board, line_start, line_end, collected_on,
                     raw_markdown, payload, payload_sha256)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                ON DUPLICATE KEY UPDATE snapshot_id=VALUES(snapshot_id), payload=VALUES(payload),
                    payload_sha256=VALUES(payload_sha256), is_current=TRUE,
                    updated_at=CURRENT_TIMESTAMP(6)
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
                    payload,
                    hashlib.sha256(payload.encode()).hexdigest(),
                ),
            )
        for issue in snapshot.issues:
            payload = _json_text(issue)
            cursor.execute(
                """
                INSERT INTO core_parse_issues
                    (issue_id, snapshot_id, source_id, source_path, line_number, severity,
                     issue_code, message, raw_markdown, payload, payload_sha256)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                ON DUPLICATE KEY UPDATE snapshot_id=VALUES(snapshot_id), payload=VALUES(payload),
                    payload_sha256=VALUES(payload_sha256), is_current=TRUE,
                    updated_at=CURRENT_TIMESTAMP(6)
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
                    payload,
                    hashlib.sha256(payload.encode()).hexdigest(),
                ),
            )


def _document_identity(path: str) -> tuple[str, str]:
    parts = path.split("/")
    if len(parts) == 2 and parts[0] == "projects" and parts[1].endswith(".json"):
        return "project_detail", parts[1][:-5]
    return path.removesuffix(".json").replace("-", "_"), "root"


def upsert_metrics_from_document(
    connection: pymysql.Connection,
    analytics_run_id: str,
    namespace: str,
    payload: dict[str, Any],
) -> int:
    metrics = list(payload.get("metrics", []))
    for distribution in payload.get("distributions", []):
        dimension = distribution["dimension"]
        for item in distribution["items"]:
            metrics.append(
                {
                    "metric_id": f"distribution.{dimension}.{item['value']}",
                    "label": item["label"],
                    "value": item["count"],
                    "numerator": item["count"],
                    "denominator": distribution["sample_size"],
                    "unit": "count",
                    "dimensions": {"dimension": dimension, "value": item["value"]},
                }
            )
    for point in payload.get("monthly_collection", []):
        metrics.append(
            {
                "metric_id": f"collection.month.{point['month']}",
                "label": point["month"],
                "value": point["count"],
                "numerator": point["count"],
                "denominator": None,
                "unit": "count",
                "dimensions": {"month": point["month"]},
            }
        )
    written = 0
    with connection.cursor() as cursor:
        for metric in metrics:
            if not isinstance(metric, dict) or "metric_id" not in metric:
                continue
            dimensions = metric.get("dimensions", {})
            dimension_hash = hashlib.sha256(_json_text(dimensions).encode()).hexdigest()
            cursor.execute(
                """
                INSERT INTO analytics_metrics
                    (analytics_run_id, namespace, metric_id, dimension_sha256, label,
                     metric_value, numerator, denominator, unit, dimensions, payload)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                ON DUPLICATE KEY UPDATE label=VALUES(label), metric_value=VALUES(metric_value),
                    numerator=VALUES(numerator), denominator=VALUES(denominator),
                    unit=VALUES(unit), payload=VALUES(payload)
                """,
                (
                    analytics_run_id,
                    namespace,
                    str(metric["metric_id"]),
                    dimension_hash,
                    str(metric.get("label", metric["metric_id"])),
                    metric.get("value"),
                    metric.get("numerator"),
                    metric.get("denominator"),
                    str(metric.get("unit", "count")),
                    _json_text(dimensions),
                    _json_text(metric),
                ),
            )
            written += 1
    return written


def synchronize_rds(
    settings: RdsSettings,
    *,
    workspace_root: Path,
    parsed_snapshot_path: Path,
    runs_root: Path,
    analysis_root: Path,
    macro_insight_root: Path,
    serving_manifest_path: Path | None,
) -> dict[str, Any]:
    """Synchronize local authoritative artifacts using the same store as the Web API."""
    from cid_insights_api.store import MySqlApiStore
    from cid_insights_api.submission_artifacts import (
        load_analytics_submission,
        load_insight_report_submission,
        load_normalized_snapshot_submission,
        load_project_insight_submission,
        load_raw_snapshot_submission,
        load_web_release_submission,
    )

    root = workspace_root.resolve()
    parsed_path = (root / parsed_snapshot_path).resolve()
    runs = (root / runs_root).resolve()
    analyses = (root / analysis_root).resolve()
    macro_root = (root / macro_insight_root).resolve()
    manifest_path = (root / serving_manifest_path).resolve() if serving_manifest_path else None
    migrate_rds(settings)
    store = MySqlApiStore(settings)
    normalized = load_normalized_snapshot_submission(parsed_path)
    raw_manifest = locate_upstream_snapshot(
        workspace_root=root,
        source_snapshot_id=normalized.snapshot.source_snapshot_id,
        runs_root=runs,
    )
    receipts = [
        store.submit_raw_snapshot(
            load_raw_snapshot_submission(raw_manifest),
            idempotency_key=f"sync-raw-{normalized.snapshot.source_snapshot_id}",
        ),
        store.submit_normalized_snapshot(
            normalized,
            idempotency_key=f"sync-normalized-{normalized.snapshot.source_snapshot_id}",
        ),
    ]
    for analysis_path in sorted(analyses.glob("*/*/project-analysis.json")):
        directory = analysis_path.parent
        submission = load_project_insight_submission(directory)
        receipts.append(
            store.submit_project_insight(
                submission,
                idempotency_key=f"sync-project-{submission.analysis.analysis_id}",
            )
        )
    analytics_run_id: str | None = None
    if manifest_path and manifest_path.is_file():
        analytics = load_analytics_submission(manifest_path)
        analytics_run_id = analytics.analytics_run_id
        receipts.append(
            store.submit_analytics(
                analytics,
                idempotency_key=f"sync-{analytics.analytics_run_id}",
            )
        )
    report_ids: list[str] = []
    for report_path in sorted(macro_root.glob("*/macro-insight.json")):
        directory = report_path.parent
        review_path = directory / "owner-review.json"
        if not review_path.is_file():
            continue
        review_payload = json.loads(review_path.read_text(encoding="utf-8"))
        if review_payload.get("decision") != "approved":
            continue
        report = load_insight_report_submission(directory)
        if manifest_path is None:
            raise ValueError("serving manifest is required to synchronize periodic reports")
        periodic_analytics = load_analytics_submission(
            manifest_path,
            run_type=report.job.report_type,
            period_start=report.job.period_start,
            period_end=report.job.period_end,
        )
        receipts.append(
            store.submit_analytics(
                periodic_analytics,
                idempotency_key=f"sync-{periodic_analytics.analytics_run_id}",
            )
        )
        report = report.model_copy(update={"analytics_run_id": periodic_analytics.analytics_run_id})
        receipts.append(
            store.submit_insight_report(
                report,
                idempotency_key=f"sync-report-{report.report.report_id}",
            )
        )
        report_ids.append(report.report.report_id)
    if manifest_path and analytics_run_id:
        release = load_web_release_submission(
            manifest_path,
            analytics_run_id=analytics_run_id,
            report_ids=report_ids,
        )
        receipts.append(
            store.submit_web_release(
                release,
                idempotency_key=f"sync-{release.release_id}",
            )
        )
    return {
        "submission_count": len(receipts),
        "replayed_count": sum(receipt.replayed for receipt in receipts),
        "resource_ids": [receipt.resource_id for receipt in receipts],
    }


def inspect_rds(settings: RdsSettings) -> dict[str, Any]:
    tables = {
        "raw_revisions": "raw_source_revisions",
        "projects": "core_projects",
        "project_analyses": "insight_project_analyses",
        "analytics_runs": "analytics_runs",
        "reports": "report_insight_reports",
        "web_releases": "web_releases",
    }
    with mysql_connection(settings) as connection:
        server_version = _mysql_version(connection)
        with connection.cursor() as cursor:
            cursor.execute("SELECT version FROM ops_schema_migrations ORDER BY version")
            migrations = [row["version"] for row in cursor.fetchall()]
            counts: dict[str, int] = {}
            for label, table in tables.items():
                cursor.execute(f"SELECT COUNT(*) AS count FROM {table}")
                counts[label] = int(cursor.fetchone()["count"])
            cursor.execute(
                """
                SELECT r.release_id, r.data_version, r.released_at
                FROM web_current_release p JOIN web_releases r ON r.release_id = p.release_id
                WHERE p.pointer_id = 1
                """
            )
            current_release = cursor.fetchone()
    return {
        "server_version": server_version,
        "migrations": migrations,
        "counts": counts,
        "current_web_release": current_release,
    }

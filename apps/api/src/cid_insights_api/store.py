from __future__ import annotations

import hashlib
import json
import time
import uuid
from collections.abc import Callable, Iterator
from contextlib import suppress
from dataclasses import dataclass
from datetime import UTC, datetime
from itertools import batched
from typing import Any, Protocol

import pymysql

from cid_insights_api.contracts import (
    AnalyticsSubmission,
    InsightReportSubmission,
    NormalizedSnapshotSubmission,
    ProjectInsightSubmission,
    RawSnapshotSubmission,
    SubmissionReceipt,
    WebReleaseDocumentBatchSubmission,
    WebReleaseSubmission,
    WebReleaseUploadPlan,
    WebReleaseUploadPlanRequest,
    canonical_json_bytes,
)
from cid_insights_api.database.mysql import (
    MySqlSettings,
    _document_identity,
    mysql_connection,
    upsert_core_snapshot,
    upsert_metrics_from_document,
)
from cid_insights_api.database.public_reads import PublicReads
from cid_insights_api.errors import ResourceDependencyMissing, SubmissionConflict

RETRYABLE_TRANSACTION_ERROR_CODES = {1205, 1213}
TRANSACTION_ATTEMPT_LIMIT = 4
TRANSACTION_RETRY_BASE_DELAY_SECONDS = 0.05
COMPILED_DOCUMENT_FRAGMENT_BYTES = 4_000_000
WEB_RELEASE_BLOB_LOOKUP_BATCH_SIZE = 500


@dataclass(frozen=True)
class WebReleaseDocument:
    release_id: str
    path: str
    sha256: str
    byte_count: int
    content: str


class ApiStore(Protocol):
    def health(self) -> dict[str, Any]: ...
    def submit_raw_snapshot(
        self, submission: RawSnapshotSubmission, *, idempotency_key: str
    ) -> SubmissionReceipt: ...
    def submit_normalized_snapshot(
        self, submission: NormalizedSnapshotSubmission, *, idempotency_key: str
    ) -> SubmissionReceipt: ...
    def submit_project_insight(
        self, submission: ProjectInsightSubmission, *, idempotency_key: str
    ) -> SubmissionReceipt: ...
    def submit_analytics(
        self, submission: AnalyticsSubmission, *, idempotency_key: str
    ) -> SubmissionReceipt: ...
    def submit_insight_report(
        self, submission: InsightReportSubmission, *, idempotency_key: str
    ) -> SubmissionReceipt: ...
    def submit_web_release(
        self, submission: WebReleaseSubmission, *, idempotency_key: str
    ) -> SubmissionReceipt: ...
    def submit_web_release_documents(
        self, submission: WebReleaseDocumentBatchSubmission, *, idempotency_key: str
    ) -> SubmissionReceipt: ...
    def plan_web_release(self, request: WebReleaseUploadPlanRequest) -> WebReleaseUploadPlan: ...
    def current_web_release(self) -> dict[str, Any] | None: ...
    def current_web_release_document(self, path: str) -> WebReleaseDocument | None: ...
    def web_release_document(self, release_id: str, path: str) -> WebReleaseDocument | None: ...
    def project_shards(self, release_id: str, count: int) -> Iterator[str]: ...
    def web_release_paths(self, release_id: str) -> set[str]: ...
    def current_insight_reports(self) -> list[dict[str, Any]]: ...
    def insight_report(self, report_id: str) -> dict[str, Any] | None: ...


def _payload_sha256(submission: Any) -> str:
    if isinstance(submission, AnalyticsSubmission):
        # Keep the same canonical JSON, without joining all escaped documents into
        # another full-size Unicode string, or copying their contents in JSON mode.
        payload = submission.model_dump(mode="json", exclude={"documents"})
        payload["documents"] = [doc.model_dump() for doc in submission.documents]
        digest = hashlib.sha256()
        encoder = json.JSONEncoder(ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        for token in encoder.iterencode(payload):
            digest.update(token.encode())
        return digest.hexdigest()
    return hashlib.sha256(canonical_json_bytes(submission.model_dump(mode="json"))).hexdigest()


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


def _json_value(value: Any) -> Any:
    return json.loads(value) if isinstance(value, str) else value


def _compiled_document_rows(
    analytics_run_id: str,
    path: str,
    content: str,
    *,
    max_fragment_bytes: int = COMPILED_DOCUMENT_FRAGMENT_BYTES,
    parsed: dict[str, Any] | None = None,
) -> Iterator[tuple[Any, ...]]:
    digest = hashlib.sha256()
    source_size = 0
    for offset in range(0, len(content), 262_144):
        block = content[offset : offset + 262_144].encode()
        digest.update(block)
        source_size += len(block)
    source_sha256 = digest.hexdigest()
    chart_id = path.removesuffix(".json").replace("-", "_")
    if source_size <= max_fragment_bytes:
        yield analytics_run_id, chart_id, "compiled_document", path, source_sha256, content
        return

    fragments: list[dict[str, Any]] = []
    encoder = json.JSONEncoder(ensure_ascii=False, sort_keys=True, separators=(",", ":"))

    def append_fragments(pointer: str, value: Any) -> None:
        size = 0
        for token in encoder.iterencode(value):
            size += len(token.encode())
            if size > max_fragment_bytes:
                break
        else:
            fragments.append({"kind": "value", "pointer": pointer, "value": value})
            return
        if isinstance(value, dict):
            for key in sorted(value):
                escaped_key = str(key).replace("~", "~0").replace("/", "~1")
                append_fragments(f"{pointer}/{escaped_key}", value[key])
            return
        if isinstance(value, list):
            chunk: list[Any] = []
            chunk_bytes = 2
            start_index = 0
            for item in value:
                item_bytes = len(_json_text(item).encode()) + (1 if chunk else 0)
                if chunk and chunk_bytes + item_bytes > max_fragment_bytes:
                    fragments.append(
                        {
                            "items": chunk,
                            "kind": "array_chunk",
                            "pointer": pointer,
                            "start_index": start_index,
                        }
                    )
                    start_index += len(chunk)
                    chunk = []
                    chunk_bytes = 2
                    item_bytes -= 1
                chunk.append(item)
                chunk_bytes += item_bytes
            if chunk:
                fragments.append(
                    {
                        "items": chunk,
                        "kind": "array_chunk",
                        "pointer": pointer,
                        "start_index": start_index,
                    }
                )
            return
        raise ValueError(f"compiled analytics document value is too large at {pointer or '/'}")

    append_fragments("", parsed if parsed is not None else json.loads(content))
    manifest = {
        "document_path": path,
        "fragment_count": len(fragments),
        "fragmented": True,
        "schema_version": "1.0",
        "source_byte_count": source_size,
        "source_sha256": source_sha256,
    }
    yield (
        analytics_run_id,
        chart_id,
        "compiled_document_manifest",
        path,
        source_sha256,
        _json_text(manifest),
    )
    for index, fragment in enumerate(fragments):
        payload_text = _json_text(
            {
                **fragment,
                "document_path": path,
                "schema_version": "1.0",
                "source_sha256": source_sha256,
            }
        )
        fragment_hash = hashlib.sha256(payload_text.encode()).hexdigest()
        yield (
            analytics_run_id,
            f"{chart_id}_fragment_{index:04d}_{fragment_hash[:12]}",
            "compiled_document_fragment",
            f"{path}#fragment-{index:04d}",
            fragment_hash,
            payload_text,
        )
    fragments.clear()


def _naive_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value
    return value.astimezone(UTC).replace(tzinfo=None)


def _decode_report_row(row: dict[str, Any]) -> dict[str, Any]:
    for field in (
        "statistical_summary",
        "narrative",
        "metric_evidence",
        "agent_run",
    ):
        row[field] = _json_value(row[field])
    return row


class MySqlApiStore:
    """Incremental persistence and the single current Web read projection."""

    def __init__(self, settings: MySqlSettings):
        self._settings = settings
        self._public_reads = PublicReads(settings)

    def close_public_reads(self) -> None:
        self._public_reads.close()

    def health(self) -> dict[str, Any]:
        with mysql_connection(self._settings) as connection, connection.cursor() as cursor:
            cursor.execute("SELECT 1 AS healthy")
            cursor.fetchone()
        return {"status": "ok"}

    @staticmethod
    def _existing_receipt(
        connection: pymysql.Connection,
        *,
        kind: str,
        idempotency_key: str,
        payload_sha256: str,
    ) -> SubmissionReceipt | None:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT submission_id, submission_kind, idempotency_key,
                       payload_sha256, resource_id
                FROM ops_api_submissions
                WHERE submission_kind = %s AND idempotency_key = %s
                """,
                (kind, idempotency_key),
            )
            row = cursor.fetchone()
        if row is None:
            return None
        if row["payload_sha256"] != payload_sha256:
            raise SubmissionConflict(
                f"idempotency key {idempotency_key!r} was already used with different content"
            )
        return SubmissionReceipt(**row, replayed=True)

    @staticmethod
    def _record_receipt(
        connection: pymysql.Connection,
        *,
        kind: str,
        idempotency_key: str,
        payload_sha256: str,
        resource_id: str,
        metadata: dict[str, Any],
    ) -> SubmissionReceipt:
        receipt = SubmissionReceipt(
            submission_id=f"submission-{uuid.uuid4().hex}",
            submission_kind=kind,
            idempotency_key=idempotency_key,
            payload_sha256=payload_sha256,
            resource_id=resource_id,
        )
        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO ops_api_submissions
                    (submission_id, submission_kind, idempotency_key,
                     payload_sha256, resource_id, metadata)
                VALUES (%s,%s,%s,%s,%s,%s)
                """,
                (
                    receipt.submission_id,
                    kind,
                    idempotency_key,
                    payload_sha256,
                    resource_id,
                    _json_text(metadata),
                ),
            )
        return receipt

    def _transactional_submit(
        self,
        *,
        kind: str,
        idempotency_key: str,
        submission: Any,
        resource_id: str,
        write: Callable[[pymysql.Connection], None],
        metadata: dict[str, Any],
        payload_sha256: str | None = None,
    ) -> SubmissionReceipt:
        if payload_sha256 is None:
            payload_sha256 = _payload_sha256(submission)
        for attempt in range(TRANSACTION_ATTEMPT_LIMIT):
            with mysql_connection(self._settings) as connection:
                try:
                    replay = self._existing_receipt(
                        connection,
                        kind=kind,
                        idempotency_key=idempotency_key,
                        payload_sha256=payload_sha256,
                    )
                    if replay is not None:
                        return replay
                    write(connection)
                    receipt = self._record_receipt(
                        connection,
                        kind=kind,
                        idempotency_key=idempotency_key,
                        payload_sha256=payload_sha256,
                        resource_id=resource_id,
                        metadata=metadata,
                    )
                    connection.commit()
                    return receipt
                except Exception as error:
                    with suppress(pymysql.MySQLError):
                        connection.rollback()
                    retryable = (
                        isinstance(error, pymysql.err.OperationalError)
                        and error.args
                        and error.args[0] in RETRYABLE_TRANSACTION_ERROR_CODES
                    )
                    if not retryable or attempt + 1 == TRANSACTION_ATTEMPT_LIMIT:
                        raise
            time.sleep(TRANSACTION_RETRY_BASE_DELAY_SECONDS * (2**attempt))
        raise AssertionError("transaction retry loop exhausted without returning or raising")

    def submit_raw_snapshot(
        self, submission: RawSnapshotSubmission, *, idempotency_key: str
    ) -> SubmissionReceipt:
        snapshot = submission.snapshot

        def write(connection: pymysql.Connection) -> None:
            manifest_sha256 = hashlib.sha256(
                canonical_json_bytes(snapshot.model_dump(mode="json"))
            ).hexdigest()
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT manifest_sha256 FROM raw_source_revisions WHERE snapshot_id=%s",
                    (snapshot.snapshot_id,),
                )
                existing = cursor.fetchone()
                if existing and existing["manifest_sha256"] != manifest_sha256:
                    raise SubmissionConflict(
                        f"raw snapshot {snapshot.snapshot_id} already exists with different content"
                    )
                cursor.execute(
                    """
                    INSERT IGNORE INTO raw_source_revisions
                        (snapshot_id, repository, repository_url, branch_name, revision,
                         fetched_at, manifest_sha256, manifest)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s)
                    """,
                    (
                        snapshot.snapshot_id,
                        snapshot.repository,
                        snapshot.repository_url,
                        snapshot.branch,
                        snapshot.revision,
                        _naive_utc(snapshot.fetched_at),
                        manifest_sha256,
                        _json_text(snapshot),
                    ),
                )
                content_by_id = {
                    item.source_id: item.content.encode("utf-8") for item in submission.files
                }
                for source_file in snapshot.files:
                    content = content_by_id[source_file.source_id]
                    cursor.execute(
                        """
                        INSERT IGNORE INTO raw_content_blobs (sha256, byte_count, content)
                        VALUES (%s,%s,%s)
                        """,
                        (source_file.sha256, source_file.byte_count, content),
                    )
                    cursor.execute(
                        """
                        INSERT IGNORE INTO raw_source_files
                            (snapshot_id, source_id, source_path, audience, archived,
                             content_sha256, byte_count)
                        VALUES (%s,%s,%s,%s,%s,%s,%s)
                        """,
                        (
                            snapshot.snapshot_id,
                            source_file.source_id,
                            source_file.source_path,
                            source_file.audience,
                            source_file.archived,
                            source_file.sha256,
                            source_file.byte_count,
                        ),
                    )

        return self._transactional_submit(
            kind="raw_snapshot",
            idempotency_key=idempotency_key,
            submission=submission,
            resource_id=snapshot.snapshot_id,
            write=write,
            metadata={"revision": snapshot.revision, "file_count": len(snapshot.files)},
        )

    def submit_normalized_snapshot(
        self, submission: NormalizedSnapshotSubmission, *, idempotency_key: str
    ) -> SubmissionReceipt:
        snapshot = submission.snapshot

        def write(connection: pymysql.Connection) -> None:
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT 1 FROM raw_source_revisions WHERE snapshot_id=%s",
                    (snapshot.source_snapshot_id,),
                )
                if cursor.fetchone() is None:
                    raise ResourceDependencyMissing(
                        f"raw snapshot {snapshot.source_snapshot_id} must be submitted first"
                    )
            upsert_core_snapshot(connection, snapshot)

        return self._transactional_submit(
            kind="normalized_snapshot",
            idempotency_key=idempotency_key,
            submission=submission,
            resource_id=snapshot.source_snapshot_id,
            write=write,
            metadata={"record_count": len(snapshot.records), "issue_count": len(snapshot.issues)},
        )

    def submit_project_insight(
        self, submission: ProjectInsightSubmission, *, idempotency_key: str
    ) -> SubmissionReceipt:
        analysis = submission.analysis
        run = submission.agent_run

        def write(connection: pymysql.Connection) -> None:
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT 1 FROM core_projects WHERE project_id=%s", (analysis.project_id,)
                )
                if cursor.fetchone() is None:
                    raise ResourceDependencyMissing(
                        f"normalized project {analysis.project_id} must be submitted first"
                    )
                cursor.execute(
                    "SELECT bundle_sha256 FROM insight_project_analyses WHERE analysis_id=%s",
                    (analysis.analysis_id,),
                )
                bundle_sha256 = _payload_sha256(submission)
                existing = cursor.fetchone()
                if existing and existing["bundle_sha256"] != bundle_sha256:
                    raise SubmissionConflict(
                        f"analysis {analysis.analysis_id} already exists with different content"
                    )
                cursor.execute(
                    "UPDATE insight_project_analyses SET is_current=FALSE WHERE project_id=%s",
                    (analysis.project_id,),
                )
                artifact_path = (
                    submission.execution.artifact_directory
                    if submission.execution
                    else "online-submission"
                )
                cursor.execute(
                    """
                    INSERT INTO insight_project_analyses
                        (analysis_id, project_id, analyzed_at, agent, model, execution_surface,
                         reasoning_effort, service_tier, prompt_version, analysis_schema_version,
                         taxonomy_version, source_fingerprint, run_status, analysis_confidence,
                         evidence_coverage, bundle_sha256, artifact_path, analysis, evidence,
                         agent_run, analysis_job, execution_record, source_snapshots,
                         research_attempts, review_resolution, brief_markdown, is_current)
                    VALUES (
                        %s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,
                        %s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,TRUE
                    )
                    ON DUPLICATE KEY UPDATE is_current=TRUE
                    """,
                    (
                        analysis.analysis_id,
                        analysis.project_id,
                        _naive_utc(analysis.analyzed_at),
                        run.agent,
                        run.model,
                        run.execution_surface,
                        run.reasoning_effort,
                        run.service_tier,
                        run.prompt_version,
                        run.analysis_schema_version,
                        run.taxonomy_version,
                        run.source_fingerprint,
                        run.status,
                        analysis.quality.analysis_confidence,
                        analysis.quality.evidence_coverage,
                        bundle_sha256,
                        artifact_path,
                        _json_text(analysis),
                        _json_text(submission.evidence),
                        _json_text(run),
                        _json_text(submission.analysis_job) if submission.analysis_job else None,
                        _json_text(submission.execution) if submission.execution else None,
                        _json_text(submission.source_snapshots)
                        if submission.source_snapshots
                        else None,
                        _json_text(submission.research_attempts)
                        if submission.research_attempts
                        else None,
                        _json_text(submission.review_resolution)
                        if submission.review_resolution
                        else None,
                        submission.brief_markdown,
                    ),
                )
                for evidence in submission.evidence.evidence:
                    cursor.execute(
                        """
                        INSERT IGNORE INTO insight_evidence_items
                            (analysis_id, evidence_id, source_type, source_url, source_snapshot_id,
                             accessed_at, strength, supports_fields, excerpt, payload)
                        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                        """,
                        (
                            analysis.analysis_id,
                            evidence.evidence_id,
                            evidence.source_type,
                            str(evidence.source_url),
                            evidence.source_snapshot_id,
                            _naive_utc(evidence.accessed_at),
                            evidence.strength,
                            _json_text(evidence.supports),
                            evidence.excerpt,
                            _json_text(evidence),
                        ),
                    )
                if submission.source_snapshots:
                    for source in submission.source_snapshots.snapshots:
                        content = submission.source_snapshot_contents[source.snapshot_id].encode(
                            "utf-8"
                        )
                        cursor.execute(
                            """
                            INSERT IGNORE INTO insight_evidence_source_snapshots
                                (analysis_id, snapshot_id, source_url, captured_at, content_format,
                                 content_sha256, byte_count, truncated, content, payload)
                            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                            """,
                            (
                                analysis.analysis_id,
                                source.snapshot_id,
                                str(source.source_url),
                                _naive_utc(source.captured_at),
                                source.content_format,
                                source.content_sha256,
                                source.byte_count,
                                source.truncated,
                                content,
                                _json_text(source),
                            ),
                        )

        return self._transactional_submit(
            kind="project_insight",
            idempotency_key=idempotency_key,
            submission=submission,
            resource_id=analysis.analysis_id,
            write=write,
            metadata={"project_id": analysis.project_id, "model": run.model},
        )

    def submit_analytics(
        self, submission: AnalyticsSubmission, *, idempotency_key: str
    ) -> SubmissionReceipt:
        manifest = submission.manifest
        payload_hash = _payload_sha256(submission)

        def write(connection: pymysql.Connection) -> None:
            documents = {
                document.path: json.loads(document.content) for document in submission.documents
            }
            overview = documents["overview.json"]
            analytics_payload = documents["analytics.json"]
            research = analytics_payload.get("research", {})
            research_run = research.get("run", {})
            meta = overview["meta"]
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT 1 FROM raw_source_revisions WHERE snapshot_id=%s",
                    (meta["source_snapshot_id"],),
                )
                if cursor.fetchone() is None:
                    raise ResourceDependencyMissing(
                        f"raw snapshot {meta['source_snapshot_id']} must be submitted first"
                    )
                cursor.execute(
                    "SELECT payload_sha256 FROM analytics_runs WHERE analytics_run_id=%s",
                    (submission.analytics_run_id,),
                )
                existing = cursor.fetchone()
                if existing and existing["payload_sha256"] != payload_hash:
                    raise SubmissionConflict(
                        "analytics run "
                        f"{submission.analytics_run_id} already exists with different content"
                    )
                cursor.execute(
                    """
                    INSERT INTO analytics_runs
                        (analytics_run_id, data_version, run_type, period_start, period_end,
                         source_snapshot_id, source_revision, taxonomy_version,
                         quality_policy_version, metric_registry_version,
                         statistical_method_version, code_revision, restates_run_id,
                         restatement_reason, generated_at, payload_sha256, metadata)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                    ON DUPLICATE KEY UPDATE
                        payload_sha256=VALUES(payload_sha256), metadata=VALUES(metadata)
                    """,
                    (
                        submission.analytics_run_id,
                        manifest.data_version,
                        submission.run_type,
                        submission.period_start,
                        submission.period_end,
                        meta["source_snapshot_id"],
                        meta["source_revision"],
                        meta["taxonomy_version"],
                        meta["quality_policy_version"],
                        research_run.get("metric_registry_version"),
                        research_run.get("statistical_method_version"),
                        research_run.get("code_revision"),
                        research_run.get("restates_run_id"),
                        research_run.get("restatement_reason"),
                        _naive_utc(manifest.generated_at),
                        payload_hash,
                        _json_text({"manifest": manifest, "documents": list(documents)}),
                    ),
                )
                document_values = (
                    row
                    for document in submission.documents
                    for row in _compiled_document_rows(
                        submission.analytics_run_id,
                        document.path,
                        document.content,
                        parsed=documents[document.path],
                    )
                )
                for batch in batched(document_values, 2):
                    cursor.executemany(
                        """
                        INSERT INTO analytics_chart_datasets
                            (analytics_run_id, chart_id, chart_type, source_path, sha256, payload)
                        VALUES (%s,%s,%s,%s,%s,%s)
                        ON DUPLICATE KEY UPDATE sha256=VALUES(sha256), payload=VALUES(payload)
                        """,
                        batch,
                    )
            upsert_metrics_from_document(
                connection, submission.analytics_run_id, "overview", overview
            )
            with connection.cursor() as cursor:
                population_values = []
                for population in research.get("period_populations", []):
                    period = population["period"]
                    population_values.append(
                        (
                            submission.analytics_run_id,
                            period["period_id"],
                            period["grain"],
                            period["start"],
                            period["end"],
                            period["status"],
                            period["observed_days"],
                            period["total_days"],
                            population["denominator"],
                            population["total_project_count"],
                            population["analyzed_project_count"],
                            population["analysis_coverage"],
                            population["developer_count"],
                            population["repeat_developer_count"],
                            population["repeat_developer_share"],
                            _json_text(population["source_board_project_counts"]),
                            _json_text(population["project_ids"]),
                        )
                    )
                if population_values:
                    cursor.executemany(
                        """
                        INSERT INTO analytics_period_populations
                            (analytics_run_id, period_id, period_grain, period_start,
                             period_end, period_status, observed_days, total_days, denominator,
                             total_project_count, analyzed_project_count, analysis_coverage,
                             developer_count, repeat_developer_count, repeat_developer_share,
                             source_board_project_counts, project_ids)
                        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                        ON DUPLICATE KEY UPDATE
                            denominator=VALUES(denominator),
                            total_project_count=VALUES(total_project_count),
                            analyzed_project_count=VALUES(analyzed_project_count),
                            analysis_coverage=VALUES(analysis_coverage),
                            developer_count=VALUES(developer_count),
                            repeat_developer_count=VALUES(repeat_developer_count),
                            repeat_developer_share=VALUES(repeat_developer_share),
                            source_board_project_counts=VALUES(source_board_project_counts),
                            project_ids=VALUES(project_ids)
                        """,
                        population_values,
                    )
                candidate_values = [
                    (
                        submission.analytics_run_id,
                        candidate["insight_id"],
                        candidate["insight_type"],
                        _json_text(
                            {
                                "dimension": candidate["dimension"],
                                "value": candidate["value"],
                                "direction": candidate["direction"],
                            }
                        ),
                        candidate["strength"],
                        _json_text(candidate),
                    )
                    for candidate in analytics_payload.get("insight_candidates", [])
                ]
                if candidate_values:
                    cursor.executemany(
                        """
                        INSERT INTO analytics_insight_candidates
                            (analytics_run_id, insight_id, insight_type,
                             subject, strength, payload)
                        VALUES (%s,%s,%s,%s,%s,%s)
                        ON DUPLICATE KEY UPDATE payload=VALUES(payload)
                        """,
                        candidate_values,
                    )
                definition_values = [
                    (
                        submission.analytics_run_id,
                        definition["metric_id"],
                        definition["metric_version"],
                        definition["period_grain"],
                        definition.get("dimension"),
                        definition.get("dimension_value"),
                        _json_text(definition),
                    )
                    for definition in research.get("metric_definitions", [])
                ]
                if definition_values:
                    cursor.executemany(
                        """
                        INSERT INTO analytics_metric_definitions
                            (analytics_run_id, metric_id, metric_version, period_grain,
                             dimension_name, dimension_value, payload)
                        VALUES (%s,%s,%s,%s,%s,%s,%s)
                        ON DUPLICATE KEY UPDATE payload=VALUES(payload)
                        """,
                        definition_values,
                    )
                observation_values = []
                for observation in research.get("observations", []):
                    period = observation["period"]
                    uncertainty = observation["uncertainty"]
                    observation_values.append(
                        (
                            submission.analytics_run_id,
                            observation["observation_id"],
                            observation["metric_id"],
                            period["period_id"],
                            period["grain"],
                            period["start"],
                            period["end"],
                            period["status"],
                            observation["value"],
                            observation["count"],
                            observation["denominator"],
                            observation["unknown_count"],
                            observation["coverage"],
                            uncertainty.get("low"),
                            uncertainty.get("high"),
                            _json_text(observation),
                        )
                    )
                if observation_values:
                    cursor.executemany(
                        """
                        INSERT INTO analytics_metric_observations
                            (analytics_run_id, observation_id, metric_id, period_id,
                             period_grain, period_start, period_end, period_status,
                             metric_value, metric_count, denominator, unknown_count,
                             coverage, ci_low, ci_high, payload)
                        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                        ON DUPLICATE KEY UPDATE payload=VALUES(payload)
                        """,
                        observation_values,
                    )
                del observation_values
                rolling_window_values = []
                for rolling_window in research.get("rolling_windows", []):
                    uncertainty = rolling_window["uncertainty"]
                    rolling_window_values.append(
                        (
                            submission.analytics_run_id,
                            rolling_window["rolling_window_id"],
                            rolling_window["metric_id"],
                            rolling_window["grain"],
                            rolling_window["window_size"],
                            rolling_window["end_period_id"],
                            rolling_window["count"],
                            rolling_window["denominator"],
                            rolling_window["value"],
                            rolling_window["unknown_count"],
                            rolling_window["coverage"],
                            uncertainty.get("low"),
                            uncertainty.get("high"),
                            _json_text(rolling_window),
                        )
                    )
                if rolling_window_values:
                    cursor.executemany(
                        """
                        INSERT INTO analytics_rolling_windows
                            (analytics_run_id, rolling_window_id, metric_id, period_grain,
                             window_size, end_period_id, metric_count, denominator,
                             metric_value, unknown_count, coverage, ci_low, ci_high, payload)
                        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                        ON DUPLICATE KEY UPDATE payload=VALUES(payload)
                        """,
                        rolling_window_values,
                    )
                comparison_values = [
                    (
                        submission.analytics_run_id,
                        comparison["comparison_id"],
                        comparison["metric_id"],
                        comparison["share_change_pp"],
                        comparison["recent_coverage"],
                        comparison["baseline_coverage"],
                        comparison.get("p_value"),
                        comparison.get("q_value"),
                        comparison["precision_met"],
                        comparison["coverage_met"],
                        comparison["material_effect"],
                        comparison["comparable"],
                        _json_text(comparison),
                    )
                    for comparison in research.get("comparisons", [])
                ]
                if comparison_values:
                    cursor.executemany(
                        """
                        INSERT INTO analytics_comparisons
                            (analytics_run_id, comparison_id, metric_id, share_change_pp,
                             recent_coverage, baseline_coverage, p_value, q_value,
                             precision_met, coverage_met, material_effect, comparable, payload)
                        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                        ON DUPLICATE KEY UPDATE payload=VALUES(payload)
                        """,
                        comparison_values,
                    )
                trend_values = [
                    (
                        submission.analytics_run_id,
                        trend["trend_id"],
                        trend["metric_id"],
                        trend["comparison_id"],
                        trend["direction"],
                        trend["evidence_grade"],
                        trend.get("p_value"),
                        trend.get("q_value"),
                        trend["sensitivity_conflict"],
                        trend["confounding_warning"],
                        _json_text(trend),
                    )
                    for trend in research.get("trends", [])
                ]
                if trend_values:
                    cursor.executemany(
                        """
                        INSERT INTO analytics_trend_results
                            (analytics_run_id, trend_id, metric_id, comparison_id, direction,
                             evidence_grade, p_value, q_value, sensitivity_conflict,
                             confounding_warning, payload)
                        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                        ON DUPLICATE KEY UPDATE payload=VALUES(payload)
                        """,
                        trend_values,
                    )
                matrix_values = [
                    (
                        submission.analytics_run_id,
                        matrix["matrix_id"],
                        matrix["x_dimension"],
                        matrix["y_dimension"],
                        matrix["sample_size"],
                        _json_text(matrix),
                    )
                    for matrix in research.get("matrices", [])
                ]
                if matrix_values:
                    cursor.executemany(
                        """
                        INSERT INTO analytics_matrices
                            (analytics_run_id, matrix_id, x_dimension, y_dimension,
                             sample_size, payload)
                        VALUES (%s,%s,%s,%s,%s,%s)
                        ON DUPLICATE KEY UPDATE payload=VALUES(payload)
                        """,
                        matrix_values,
                    )
                chart_dataset_values = []
                for chart in research.get("chart_datasets", []):
                    payload_text = _json_text(chart)
                    chart_dataset_values.append(
                        (
                            submission.analytics_run_id,
                            chart["dataset_id"],
                            "research_dataset",
                            f"analytics/charts/{chart['dataset_id']}.json",
                            hashlib.sha256(payload_text.encode()).hexdigest(),
                            payload_text,
                        )
                    )
                if chart_dataset_values:
                    cursor.executemany(
                        """
                        INSERT INTO analytics_chart_datasets
                            (analytics_run_id, chart_id, chart_type, source_path, sha256, payload)
                        VALUES (%s,%s,%s,%s,%s,%s)
                        ON DUPLICATE KEY UPDATE sha256=VALUES(sha256), payload=VALUES(payload)
                        """,
                        chart_dataset_values,
                    )
                chart_spec_values = [
                    (
                        submission.analytics_run_id,
                        chart["chart_id"],
                        chart["dataset_id"],
                        chart["family"],
                        chart["renderer"],
                        chart["question"],
                        _json_text(chart),
                    )
                    for chart in research.get("chart_specs", [])
                ]
                if chart_spec_values:
                    cursor.executemany(
                        """
                        INSERT INTO analytics_chart_specs
                            (analytics_run_id, chart_id, dataset_id, chart_family,
                             renderer, question, payload)
                        VALUES (%s,%s,%s,%s,%s,%s,%s)
                        ON DUPLICATE KEY UPDATE payload=VALUES(payload)
                        """,
                        chart_spec_values,
                    )

        return self._transactional_submit(
            kind="analytics",
            idempotency_key=idempotency_key,
            submission=submission,
            payload_sha256=payload_hash,
            resource_id=submission.analytics_run_id,
            write=write,
            metadata={"data_version": manifest.data_version, "run_type": submission.run_type},
        )

    def submit_insight_report(
        self, submission: InsightReportSubmission, *, idempotency_key: str
    ) -> SubmissionReceipt:
        job, report, run = submission.job, submission.report, submission.agent_run

        def write(connection: pymysql.Connection) -> None:
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT 1 FROM analytics_runs WHERE analytics_run_id=%s",
                    (submission.analytics_run_id,),
                )
                if cursor.fetchone() is None:
                    raise ResourceDependencyMissing(
                        f"analytics run {submission.analytics_run_id} must be submitted first"
                    )
                report_hash = _payload_sha256(submission)
                cursor.execute(
                    "SELECT bundle_sha256 FROM report_insight_reports WHERE report_id=%s",
                    (report.report_id,),
                )
                existing = cursor.fetchone()
                if existing and existing["bundle_sha256"] != report_hash:
                    raise SubmissionConflict(
                        f"report {report.report_id} already exists with different content"
                    )
                cursor.execute(
                    """
                    INSERT INTO report_insight_jobs
                        (macro_job_id, report_id, analytics_run_id, report_type, period_start,
                         period_end, topic, prompt_version, report_schema_version, taxonomy_version,
                         quality_policy_version, triggered_via, requested_at, job_sha256,
                         artifact_path, payload)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                    ON DUPLICATE KEY UPDATE payload=VALUES(payload)
                    """,
                    (
                        job.macro_job_id,
                        job.report_id,
                        submission.analytics_run_id,
                        job.report_type,
                        job.period_start,
                        job.period_end,
                        job.topic,
                        job.prompt_version,
                        job.report_schema_version,
                        job.taxonomy_version,
                        job.quality_policy_version,
                        job.triggered_via,
                        _naive_utc(job.requested_at),
                        _payload_sha256(job),
                        job.output_directory,
                        _json_text(job),
                    ),
                )
                current_scope_topic = job.topic or ""
                cursor.execute(
                    """
                    UPDATE report_insight_reports SET is_current=FALSE
                    WHERE report_type=%s AND COALESCE(topic, '')=%s
                    """,
                    (report.report_type, current_scope_topic),
                )
                statistical_summary = {
                    "analytics_run_id": submission.analytics_run_id,
                    "period_start": str(report.period_start),
                    "period_end": str(report.period_end),
                    "statistics": submission.evidence.model_dump(mode="json")["statistics"],
                }
                narrative = {
                    "title": report.title,
                    "executive_summary": report.executive_summary,
                    "business_findings": report.business_findings,
                    "technology_findings": report.technology_findings,
                    "social_findings": report.social_findings,
                    "cross_perspective_findings": report.cross_perspective_findings,
                    "watch_signals": report.watch_signals,
                    "limitations": report.limitations,
                }
                cursor.execute(
                    """
                    INSERT INTO report_insight_reports
                        (report_id, macro_job_id, analytics_run_id, data_version, report_type,
                         period_start, period_end, topic, generated_at, agent, model,
                         execution_surface, reasoning_effort, service_tier, prompt_version,
                         report_schema_version,
                         validation_status, bundle_sha256, artifact_path,
                         statistical_summary, narrative,
                         metric_evidence, agent_run, report_markdown, is_current)
                    VALUES (
                        %s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,
                        %s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,TRUE
                    )
                    ON DUPLICATE KEY UPDATE is_current=TRUE
                    """,
                    (
                        report.report_id,
                        job.macro_job_id,
                        submission.analytics_run_id,
                        report.data_version,
                        report.report_type,
                        report.period_start,
                        report.period_end,
                        report.topic,
                        _naive_utc(report.generated_at),
                        run.agent,
                        run.model,
                        run.execution_surface,
                        run.reasoning_effort,
                        run.service_tier,
                        run.prompt_version,
                        job.report_schema_version,
                        report.validation_status,
                        report_hash,
                        job.output_directory,
                        _json_text(statistical_summary),
                        _json_text(narrative),
                        _json_text(submission.evidence),
                        _json_text(run),
                        submission.report_markdown,
                    ),
                )
                claims = [
                    *report.business_findings,
                    *report.technology_findings,
                    *report.social_findings,
                    *report.cross_perspective_findings,
                    *report.watch_signals,
                    *report.counterevidence,
                ]
                evidence_claims = {item.claim_id: item for item in submission.evidence.claims}
                references = {
                    item.statistic_reference_id: item for item in submission.evidence.statistics
                }
                for claim in claims:
                    cursor.execute(
                        """
                        INSERT INTO report_claims
                            (report_id, claim_id, claim_kind, perspective,
                             evidence_grade, statement_text, payload)
                        VALUES (%s,%s,%s,%s,%s,%s,%s)
                        ON DUPLICATE KEY UPDATE payload=VALUES(payload)
                        """,
                        (
                            report.report_id,
                            claim.claim_id,
                            claim.kind or claim.claim_type,
                            claim.perspective,
                            claim.evidence_grade,
                            claim.statement or claim.statement_template or "",
                            _json_text(claim),
                        ),
                    )
                    for reference_id in evidence_claims[claim.claim_id].statistic_reference_ids:
                        reference = references[reference_id]
                        cursor.execute(
                            """
                            INSERT INTO report_claim_references
                                (report_id, claim_id, statistic_reference_id, source_kind,
                                 source_id, field_path, observed_value)
                            VALUES (%s,%s,%s,%s,%s,%s,%s)
                            ON DUPLICATE KEY UPDATE observed_value=VALUES(observed_value)
                            """,
                            (
                                report.report_id,
                                claim.claim_id,
                                reference.statistic_reference_id,
                                reference.source_kind,
                                reference.source_id,
                                reference.field_path,
                                _json_text(reference.observed_value),
                            ),
                        )

        return self._transactional_submit(
            kind="insight_report",
            idempotency_key=idempotency_key,
            submission=submission,
            resource_id=report.report_id,
            write=write,
            metadata={"analytics_run_id": submission.analytics_run_id, "model": run.model},
        )

    def submit_web_release_documents(
        self,
        submission: WebReleaseDocumentBatchSubmission,
        *,
        idempotency_key: str,
    ) -> SubmissionReceipt:
        def write(connection: pymysql.Connection) -> None:
            document_values = []
            expected_documents: dict[str, tuple[str, int]] = {}
            for document in submission.documents:
                content = document.content.encode("utf-8")
                content_sha256 = hashlib.sha256(content).hexdigest()
                document_type, document_key = _document_identity(document.path)
                expected_documents[document.path] = (content_sha256, len(content))
                document_values.append(
                    (
                        submission.release_id,
                        document.path,
                        document_type,
                        document_key,
                        content_sha256,
                        len(content),
                        document.content,
                    )
                )
            with connection.cursor() as cursor:
                placeholders = ",".join("%s" for _ in expected_documents)
                cursor.execute(
                    f"""
                    SELECT source_path, sha256, byte_count
                    FROM web_release_staged_documents
                    WHERE release_id=%s AND source_path IN ({placeholders})
                    """,
                    (submission.release_id, *expected_documents),
                )
                for existing in cursor.fetchall():
                    expected_sha256, expected_byte_count = expected_documents[
                        existing["source_path"]
                    ]
                    if (
                        existing["sha256"] != expected_sha256
                        or existing["byte_count"] != expected_byte_count
                    ):
                        raise SubmissionConflict(
                            f"staged Web Release document {existing['source_path']} already differs"
                        )
                cursor.executemany(
                    """
                    INSERT INTO web_release_staged_documents
                        (release_id, source_path, document_type, document_key,
                         sha256, byte_count, payload)
                    VALUES (%s,%s,%s,%s,%s,%s,%s)
                    ON DUPLICATE KEY UPDATE updated_at=CURRENT_TIMESTAMP(6)
                    """,
                    document_values,
                )

        return self._transactional_submit(
            kind="web_release_document_batch",
            idempotency_key=idempotency_key,
            submission=submission,
            resource_id=submission.release_id,
            write=write,
            metadata={"document_count": len(submission.documents)},
        )

    def plan_web_release(self, request: WebReleaseUploadPlanRequest) -> WebReleaseUploadPlan:
        manifest_files = request.manifest.files
        expected_documents = {item.path: (item.sha256, item.byte_count) for item in manifest_files}
        expected_blob_sizes = {item.sha256: item.byte_count for item in manifest_files}
        unique_hashes = sorted({item.sha256 for item in manifest_files})
        available_hashes: set[str] = set()
        with mysql_connection(self._settings) as connection, connection.cursor() as cursor:
            for offset in range(0, len(unique_hashes), WEB_RELEASE_BLOB_LOOKUP_BATCH_SIZE):
                hash_batch = unique_hashes[offset : offset + WEB_RELEASE_BLOB_LOOKUP_BATCH_SIZE]
                placeholders = ",".join("%s" for _ in hash_batch)
                cursor.execute(
                    f"""
                    SELECT sha256, byte_count
                    FROM web_release_document_blobs
                    WHERE sha256 IN ({placeholders})
                    """,
                    tuple(hash_batch),
                )
                for row in cursor.fetchall():
                    if expected_blob_sizes[row["sha256"]] != row["byte_count"]:
                        raise SubmissionConflict(
                            f"stored Web Release blob {row['sha256']} has invalid byte count"
                        )
                    available_hashes.add(row["sha256"])
            cursor.execute(
                """
                SELECT source_path, sha256, byte_count
                FROM web_release_staged_documents
                WHERE release_id=%s
                """,
                (request.release_id,),
            )
            staged_documents = {
                row["source_path"]: (row["sha256"], row["byte_count"]) for row in cursor.fetchall()
            }
        unexpected_paths = set(staged_documents) - set(expected_documents)
        mismatched_paths = {
            path
            for path, identity in staged_documents.items()
            if expected_documents.get(path) != identity
        }
        if unexpected_paths or mismatched_paths:
            raise SubmissionConflict(
                "staged Web Release documents conflict with the upload plan "
                f"(unexpected={len(unexpected_paths)}, mismatched={len(mismatched_paths)})"
            )
        available_hashes.update(identity[0] for identity in staged_documents.values())
        planned_hashes: set[str] = set()
        upload_documents = []
        for item in manifest_files:
            if item.sha256 in available_hashes or item.sha256 in planned_hashes:
                continue
            upload_documents.append(item)
            planned_hashes.add(item.sha256)
        upload_paths = {item.path for item in upload_documents}
        upload_byte_count = sum(item.byte_count for item in upload_documents)
        reusable_byte_count = sum(
            item.byte_count for item in manifest_files if item.path not in upload_paths
        )
        return WebReleaseUploadPlan(
            release_id=request.release_id,
            document_count=len(manifest_files),
            total_byte_count=upload_byte_count + reusable_byte_count,
            upload_documents=upload_documents,
            upload_byte_count=upload_byte_count,
            reusable_document_count=len(manifest_files) - len(upload_documents),
            reusable_byte_count=reusable_byte_count,
        )

    def submit_web_release(
        self, submission: WebReleaseSubmission, *, idempotency_key: str
    ) -> SubmissionReceipt:
        manifest = submission.manifest

        def write(connection: pymysql.Connection) -> None:
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT 1 FROM analytics_runs WHERE analytics_run_id=%s",
                    (submission.analytics_run_id,),
                )
                if cursor.fetchone() is None:
                    raise ResourceDependencyMissing(
                        f"analytics run {submission.analytics_run_id} must be submitted first"
                    )
                for report_id in submission.report_ids:
                    cursor.execute(
                        "SELECT validation_status FROM report_insight_reports WHERE report_id=%s",
                        (report_id,),
                    )
                    report_row = cursor.fetchone()
                    if report_row is None:
                        raise ResourceDependencyMissing(
                            f"report {report_id} must be submitted first"
                        )
                    if report_row["validation_status"] != "validated":
                        raise ResourceDependencyMissing(
                            f"report {report_id} must be validated before Web release"
                        )
                manifest_hash = hashlib.sha256(
                    canonical_json_bytes(manifest.model_dump(mode="json"))
                ).hexdigest()
                release_payload_hash = _payload_sha256(submission)
                expected_documents = {
                    item.path: (item.sha256, item.byte_count) for item in manifest.files
                }
                cursor.execute(
                    """
                    SELECT source_path, sha256, byte_count
                    FROM web_release_staged_documents
                    WHERE release_id=%s
                    """,
                    (submission.release_id,),
                )
                staged_documents = {
                    row["source_path"]: (row["sha256"], row["byte_count"])
                    for row in cursor.fetchall()
                }
                unexpected_count = len(set(staged_documents) - set(expected_documents))
                mismatched_count = sum(
                    staged_documents.get(path) != identity
                    for path, identity in expected_documents.items()
                    if path in staged_documents
                )
                available_hashes: dict[str, int] = {}
                expected_blob_sizes = {
                    sha256: byte_count for sha256, byte_count in expected_documents.values()
                }
                invalid_blob_count = 0
                unique_hashes = sorted({identity[0] for identity in expected_documents.values()})
                for offset in range(0, len(unique_hashes), WEB_RELEASE_BLOB_LOOKUP_BATCH_SIZE):
                    hash_batch = unique_hashes[offset : offset + WEB_RELEASE_BLOB_LOOKUP_BATCH_SIZE]
                    placeholders = ",".join("%s" for _ in hash_batch)
                    cursor.execute(
                        f"""
                        SELECT sha256, byte_count
                        FROM web_release_document_blobs
                        WHERE sha256 IN ({placeholders})
                        """,
                        tuple(hash_batch),
                    )
                    for row in cursor.fetchall():
                        if expected_blob_sizes[row["sha256"]] != row["byte_count"]:
                            invalid_blob_count += 1
                        available_hashes[row["sha256"]] = row["byte_count"]
                available_hashes.update(
                    {sha256: byte_count for sha256, byte_count in staged_documents.values()}
                )
                missing_hashes = {
                    sha256
                    for sha256, _byte_count in expected_documents.values()
                    if sha256 not in available_hashes
                }
                invalid_byte_count = sum(
                    available_hashes.get(sha256) != byte_count
                    for sha256, byte_count in expected_documents.values()
                    if sha256 in available_hashes
                )
                if (
                    unexpected_count
                    or mismatched_count
                    or missing_hashes
                    or invalid_byte_count
                    or invalid_blob_count
                ):
                    missing_count = sum(
                        sha256 in missing_hashes
                        for sha256, _byte_count in expected_documents.values()
                    )
                    raise ResourceDependencyMissing(
                        "staged or reusable Web Release documents do not match the manifest "
                        f"(missing={missing_count}, unexpected={unexpected_count}, "
                        "mismatched="
                        f"{mismatched_count}, invalid_size="
                        f"{invalid_byte_count + invalid_blob_count})"
                    )
                cursor.execute(
                    "SELECT payload_sha256 FROM web_releases WHERE release_id=%s",
                    (submission.release_id,),
                )
                existing = cursor.fetchone()
                if existing and existing["payload_sha256"] != release_payload_hash:
                    raise SubmissionConflict(
                        f"Web Release {submission.release_id} already exists with different content"
                    )
                cursor.execute(
                    """
                    INSERT INTO web_releases
                        (release_id, released_at, source_revision, data_version,
                         project_dataset_fingerprint, analytics_run_id, report_ids,
                         schema_version, manifest_sha256, payload_sha256, document_count, status)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,'current')
                    ON DUPLICATE KEY UPDATE released_at=VALUES(released_at), status='current'
                    """,
                    (
                        submission.release_id,
                        _naive_utc(manifest.generated_at),
                        submission.source_revision,
                        manifest.data_version,
                        submission.project_dataset_fingerprint,
                        submission.analytics_run_id,
                        _json_text(submission.report_ids),
                        manifest.schema_version,
                        manifest_hash,
                        release_payload_hash,
                        len(manifest.files),
                    ),
                )
                cursor.execute(
                    """
                    INSERT INTO web_release_document_blobs (sha256, byte_count, payload)
                    SELECT sha256, byte_count, payload
                    FROM web_release_staged_documents
                    WHERE release_id=%s
                    ON DUPLICATE KEY UPDATE sha256=VALUES(sha256)
                    """,
                    (submission.release_id,),
                )
                document_values = [
                    (
                        submission.release_id,
                        item.path,
                        *_document_identity(item.path),
                        item.sha256,
                    )
                    for item in manifest.files
                ]
                cursor.executemany(
                    """
                    INSERT INTO web_release_documents
                        (release_id, source_path, document_type, document_key, sha256)
                    VALUES (%s,%s,%s,%s,%s)
                    ON DUPLICATE KEY UPDATE sha256=VALUES(sha256)
                    """,
                    document_values,
                )
                cursor.execute("DELETE FROM web_current_documents")
                cursor.execute(
                    """
                    INSERT INTO web_current_documents
                        (source_path, release_id, document_type, document_key,
                         sha256, byte_count, payload)
                    SELECT d.source_path, d.release_id, d.document_type, d.document_key,
                           d.sha256, b.byte_count, b.payload
                    FROM web_release_documents d
                    JOIN web_release_document_blobs b ON b.sha256=d.sha256
                    WHERE d.release_id=%s
                    """,
                    (submission.release_id,),
                )
                cursor.execute(
                    """
                    UPDATE web_releases SET status='superseded'
                    WHERE release_id<>%s AND status='current'
                    """,
                    (submission.release_id,),
                )
                cursor.execute(
                    "DELETE FROM web_release_staged_documents WHERE release_id=%s",
                    (submission.release_id,),
                )
                cursor.execute(
                    """
                    INSERT INTO web_current_release (pointer_id, release_id)
                    VALUES (1, %s)
                    ON DUPLICATE KEY UPDATE
                        release_id=VALUES(release_id), switched_at=CURRENT_TIMESTAMP(6)
                    """,
                    (submission.release_id,),
                )

        return self._transactional_submit(
            kind="web_release",
            idempotency_key=idempotency_key,
            submission=submission,
            resource_id=submission.release_id,
            write=write,
            metadata={
                "data_version": manifest.data_version,
                "document_count": len(manifest.files),
            },
        )

    def current_web_release(self) -> dict[str, Any] | None:
        with self._public_reads.connection() as connection, connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT r.release_id, r.released_at, r.source_revision, r.data_version,
                       r.analytics_run_id, r.report_ids, r.schema_version,
                       r.manifest_sha256, r.document_count
                FROM web_current_release p
                JOIN web_releases r ON r.release_id=p.release_id
                WHERE p.pointer_id=1
                """
            )
            row = cursor.fetchone()
        if row is None:
            return None
        row["report_ids"] = _json_value(row["report_ids"])
        return row

    @staticmethod
    def _web_release_document(row: dict[str, Any] | None) -> WebReleaseDocument | None:
        if row is None:
            return None
        payload = row["payload"]
        content = (
            payload.decode("utf-8")
            if isinstance(payload, bytes)
            else payload
            if isinstance(payload, str)
            else _json_text(payload)
        )
        return WebReleaseDocument(
            release_id=row["release_id"],
            path=row["source_path"],
            sha256=row["sha256"],
            byte_count=row["byte_count"],
            content=content,
        )

    def current_web_release_document(self, path: str) -> WebReleaseDocument | None:
        with self._public_reads.connection() as connection, connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT release_id, source_path, sha256, byte_count, payload
                FROM web_current_documents WHERE source_path=%s
                """,
                (path,),
            )
            row = cursor.fetchone()
        return self._web_release_document(row)

    def web_release_document(self, release_id: str, path: str) -> WebReleaseDocument | None:
        with self._public_reads.connection() as connection, connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT d.release_id, d.source_path, d.sha256, b.byte_count, b.payload
                FROM web_release_documents d
                JOIN web_release_document_blobs b ON b.sha256=d.sha256
                WHERE d.release_id=%s AND d.source_path=%s
                """,
                (release_id, path),
            )
            row = cursor.fetchone()
        return self._web_release_document(row)

    def project_shards(self, release_id: str, count: int) -> Iterator[str]:
        """One connection, bounded batches, no historical or private documents."""
        paths = (f"projects/search/{n:03}.json" for n in range(1, count + 1))
        with mysql_connection(self._settings) as connection, connection.cursor() as cursor:
            for batch in batched(paths, 4):
                cursor.execute(
                    """
                    SELECT d.source_path, b.payload FROM web_release_documents d
                    JOIN web_release_document_blobs b ON b.sha256=d.sha256
                    WHERE d.release_id=%s AND d.source_path IN %s
                    """,
                    (release_id, batch),
                )
                documents = {r["source_path"]: r["payload"] for r in cursor.fetchall()}
                for path in batch:
                    yield documents[path]

    def web_release_paths(self, release_id: str) -> set[str]:
        """Check deliverability in one query without reading thousands of project bodies."""
        with mysql_connection(self._settings) as connection, connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT d.source_path FROM web_release_documents d
                JOIN web_release_document_blobs b ON b.sha256=d.sha256
                WHERE d.release_id=%s AND b.byte_count>0
                """,
                (release_id,),
            )
            return {row["source_path"] for row in cursor.fetchall()}

    def current_insight_reports(self) -> list[dict[str, Any]]:
        release = self.current_web_release()
        report_ids = release.get("report_ids", []) if release else []
        if not report_ids:
            return []
        placeholders = ",".join(["%s"] * len(report_ids))
        with mysql_connection(self._settings) as connection, connection.cursor() as cursor:
            cursor.execute(
                f"""
                SELECT report_id, report_type, period_start, period_end, topic, generated_at,
                       model, reasoning_effort, prompt_version, validation_status,
                       statistical_summary, narrative, metric_evidence, agent_run,
                       report_markdown
                FROM report_insight_reports
                WHERE report_id IN ({placeholders}) AND validation_status='validated'
                """,
                tuple(report_ids),
            )
            rows = cursor.fetchall()
        reports_by_id = {row["report_id"]: _decode_report_row(row) for row in rows}
        return [reports_by_id[report_id] for report_id in report_ids if report_id in reports_by_id]

    def insight_report(self, report_id: str) -> dict[str, Any] | None:
        with mysql_connection(self._settings) as connection, connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT report_id, report_type, period_start, period_end, topic, generated_at,
                       model, reasoning_effort, prompt_version, validation_status,
                       statistical_summary, narrative, metric_evidence, agent_run,
                       report_markdown
                FROM report_insight_reports
                WHERE report_id=%s AND validation_status='validated'
                """,
                (report_id,),
            )
            row = cursor.fetchone()
        return _decode_report_row(row) if row else None

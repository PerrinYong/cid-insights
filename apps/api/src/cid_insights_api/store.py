from __future__ import annotations

import hashlib
import json
import uuid
from typing import Any, Protocol

from cid_insights.storage.rds import (
    RdsSettings,
    upsert_core_snapshot,
    upsert_metrics_from_document,
)
from psycopg import Connection, connect
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from cid_insights_api.contracts import (
    MacroInsightSubmission,
    NormalizedSnapshotSubmission,
    ProjectInsightSubmission,
    PublicationSubmission,
    RawSnapshotSubmission,
    SubmissionReceipt,
    canonical_json_bytes,
)
from cid_insights_api.errors import ResourceDependencyMissing, SubmissionConflict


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

    def submit_publication(
        self, submission: PublicationSubmission, *, idempotency_key: str
    ) -> SubmissionReceipt: ...

    def submit_macro_insight(
        self, submission: MacroInsightSubmission, *, idempotency_key: str
    ) -> SubmissionReceipt: ...

    def current_publication(self) -> dict[str, Any] | None: ...

    def current_publication_document(self, path: str) -> dict[str, Any] | None: ...


SubmissionStore = ApiStore


def _payload_sha256(submission: Any) -> str:
    return hashlib.sha256(canonical_json_bytes(submission.model_dump(mode="json"))).hexdigest()


def _to_jsonb(value: Any) -> Jsonb:
    if hasattr(value, "model_dump"):
        value = value.model_dump(mode="json")
    return Jsonb(value)


def _document_identity(path: str) -> tuple[str, str]:
    parts = path.split("/")
    if len(parts) == 2 and parts[0] == "projects" and parts[1].endswith(".json"):
        return "project_detail", parts[1][:-5]
    return path.removesuffix(".json").replace("-", "_"), "root"


class PostgresApiStore:
    def __init__(self, settings: RdsSettings):
        self._settings = settings

    def _connect(self) -> Connection[Any]:
        return connect(
            self._settings.dsn,
            row_factory=dict_row,
            **self._settings.connection_arguments(),
        )

    def health(self) -> dict[str, Any]:
        with self._connect() as connection:
            connection.execute("SELECT 1").fetchone()
        return {"status": "ok"}

    @staticmethod
    def _existing_receipt(
        connection: Connection[Any],
        *,
        kind: str,
        idempotency_key: str,
        payload_sha256: str,
    ) -> SubmissionReceipt | None:
        row = connection.execute(
            """
            SELECT submission_id, submission_kind, idempotency_key,
                   payload_sha256, resource_id
            FROM cid_ops.api_submissions
            WHERE submission_kind = %s AND idempotency_key = %s
            """,
            (kind, idempotency_key),
        ).fetchone()
        if row is None:
            return None
        if row["payload_sha256"] != payload_sha256:
            raise SubmissionConflict(
                f"idempotency key {idempotency_key!r} was already used with different content"
            )
        return SubmissionReceipt(**row, replayed=True)

    @staticmethod
    def _record_receipt(
        connection: Connection[Any],
        *,
        kind: str,
        idempotency_key: str,
        payload_sha256: str,
        resource_id: str,
        metadata: dict[str, Any],
    ) -> SubmissionReceipt:
        receipt = SubmissionReceipt(
            submission_id=f"submission-{uuid.uuid4()}",
            submission_kind=kind,
            idempotency_key=idempotency_key,
            payload_sha256=payload_sha256,
            resource_id=resource_id,
        )
        connection.execute(
            """
            INSERT INTO cid_ops.api_submissions (
                submission_id, submission_kind, idempotency_key,
                payload_sha256, resource_id, metadata
            )
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            (
                receipt.submission_id,
                kind,
                idempotency_key,
                payload_sha256,
                resource_id,
                Jsonb(metadata),
            ),
        )
        return receipt

    def submit_raw_snapshot(
        self, submission: RawSnapshotSubmission, *, idempotency_key: str
    ) -> SubmissionReceipt:
        payload_sha256 = _payload_sha256(submission)
        snapshot = submission.snapshot
        contents = {item.source_id: item.content.encode("utf-8") for item in submission.files}
        with self._connect() as connection, connection.transaction():
            replay = self._existing_receipt(
                connection,
                kind="raw_snapshot",
                idempotency_key=idempotency_key,
                payload_sha256=payload_sha256,
            )
            if replay is not None:
                return replay
            existing = connection.execute(
                """
                SELECT manifest_sha256
                FROM cid_raw.source_snapshots
                WHERE snapshot_id = %s
                """,
                (snapshot.snapshot_id,),
            ).fetchone()
            manifest_sha256 = hashlib.sha256(
                canonical_json_bytes(snapshot.model_dump(mode="json"))
            ).hexdigest()
            if existing is not None and existing["manifest_sha256"] != manifest_sha256:
                raise SubmissionConflict(
                    f"raw snapshot {snapshot.snapshot_id} already exists with different content"
                )
            connection.execute(
                """
                INSERT INTO cid_raw.source_snapshots (
                    snapshot_id, repository, repository_url, branch, revision,
                    fetched_at, manifest_sha256, manifest
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (snapshot_id) DO NOTHING
                """,
                (
                    snapshot.snapshot_id,
                    snapshot.repository,
                    snapshot.repository_url,
                    snapshot.branch,
                    snapshot.revision,
                    snapshot.fetched_at,
                    manifest_sha256,
                    _to_jsonb(snapshot),
                ),
            )
            for source_file in snapshot.files:
                connection.execute(
                    """
                    INSERT INTO cid_raw.source_files (
                        snapshot_id, source_id, source_path, audience, archived,
                        sha256, byte_count, content
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (snapshot_id, source_id) DO NOTHING
                    """,
                    (
                        snapshot.snapshot_id,
                        source_file.source_id,
                        source_file.source_path,
                        source_file.audience,
                        source_file.archived,
                        source_file.sha256,
                        source_file.byte_count,
                        contents[source_file.source_id],
                    ),
                )
            return self._record_receipt(
                connection,
                kind="raw_snapshot",
                idempotency_key=idempotency_key,
                payload_sha256=payload_sha256,
                resource_id=snapshot.snapshot_id,
                metadata={"repository": snapshot.repository, "revision": snapshot.revision},
            )

    def submit_normalized_snapshot(
        self,
        submission: NormalizedSnapshotSubmission,
        *,
        idempotency_key: str,
    ) -> SubmissionReceipt:
        payload_sha256 = _payload_sha256(submission)
        snapshot = submission.snapshot
        with self._connect() as connection, connection.transaction():
            replay = self._existing_receipt(
                connection,
                kind="normalized_snapshot",
                idempotency_key=idempotency_key,
                payload_sha256=payload_sha256,
            )
            if replay is not None:
                return replay
            raw_snapshot = connection.execute(
                """
                SELECT snapshot_id FROM cid_raw.source_snapshots
                WHERE snapshot_id = %s
                """,
                (snapshot.source_snapshot_id,),
            ).fetchone()
            if raw_snapshot is None:
                raise ResourceDependencyMissing(
                    f"raw snapshot {snapshot.source_snapshot_id} must be uploaded first"
                )
            developer_count, project_count, record_count, issue_count = upsert_core_snapshot(
                connection,
                snapshot,
            )
            return self._record_receipt(
                connection,
                kind="normalized_snapshot",
                idempotency_key=idempotency_key,
                payload_sha256=payload_sha256,
                resource_id=snapshot.source_snapshot_id,
                metadata={
                    "developers": developer_count,
                    "projects": project_count,
                    "records": record_count,
                    "issues": issue_count,
                },
            )

    def submit_project_insight(
        self, submission: ProjectInsightSubmission, *, idempotency_key: str
    ) -> SubmissionReceipt:
        payload_sha256 = _payload_sha256(submission)
        analysis = submission.analysis
        run = submission.agent_run
        with self._connect() as connection, connection.transaction():
            replay = self._existing_receipt(
                connection,
                kind="project_insight",
                idempotency_key=idempotency_key,
                payload_sha256=payload_sha256,
            )
            if replay is not None:
                return replay
            project = connection.execute(
                "SELECT project_id FROM cid_core.projects WHERE project_id = %s",
                (analysis.project_id,),
            ).fetchone()
            if project is None:
                raise ResourceDependencyMissing(
                    f"project {analysis.project_id} must be uploaded before its Insight"
                )
            existing = connection.execute(
                """
                SELECT bundle_sha256 FROM cid_insight.project_analyses
                WHERE analysis_id = %s
                """,
                (analysis.analysis_id,),
            ).fetchone()
            if existing is not None and existing["bundle_sha256"] != payload_sha256:
                raise SubmissionConflict(
                    f"analysis {analysis.analysis_id} already exists with different content"
                )
            publishable = run.status == "success" and not analysis.quality.review_required
            if publishable:
                connection.execute(
                    """
                    UPDATE cid_insight.project_analyses
                    SET is_current = FALSE
                    WHERE project_id = %s
                    """,
                    (analysis.project_id,),
                )
            connection.execute(
                """
                INSERT INTO cid_insight.project_analyses (
                    analysis_id, project_id, analyzed_at, agent, model,
                    execution_surface, reasoning_effort, prompt_version,
                    analysis_schema_version, taxonomy_version, source_fingerprint,
                    status, analysis_confidence, evidence_coverage, bundle_sha256,
                    artifact_path, analysis, evidence, agent_run, analysis_job,
                    execution, source_snapshots, research_attempts, review_resolution,
                    brief_markdown, is_current
                )
                VALUES (
                    %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
                    %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
                )
                ON CONFLICT (analysis_id) DO NOTHING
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
                    analysis.schema_version,
                    run.taxonomy_version,
                    run.source_fingerprint,
                    run.status,
                    analysis.quality.analysis_confidence,
                    analysis.quality.evidence_coverage,
                    payload_sha256,
                    f"api://project-insights/{analysis.analysis_id}",
                    _to_jsonb(analysis),
                    _to_jsonb(submission.evidence),
                    _to_jsonb(run),
                    _to_jsonb(submission.analysis_job) if submission.analysis_job else None,
                    _to_jsonb(submission.execution) if submission.execution else None,
                    _to_jsonb(submission.source_snapshots) if submission.source_snapshots else None,
                    _to_jsonb(submission.research_attempts)
                    if submission.research_attempts
                    else None,
                    _to_jsonb(submission.review_resolution)
                    if submission.review_resolution
                    else None,
                    submission.brief_markdown,
                    publishable,
                ),
            )
            for evidence in submission.evidence.evidence:
                connection.execute(
                    """
                    INSERT INTO cid_insight.evidence_items (
                        analysis_id, evidence_id, source_type, source_url,
                        source_snapshot_id, accessed_at, strength, supports,
                        excerpt, payload
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (analysis_id, evidence_id) DO NOTHING
                    """,
                    (
                        analysis.analysis_id,
                        evidence.evidence_id,
                        evidence.source_type,
                        str(evidence.source_url),
                        evidence.source_snapshot_id,
                        evidence.accessed_at,
                        evidence.strength,
                        Jsonb(evidence.supports),
                        evidence.excerpt,
                        _to_jsonb(evidence),
                    ),
                )
            if submission.source_snapshots is not None:
                for snapshot in submission.source_snapshots.snapshots:
                    connection.execute(
                        """
                        INSERT INTO cid_insight.evidence_source_snapshots (
                            analysis_id, snapshot_id, source_url, captured_at,
                            content_format, content_sha256, byte_count, truncated,
                            content, payload
                        )
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                        ON CONFLICT (analysis_id, snapshot_id) DO NOTHING
                        """,
                        (
                            analysis.analysis_id,
                            snapshot.snapshot_id,
                            str(snapshot.source_url),
                            snapshot.captured_at,
                            snapshot.content_format,
                            snapshot.content_sha256,
                            snapshot.byte_count,
                            snapshot.truncated,
                            submission.source_snapshot_contents[snapshot.snapshot_id].encode(
                                "utf-8"
                            ),
                            _to_jsonb(snapshot),
                        ),
                    )
            return self._record_receipt(
                connection,
                kind="project_insight",
                idempotency_key=idempotency_key,
                payload_sha256=payload_sha256,
                resource_id=analysis.analysis_id,
                metadata={
                    "project_id": analysis.project_id,
                    "agent": run.agent,
                    "model": run.model,
                    "publishable": publishable,
                },
            )

    def submit_publication(
        self, submission: PublicationSubmission, *, idempotency_key: str
    ) -> SubmissionReceipt:
        payload_sha256 = _payload_sha256(submission)
        manifest = submission.manifest
        with self._connect() as connection, connection.transaction():
            replay = self._existing_receipt(
                connection,
                kind="publication",
                idempotency_key=idempotency_key,
                payload_sha256=payload_sha256,
            )
            if replay is not None:
                return replay
            existing = connection.execute(
                """
                SELECT manifest_sha256 FROM cid_analytics.publication_versions
                WHERE data_version = %s
                """,
                (manifest.data_version,),
            ).fetchone()
            manifest_sha256 = hashlib.sha256(
                canonical_json_bytes(manifest.model_dump(mode="json"))
            ).hexdigest()
            if existing is not None and existing["manifest_sha256"] != manifest_sha256:
                raise SubmissionConflict(
                    f"publication {manifest.data_version} already exists with different content"
                )
            connection.execute("UPDATE cid_analytics.publication_versions SET is_current = FALSE")
            connection.execute(
                """
                INSERT INTO cid_analytics.publication_versions (
                    data_version, generated_at, manifest_sha256, manifest, is_current
                )
                VALUES (%s, %s, %s, %s, TRUE)
                ON CONFLICT (data_version) DO UPDATE SET is_current = TRUE
                """,
                (
                    manifest.data_version,
                    manifest.generated_at,
                    manifest_sha256,
                    _to_jsonb(manifest),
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
            manifest_files = {item.path: item for item in manifest.files}
            for document in submission.documents:
                document_type, document_key = _document_identity(document.path)
                metadata = manifest_files[document.path]
                payload = json.loads(document.content)
                connection.execute(
                    """
                    INSERT INTO cid_analytics.publication_documents (
                        data_version, document_type, document_key, source_path,
                        sha256, byte_count, payload
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (data_version, document_type, document_key)
                    DO UPDATE SET synced_at = clock_timestamp()
                    """,
                    (
                        manifest.data_version,
                        document_type,
                        document_key,
                        document.path,
                        metadata.sha256,
                        metadata.byte_count,
                        Jsonb(payload),
                    ),
                )
                upsert_metrics_from_document(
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
            return self._record_receipt(
                connection,
                kind="publication",
                idempotency_key=idempotency_key,
                payload_sha256=payload_sha256,
                resource_id=manifest.data_version,
                metadata={"document_count": len(submission.documents)},
            )

    def submit_macro_insight(
        self, submission: MacroInsightSubmission, *, idempotency_key: str
    ) -> SubmissionReceipt:
        payload_sha256 = _payload_sha256(submission)
        report = submission.report
        job = submission.job
        run = submission.agent_run
        with self._connect() as connection, connection.transaction():
            replay = self._existing_receipt(
                connection,
                kind="macro_insight",
                idempotency_key=idempotency_key,
                payload_sha256=payload_sha256,
            )
            if replay is not None:
                return replay
            publication = connection.execute(
                """
                SELECT data_version FROM cid_analytics.publication_versions
                WHERE data_version = %s
                """,
                (report.data_version,),
            ).fetchone()
            if publication is None:
                raise ResourceDependencyMissing(
                    f"publication {report.data_version} must be uploaded before its Macro Insight"
                )
            existing = connection.execute(
                """
                SELECT bundle_sha256 FROM cid_analytics.macro_insight_reports
                WHERE report_id = %s
                """,
                (report.report_id,),
            ).fetchone()
            if existing is not None and existing["bundle_sha256"] != payload_sha256:
                raise SubmissionConflict(
                    f"macro report {report.report_id} already exists with different content"
                )
            job_sha256 = hashlib.sha256(
                canonical_json_bytes(job.model_dump(mode="json"))
            ).hexdigest()
            connection.execute(
                """
                INSERT INTO cid_analytics.macro_insight_jobs (
                    macro_job_id, report_id, data_version, report_type,
                    period_start, period_end, topic, prompt_version,
                    report_schema_version, taxonomy_version, quality_policy_version,
                    triggered_via, requested_at, job_sha256, artifact_path, payload
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (macro_job_id) DO NOTHING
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
                    job_sha256,
                    f"api://macro-insights/{report.report_id}",
                    _to_jsonb(job),
                ),
            )
            is_current = report.review_status == "approved"
            if is_current:
                connection.execute(
                    """
                    UPDATE cid_analytics.macro_insight_reports
                    SET is_current = FALSE
                    WHERE report_type = %s AND topic IS NOT DISTINCT FROM %s
                    """,
                    (report.report_type, report.topic),
                )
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
                ON CONFLICT (report_id) DO NOTHING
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
                    payload_sha256,
                    f"api://macro-insights/{report.report_id}",
                    _to_jsonb(report),
                    _to_jsonb(submission.evidence),
                    _to_jsonb(run),
                    submission.report_markdown,
                    is_current,
                ),
            )
            return self._record_receipt(
                connection,
                kind="macro_insight",
                idempotency_key=idempotency_key,
                payload_sha256=payload_sha256,
                resource_id=report.report_id,
                metadata={
                    "data_version": report.data_version,
                    "model": run.model,
                    "review_status": report.review_status,
                },
            )

    def current_publication(self) -> dict[str, Any] | None:
        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT data_version, generated_at, manifest
                FROM cid_analytics.publication_versions
                WHERE is_current
                """
            ).fetchone()
        return dict(row) if row is not None else None

    def current_publication_document(self, path: str) -> dict[str, Any] | None:
        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT document.payload
                FROM cid_analytics.publication_documents AS document
                JOIN cid_analytics.publication_versions AS version
                  ON version.data_version = document.data_version
                WHERE version.is_current AND document.source_path = %s
                """,
                (path,),
            ).fetchone()
        return row["payload"] if row is not None else None


PostgresSubmissionStore = PostgresApiStore

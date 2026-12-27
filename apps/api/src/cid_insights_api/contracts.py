from __future__ import annotations

import hashlib
import json
from datetime import date
from pathlib import PurePosixPath
from typing import Any, Literal

from cid_insights.analysis_provenance import model_meets_minimum_family
from cid_insights.contracts.analysis import (
    AgentRun,
    AnalysisExecutionRecord,
    AnalysisJob,
    EvidenceCollection,
    ProjectAnalysis,
    ResearchSourceSnapshotCollection,
)
from cid_insights.contracts.base import ContractModel
from cid_insights.contracts.macro import (
    MacroAgentRun,
    MacroEvidenceMap,
    MacroInsightBundle,
    MacroInsightJob,
    MacroInsightReport,
)
from cid_insights.contracts.research import ResearchAttemptLedger
from cid_insights.contracts.review import HumanReviewResolution
from cid_insights.contracts.serving import ServingFile, ServingManifest
from cid_insights.contracts.source import ParsedSourceSnapshot, UpstreamSnapshot
from pydantic import Field, model_validator

WEB_RELEASE_MAX_DOCUMENT_BYTES = 500_000
WEB_RELEASE_FORBIDDEN_DOCUMENTS = frozenset({"analytics.json", "canonical.json", "projects.json"})
WEB_RELEASE_REQUIRED_DOCUMENTS = frozenset(
    {
        "overview.json",
        "projects/index.json",
        "projects/pages/001.json",
        "analytics/overview.json",
        "analytics/trends.json",
        "analytics/landscape.json",
    }
)


def _is_forbidden_web_release_path(path: str) -> bool:
    path_parts = PurePosixPath(path).parts
    return (
        path in WEB_RELEASE_FORBIDDEN_DOCUMENTS
        or PurePosixPath(path).name in WEB_RELEASE_FORBIDDEN_DOCUMENTS
        or "observations" in path_parts
        or "association-rules" in path_parts
    )


def canonical_json_bytes(value: Any) -> bytes:
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    ).encode("utf-8")


def _validate_utf8_content_integrity(
    *,
    content_text: str,
    expected_byte_count: int,
    expected_sha256: str,
    subject: str,
) -> None:
    content = content_text.encode("utf-8")
    if len(content) != expected_byte_count:
        raise ValueError(f"byte_count mismatch for {subject}")
    if hashlib.sha256(content).hexdigest() != expected_sha256:
        raise ValueError(f"sha256 mismatch for {subject}")


class RawSourceFileContent(ContractModel):
    source_id: str
    content: str = Field(max_length=5_000_000)


class RawSnapshotSubmission(ContractModel):
    schema_version: Literal["1.0"] = "1.0"
    snapshot: UpstreamSnapshot
    files: list[RawSourceFileContent] = Field(min_length=1, max_length=32)

    @model_validator(mode="after")
    def files_match_manifest(self) -> RawSnapshotSubmission:
        contents = {item.source_id: item.content for item in self.files}
        if len(contents) != len(self.files):
            raise ValueError("raw source_id values must be unique")
        expected_ids = {item.source_id for item in self.snapshot.files}
        if set(contents) != expected_ids:
            raise ValueError("raw submission files must exactly match the snapshot manifest")
        for item in self.snapshot.files:
            _validate_utf8_content_integrity(
                content_text=contents[item.source_id],
                expected_byte_count=item.byte_count,
                expected_sha256=item.sha256,
                subject=f"raw source {item.source_id}",
            )
        return self


class NormalizedSnapshotSubmission(ContractModel):
    schema_version: Literal["1.0"] = "1.0"
    snapshot: ParsedSourceSnapshot


class ProjectInsightSubmission(ContractModel):
    schema_version: Literal["1.0"] = "1.0"
    analysis: ProjectAnalysis
    evidence: EvidenceCollection
    agent_run: AgentRun
    brief_markdown: str = Field(min_length=1, max_length=100_000)
    analysis_job: AnalysisJob | None = None
    execution: AnalysisExecutionRecord | None = None
    source_snapshots: ResearchSourceSnapshotCollection | None = None
    source_snapshot_contents: dict[str, str] = Field(default_factory=dict)
    research_attempts: ResearchAttemptLedger | None = None
    review_resolution: HumanReviewResolution | None = None

    @model_validator(mode="after")
    def validate_bundle(self) -> ProjectInsightSubmission:
        project_ids = {
            self.analysis.project_id,
            self.evidence.project_id,
            self.agent_run.project_id,
        }
        for optional in (
            self.analysis_job,
            self.execution,
            self.source_snapshots,
            self.research_attempts,
            self.review_resolution,
        ):
            if optional is not None:
                project_ids.add(optional.project_id)
        if len(project_ids) != 1:
            raise ValueError("project_id must match throughout a project Insight submission")
        if self.analysis.schema_version != "2.2":
            raise ValueError("online project Insight submissions require Project Analysis 2.2")
        if not model_meets_minimum_family(self.agent_run.model, "gpt-5.6"):
            raise ValueError("online project Insight submissions require GPT-5.6 or later")
        if (
            self.analysis_job is not None
            and self.analysis_job.schema_version == "1.3"
            and (
                self.agent_run.model != self.analysis_job.required_model
                or self.agent_run.reasoning_effort != self.analysis_job.required_reasoning_effort
                or self.agent_run.service_tier != self.analysis_job.required_service_tier
            )
        ):
            raise ValueError("online project Insight run must match the Job model policy")
        if self.agent_run.status == "failed":
            raise ValueError("failed Agent runs cannot be submitted")
        if self.source_snapshots is None and self.source_snapshot_contents:
            raise ValueError("source snapshot contents require a source snapshot manifest")
        expected_snapshot_ids = (
            {snapshot.snapshot_id for snapshot in self.source_snapshots.snapshots}
            if self.source_snapshots is not None
            else set()
        )
        if set(self.source_snapshot_contents) != expected_snapshot_ids:
            raise ValueError("source snapshot contents must exactly match the manifest")
        if self.source_snapshots is not None:
            by_id = {snapshot.snapshot_id: snapshot for snapshot in self.source_snapshots.snapshots}
            for snapshot_id, content_text in self.source_snapshot_contents.items():
                metadata = by_id[snapshot_id]
                _validate_utf8_content_integrity(
                    content_text=content_text,
                    expected_byte_count=metadata.byte_count,
                    expected_sha256=metadata.content_sha256,
                    subject=f"evidence snapshot {snapshot_id}",
                )
        return self


class ServingDocumentSubmission(ContractModel):
    path: str = Field(min_length=1, max_length=240)
    content: str = Field(min_length=2, max_length=64_000_000)


class AnalyticsDocumentSubmission(ServingDocumentSubmission):
    """Full research inputs only; the API still limits the decompressed HTTP body."""

    content: str = Field(min_length=2, max_length=128_000_000)


def _validate_json_object_document(document: ServingDocumentSubmission, *, subject: str) -> None:
    if not isinstance(json.loads(document.content), dict):
        raise ValueError(f"{subject} must contain a JSON object")


def _validate_web_release_document(document: ServingDocumentSubmission) -> None:
    if _is_forbidden_web_release_path(document.path):
        raise ValueError(f"forbidden Web Release document: {document.path}")
    byte_count = len(document.content.encode("utf-8"))
    if byte_count > WEB_RELEASE_MAX_DOCUMENT_BYTES:
        raise ValueError(
            f"Web Release document exceeds {WEB_RELEASE_MAX_DOCUMENT_BYTES} bytes: {document.path}"
        )
    payload = json.loads(document.content)
    if not isinstance(payload, dict):
        raise ValueError(f"Web Release document {document.path} must contain a JSON object")
    pending: list[Any] = [payload]
    while pending:
        value = pending.pop()
        if isinstance(value, dict):
            if value.get("association_rules"):
                raise ValueError("Web Release must not contain association_rules")
            if value.get("observations"):
                raise ValueError("Web Release must not contain research observations")
            pending.extend(value.values())
        elif isinstance(value, list):
            pending.extend(value)


class AnalyticsSubmission(ContractModel):
    """A frozen deterministic analytics run, without per-project Web documents."""

    schema_version: Literal["1.0"] = "1.0"
    analytics_run_id: str = Field(pattern=r"^analytics-[a-zA-Z0-9._-]+$")
    run_type: Literal["current", "weekly", "monthly", "trend", "quarterly", "topic"]
    period_start: date
    period_end: date
    manifest: ServingManifest
    documents: list[AnalyticsDocumentSubmission] = Field(min_length=2, max_length=8)

    @model_validator(mode="after")
    def validate_analytics_documents(self) -> AnalyticsSubmission:
        if self.period_end < self.period_start:
            raise ValueError("analytics period_end must not precede period_start")
        documents = {document.path: document for document in self.documents}
        if len(documents) != len(self.documents):
            raise ValueError("analytics document paths must be unique")
        required_paths = {"overview.json", "analytics.json"}
        if not required_paths.issubset(documents):
            raise ValueError("analytics submissions require overview.json and analytics.json")
        if any(path.startswith("projects/") or path == "canonical.json" for path in documents):
            raise ValueError("analytics submissions cannot contain per-project or canonical data")
        manifest_files = {item.path: item for item in self.manifest.files}
        for path, document in documents.items():
            expected = manifest_files.get(path)
            if expected is None:
                raise ValueError(f"analytics document {path} is absent from the serving manifest")
            _validate_utf8_content_integrity(
                content_text=document.content,
                expected_byte_count=expected.byte_count,
                expected_sha256=expected.sha256,
                subject=f"analytics document {path}",
            )
            if not isinstance(json.loads(document.content), dict):
                raise ValueError(f"analytics document {path} must contain a JSON object")
        return self


class InsightReportSubmission(ContractModel):
    """A deterministically validated LLM narrative bound to one analytics run."""

    schema_version: Literal["1.0"] = "1.0"
    analytics_run_id: str = Field(pattern=r"^analytics-[a-zA-Z0-9._-]+$")
    job: MacroInsightJob
    report: MacroInsightReport
    evidence: MacroEvidenceMap
    agent_run: MacroAgentRun
    report_markdown: str = Field(min_length=1, max_length=300_000)

    @model_validator(mode="after")
    def validate_report_bundle(self) -> InsightReportSubmission:
        MacroInsightSubmission(
            job=self.job,
            report=self.report,
            evidence=self.evidence,
            agent_run=self.agent_run,
            report_markdown=self.report_markdown,
        )
        if self.report.validation_status != "validated":
            raise ValueError("only deterministically validated reports may be submitted")
        if self.agent_run.status != "success":
            raise ValueError("only successful Macro Agent runs may be submitted")
        return self


class WebReleaseDocumentBatchSubmission(ContractModel):
    """A bounded, retryable batch staged before a Web Release is committed."""

    schema_version: Literal["1.0"] = "1.0"
    release_id: str = Field(pattern=r"^web-release-[a-zA-Z0-9._-]+$")
    documents: list[ServingDocumentSubmission] = Field(min_length=1, max_length=512)

    @model_validator(mode="after")
    def validate_documents(self) -> WebReleaseDocumentBatchSubmission:
        paths = [document.path for document in self.documents]
        if len(paths) != len(set(paths)):
            raise ValueError("staged Web Release document paths must be unique")
        for document in self.documents:
            _validate_json_object_document(
                document,
                subject=f"staged Web Release document {document.path}",
            )
            _validate_web_release_document(document)
        return self


def _validate_web_release_manifest(manifest: ServingManifest) -> None:
    manifest_files = {item.path: item for item in manifest.files}
    if len(manifest_files) != len(manifest.files):
        raise ValueError("Web Release manifest paths must be unique")
    forbidden = {path for path in manifest_files if _is_forbidden_web_release_path(path)}
    if forbidden:
        raise ValueError(f"Web Release manifest contains forbidden documents: {sorted(forbidden)}")
    missing = WEB_RELEASE_REQUIRED_DOCUMENTS.difference(manifest_files)
    if missing:
        raise ValueError(f"Web Release manifest is missing browser documents: {sorted(missing)}")
    oversized = [
        item.path for item in manifest.files if item.byte_count > WEB_RELEASE_MAX_DOCUMENT_BYTES
    ]
    if oversized:
        raise ValueError(f"Web Release manifest contains oversized documents: {oversized}")
    blob_sizes: dict[str, int] = {}
    for item in manifest.files:
        existing_size = blob_sizes.setdefault(item.sha256, item.byte_count)
        if existing_size != item.byte_count:
            raise ValueError("Web Release manifest assigns multiple sizes to one hash")


class WebReleaseUploadPlanRequest(ContractModel):
    """Describe a release before upload so existing content-addressed blobs can be reused."""

    schema_version: Literal["1.0"] = "1.0"
    release_id: str = Field(pattern=r"^web-release-[a-zA-Z0-9._-]+$")
    manifest: ServingManifest

    @model_validator(mode="after")
    def validate_manifest(self) -> WebReleaseUploadPlanRequest:
        _validate_web_release_manifest(self.manifest)
        return self


class WebReleaseUploadPlan(ContractModel):
    """The minimal set of documents whose content is absent from persistent storage."""

    schema_version: Literal["1.0"] = "1.0"
    release_id: str = Field(pattern=r"^web-release-[a-zA-Z0-9._-]+$")
    document_count: int = Field(ge=0)
    total_byte_count: int = Field(ge=0)
    upload_documents: list[ServingFile]
    upload_byte_count: int = Field(ge=0)
    reusable_document_count: int = Field(ge=0)
    reusable_byte_count: int = Field(ge=0)

    @model_validator(mode="after")
    def validate_totals(self) -> WebReleaseUploadPlan:
        if self.document_count != len(self.upload_documents) + self.reusable_document_count:
            raise ValueError("Web Release upload plan document counts do not reconcile")
        if self.total_byte_count != self.upload_byte_count + self.reusable_byte_count:
            raise ValueError("Web Release upload plan byte counts do not reconcile")
        return self


class WebReleaseSubmission(ContractModel):
    """A small commit record that atomically promotes already staged documents."""

    schema_version: Literal["1.0"] = "1.0"
    release_id: str = Field(pattern=r"^web-release-[a-zA-Z0-9._-]+$")
    analytics_run_id: str = Field(pattern=r"^analytics-[a-zA-Z0-9._-]+$")
    report_ids: list[str] = Field(default_factory=list)
    source_revision: str = Field(min_length=1, max_length=160)
    project_dataset_fingerprint: str = Field(pattern=r"^[a-f0-9]{64}$")
    manifest: ServingManifest

    @model_validator(mode="after")
    def validate_release_references(self) -> WebReleaseSubmission:
        if len(self.report_ids) != len(set(self.report_ids)):
            raise ValueError("Web Release report_ids must be unique")
        _validate_web_release_manifest(self.manifest)
        return self


class MacroInsightSubmission(ContractModel):
    schema_version: Literal["1.0"] = "1.0"
    job: MacroInsightJob
    report: MacroInsightReport
    evidence: MacroEvidenceMap
    agent_run: MacroAgentRun
    report_markdown: str = Field(min_length=1, max_length=300_000)

    @model_validator(mode="after")
    def validate_bundle(self) -> MacroInsightSubmission:
        MacroInsightBundle(
            job=self.job,
            report=self.report,
            evidence=self.evidence,
            run=self.agent_run,
        )
        if not model_meets_minimum_family(self.agent_run.model, "gpt-5.6"):
            raise ValueError("online Macro Insight submissions require GPT-5.6 or later")
        if self.agent_run.reasoning_effort != "medium":
            raise ValueError("online Macro Insight submissions require medium reasoning")
        if self.job.schema_version == "1.1" and (
            self.agent_run.model != self.job.required_model
            or self.agent_run.reasoning_effort != self.job.required_reasoning_effort
            or self.agent_run.service_tier != self.job.required_service_tier
        ):
            raise ValueError("online Macro Insight run must match the Job model policy")
        if self.agent_run.status == "failed":
            raise ValueError("failed Macro Agent runs cannot be submitted")
        return self


class SubmissionReceipt(ContractModel):
    submission_id: str
    submission_kind: Literal[
        "raw_snapshot",
        "normalized_snapshot",
        "project_insight",
        "analytics",
        "insight_report",
        "web_release_document_batch",
        "web_release",
    ]
    idempotency_key: str
    payload_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    resource_id: str
    replayed: bool = False

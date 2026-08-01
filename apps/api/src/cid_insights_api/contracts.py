from __future__ import annotations

import hashlib
import json
from datetime import date
from typing import Any, Literal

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
    MacroInsightReview,
)
from cid_insights.contracts.research import ResearchAttemptLedger
from cid_insights.contracts.review import HumanReviewResolution
from cid_insights.contracts.serving import ServingManifest
from cid_insights.contracts.source import ParsedSourceSnapshot, UpstreamSnapshot
from pydantic import Field, model_validator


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
        if self.analysis.schema_version != "2.1":
            raise ValueError("online project Insight submissions require Project Analysis 2.1")
        if not self.agent_run.model.lower().startswith("gpt-5.6"):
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
    content: str = Field(min_length=2, max_length=10_000_000)


def _validate_complete_serving_documents(
    manifest: ServingManifest,
    documents: list[ServingDocumentSubmission],
) -> None:
    documents_by_path = {document.path: document for document in documents}
    if len(documents_by_path) != len(documents):
        raise ValueError("Web Release document paths must be unique")
    manifest_files = {item.path: item for item in manifest.files}
    if set(documents_by_path) != set(manifest_files):
        raise ValueError("Web Release documents must exactly match the serving manifest")
    for path, document in documents_by_path.items():
        expected = manifest_files[path]
        _validate_utf8_content_integrity(
            content_text=document.content,
            expected_byte_count=expected.byte_count,
            expected_sha256=expected.sha256,
            subject=f"Web Release document {path}",
        )
        if not isinstance(json.loads(document.content), dict):
            raise ValueError(f"Web Release document {path} must contain a JSON object")


class AnalyticsSubmission(ContractModel):
    """A frozen deterministic analytics run, without per-project Web documents."""

    schema_version: Literal["1.0"] = "1.0"
    analytics_run_id: str = Field(pattern=r"^analytics-[a-zA-Z0-9._-]+$")
    run_type: Literal["current", "weekly", "monthly", "trend", "quarterly", "topic"]
    period_start: date
    period_end: date
    manifest: ServingManifest
    documents: list[ServingDocumentSubmission] = Field(min_length=2, max_length=8)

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
    """A reviewed LLM narrative bound to one frozen analytics run."""

    schema_version: Literal["1.0"] = "1.0"
    analytics_run_id: str = Field(pattern=r"^analytics-[a-zA-Z0-9._-]+$")
    job: MacroInsightJob
    report: MacroInsightReport
    evidence: MacroEvidenceMap
    agent_run: MacroAgentRun
    review: MacroInsightReview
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
        if self.review.report_id != self.report.report_id:
            raise ValueError("Owner review report_id must match the macro report")
        if self.review.decision != "approved":
            raise ValueError("only Owner-approved reports may be submitted")
        return self


class WebReleaseSubmission(ContractModel):
    """A lightweight release record plus the single replaceable Web projection."""

    schema_version: Literal["1.0"] = "1.0"
    release_id: str = Field(pattern=r"^web-release-[a-zA-Z0-9._-]+$")
    analytics_run_id: str = Field(pattern=r"^analytics-[a-zA-Z0-9._-]+$")
    report_ids: list[str] = Field(default_factory=list)
    source_revision: str = Field(min_length=1, max_length=160)
    project_dataset_fingerprint: str = Field(pattern=r"^[a-f0-9]{64}$")
    manifest: ServingManifest
    documents: list[ServingDocumentSubmission] = Field(min_length=1)

    @model_validator(mode="after")
    def documents_match_release(self) -> WebReleaseSubmission:
        _validate_complete_serving_documents(self.manifest, self.documents)
        if len(self.report_ids) != len(set(self.report_ids)):
            raise ValueError("Web Release report_ids must be unique")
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
        if not self.agent_run.model.lower().startswith("gpt-5.6"):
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
        "web_release",
    ]
    idempotency_key: str
    payload_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    resource_id: str
    replayed: bool = False

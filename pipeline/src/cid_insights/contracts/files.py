from __future__ import annotations

import hashlib
import json
from pathlib import Path

from cid_insights.contracts.analysis import (
    AgentRun,
    AnalysisBundle,
    AnalysisExecutionRecord,
    AnalysisJob,
    ContentQualitySelfReview,
    EvidenceCollection,
    ProjectAnalysis,
    ResearchSourceSnapshotCollection,
)
from cid_insights.contracts.analytical import AnalyticalSnapshotManifest
from cid_insights.contracts.identity import IdentityReviewReport, ProjectIdentityPolicy
from cid_insights.contracts.link_health import LinkHealthPolicy, LinkHealthSnapshot
from cid_insights.contracts.macro import (
    MacroAgentRun,
    MacroEvidenceMap,
    MacroInsightJob,
    MacroInsightReport,
)
from cid_insights.contracts.metrics import AnalyticsPayload
from cid_insights.contracts.research import (
    RESEARCH_ATTEMPT_LEDGER_FILENAME,
    ResearchAttemptLedger,
)
from cid_insights.contracts.research_analytics import ResearchAnalyticsPayload
from cid_insights.contracts.review import AutomatedReviewDecision, HumanReviewResolution
from cid_insights.contracts.serving import (
    AnalysisHealthPayload,
    DataHealthPayload,
    OverviewPayload,
    PresentationCoverageManifest,
    PresentationCoverageSummary,
    PresentationPayload,
    ProjectDetailPayload,
    ProjectIndexPayload,
    ReportsPayload,
    ServingManifest,
    VersionHistoryPayload,
)
from cid_insights.contracts.source import (
    ChangeSet,
    ParsedSourceSnapshot,
    SourceManifest,
    UpstreamSnapshot,
)

ANALYSIS_BUNDLE_FILENAMES = (
    "project-analysis.json",
    "project-brief.md",
    "evidence.json",
    "agent-run.json",
)
ANALYSIS_JOB_FILENAME = "analysis-job.json"
ANALYSIS_EXECUTION_RECORD_FILENAME = "analysis-execution.json"
CONTENT_QUALITY_SELF_REVIEW_FILENAME = "content-quality-self-review.json"
RESEARCH_SOURCE_SNAPSHOT_MANIFEST = "source-snapshots.json"
MAX_RESEARCH_SOURCE_SNAPSHOT_TOTAL_BYTES = 1_500_000

PUBLIC_SCHEMA_MODELS = {
    "analysis-job.schema.json": AnalysisJob,
    "analysis-execution.schema.json": AnalysisExecutionRecord,
    "content-quality-self-review.schema.json": ContentQualitySelfReview,
    "project-analysis.schema.json": ProjectAnalysis,
    "evidence.schema.json": EvidenceCollection,
    "research-source-snapshots.schema.json": ResearchSourceSnapshotCollection,
    "research-attempts.schema.json": ResearchAttemptLedger,
    "agent-run.schema.json": AgentRun,
    "macro-insight-job.schema.json": MacroInsightJob,
    "macro-insight-report.schema.json": MacroInsightReport,
    "macro-evidence-map.schema.json": MacroEvidenceMap,
    "macro-agent-run.schema.json": MacroAgentRun,
    "source-manifest.schema.json": SourceManifest,
    "upstream-snapshot.schema.json": UpstreamSnapshot,
    "parsed-source-snapshot.schema.json": ParsedSourceSnapshot,
    "change-set.schema.json": ChangeSet,
    "project-identity-policy.schema.json": ProjectIdentityPolicy,
    "identity-review.schema.json": IdentityReviewReport,
    "link-health-policy.schema.json": LinkHealthPolicy,
    "link-health-snapshot.schema.json": LinkHealthSnapshot,
    "review-decision.schema.json": AutomatedReviewDecision,
    "review-resolution.schema.json": HumanReviewResolution,
    "overview.schema.json": OverviewPayload,
    "presentation.schema.json": PresentationPayload,
    "presentation-coverage.schema.json": PresentationCoverageManifest,
    "presentation-coverage-summary.schema.json": PresentationCoverageSummary,
    "analytics.schema.json": AnalyticsPayload,
    "research-analytics.schema.json": ResearchAnalyticsPayload,
    "project-index.schema.json": ProjectIndexPayload,
    "project-detail.schema.json": ProjectDetailPayload,
    "reports.schema.json": ReportsPayload,
    "analysis-health.schema.json": AnalysisHealthPayload,
    "data-health.schema.json": DataHealthPayload,
    "version-history.schema.json": VersionHistoryPayload,
    "serving-manifest.schema.json": ServingManifest,
    "analytical-snapshot-manifest.schema.json": AnalyticalSnapshotManifest,
}


def analysis_bundle_sha256(directory: Path) -> str | None:
    """Hash the exact Agent-owned bundle files, including referenced source snapshots."""
    try:
        relative_paths = analysis_bundle_relative_paths(directory)
    except (ValueError, OSError):
        return None
    digest = hashlib.sha256()
    for relative_path in relative_paths:
        path = directory / relative_path
        digest.update(relative_path.as_posix().encode("utf-8"))
        digest.update(b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()


def required_analysis_bundle_filenames(job: AnalysisJob | None = None) -> tuple[str, ...]:
    required = ANALYSIS_BUNDLE_FILENAMES
    if job is not None and job.evidence_snapshot_requirement == "required":
        required = (*required, RESEARCH_SOURCE_SNAPSHOT_MANIFEST)
    if job is not None and job.analysis_mode == "content_quality_refresh":
        required = (*required, CONTENT_QUALITY_SELF_REVIEW_FILENAME)
    return required


def analysis_output_is_complete(directory: Path, job: AnalysisJob | None = None) -> bool:
    return all(
        (directory / filename).is_file() for filename in required_analysis_bundle_filenames(job)
    )


def _load_research_source_snapshots(
    directory: Path,
) -> ResearchSourceSnapshotCollection | None:
    manifest_path = directory / RESEARCH_SOURCE_SNAPSHOT_MANIFEST
    if not manifest_path.is_file():
        return None
    snapshots = ResearchSourceSnapshotCollection.model_validate_json(
        manifest_path.read_text(encoding="utf-8")
    )
    total_byte_count = 0
    for snapshot in snapshots.snapshots:
        relative_path = Path(snapshot.content_path)
        content_path = directory / relative_path
        if not content_path.is_file():
            raise FileNotFoundError(f"source snapshot content is missing: {snapshot.content_path}")
        content = content_path.read_bytes()
        total_byte_count += len(content)
        if len(content) != snapshot.byte_count:
            raise ValueError(
                f"{snapshot.snapshot_id} byte_count does not match {snapshot.content_path}"
            )
        if hashlib.sha256(content).hexdigest() != snapshot.content_sha256:
            raise ValueError(
                f"{snapshot.snapshot_id} content_sha256 does not match {snapshot.content_path}"
            )
        try:
            content.decode("utf-8")
        except UnicodeDecodeError as error:
            raise ValueError(f"{snapshot.snapshot_id} content must be valid UTF-8 text") from error
    if total_byte_count > MAX_RESEARCH_SOURCE_SNAPSHOT_TOTAL_BYTES:
        raise ValueError(
            "research source snapshots exceed the per-bundle total byte limit "
            f"({total_byte_count} > {MAX_RESEARCH_SOURCE_SNAPSHOT_TOTAL_BYTES})"
        )
    return snapshots


def analysis_bundle_relative_paths(directory: Path) -> tuple[Path, ...]:
    core_paths = tuple(Path(filename) for filename in ANALYSIS_BUNDLE_FILENAMES)
    if not all((directory / relative_path).is_file() for relative_path in core_paths):
        raise FileNotFoundError("one or more required analysis bundle files are missing")
    snapshots = _load_research_source_snapshots(directory)
    attempt_ledger_paths = (
        (Path(RESEARCH_ATTEMPT_LEDGER_FILENAME),)
        if (directory / RESEARCH_ATTEMPT_LEDGER_FILENAME).is_file()
        else ()
    )
    provenance_paths = tuple(
        Path(filename)
        for filename in (ANALYSIS_JOB_FILENAME, ANALYSIS_EXECUTION_RECORD_FILENAME)
        if (directory / filename).is_file()
    )
    content_quality_paths = (
        (Path(CONTENT_QUALITY_SELF_REVIEW_FILENAME),)
        if (directory / CONTENT_QUALITY_SELF_REVIEW_FILENAME).is_file()
        else ()
    )
    if snapshots is None:
        return (*core_paths, *attempt_ledger_paths, *provenance_paths, *content_quality_paths)
    snapshot_paths = tuple(
        Path(snapshot.content_path)
        for snapshot in sorted(
            snapshots.snapshots,
            key=lambda snapshot: snapshot.content_path,
        )
    )
    return (
        *core_paths,
        *attempt_ledger_paths,
        *provenance_paths,
        *content_quality_paths,
        Path(RESEARCH_SOURCE_SNAPSHOT_MANIFEST),
        *snapshot_paths,
    )


def export_contract_schemas(destination: Path) -> list[Path]:
    destination.mkdir(parents=True, exist_ok=True)
    exported_schema_paths: list[Path] = []
    for filename, contract_model in PUBLIC_SCHEMA_MODELS.items():
        schema_path = destination / filename
        schema_path.write_text(
            json.dumps(contract_model.model_json_schema(), ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        exported_schema_paths.append(schema_path)
    return exported_schema_paths


def load_analysis_bundle(directory: Path) -> AnalysisBundle:
    analysis = ProjectAnalysis.model_validate_json(
        (directory / "project-analysis.json").read_text(encoding="utf-8")
    )
    evidence = EvidenceCollection.model_validate_json(
        (directory / "evidence.json").read_text(encoding="utf-8")
    )
    run = AgentRun.model_validate_json((directory / "agent-run.json").read_text(encoding="utf-8"))
    job_path = directory / ANALYSIS_JOB_FILENAME
    job = (
        AnalysisJob.model_validate_json(job_path.read_text(encoding="utf-8"))
        if job_path.is_file()
        else None
    )
    execution_path = directory / ANALYSIS_EXECUTION_RECORD_FILENAME
    execution = (
        AnalysisExecutionRecord.model_validate_json(execution_path.read_text(encoding="utf-8"))
        if execution_path.is_file()
        else None
    )
    attempt_ledger_path = directory / RESEARCH_ATTEMPT_LEDGER_FILENAME
    research_attempts = (
        ResearchAttemptLedger.model_validate_json(attempt_ledger_path.read_text(encoding="utf-8"))
        if attempt_ledger_path.is_file()
        else None
    )
    source_snapshots = _load_research_source_snapshots(directory)
    content_quality_path = directory / CONTENT_QUALITY_SELF_REVIEW_FILENAME
    content_quality_self_review = (
        ContentQualitySelfReview.model_validate_json(
            content_quality_path.read_text(encoding="utf-8")
        )
        if content_quality_path.is_file()
        else None
    )
    brief_path = directory / "project-brief.md"
    if not brief_path.exists() or not brief_path.read_text(encoding="utf-8").strip():
        raise ValueError("project-brief.md is missing or empty")
    review_resolution_path = directory / "review-resolution.json"
    review_resolution = (
        HumanReviewResolution.model_validate_json(
            review_resolution_path.read_text(encoding="utf-8")
        )
        if review_resolution_path.is_file()
        else None
    )
    return AnalysisBundle(
        analysis=analysis,
        evidence=evidence,
        run=run,
        job=job,
        execution=execution,
        source_snapshots=source_snapshots,
        research_attempts=research_attempts,
        content_quality_self_review=content_quality_self_review,
        review_resolution=review_resolution,
        brief_path=brief_path,
    )


def bind_analysis_job(bundle: AnalysisBundle, job: AnalysisJob) -> AnalysisBundle:
    """Revalidate a loaded Agent bundle with its authoritative Job context."""
    if bundle.job is not None and bundle.job != job:
        raise ValueError(
            "analysis bundle contains an Analysis Job that differs from the expected Job"
        )
    payload = bundle.model_dump(mode="json")
    payload["job"] = job.model_dump(mode="json")
    return AnalysisBundle.model_validate(payload)

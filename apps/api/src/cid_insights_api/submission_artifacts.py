from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from cid_insights.contracts.analysis import (
    AgentRun,
    AnalysisExecutionRecord,
    AnalysisJob,
    EvidenceCollection,
    ProjectAnalysis,
    ResearchSourceSnapshotCollection,
)
from cid_insights.contracts.macro import (
    MacroAgentRun,
    MacroEvidenceMap,
    MacroInsightJob,
    MacroInsightReport,
    MacroInsightReview,
)
from cid_insights.contracts.research import (
    RESEARCH_ATTEMPT_LEDGER_FILENAME,
    ResearchAttemptLedger,
)
from cid_insights.contracts.review import HumanReviewResolution
from cid_insights.contracts.serving import ServingManifest
from cid_insights.contracts.source import ParsedSourceSnapshot, UpstreamSnapshot
from cid_insights.macro_insights import macro_bundle_sha256
from pydantic import BaseModel

from cid_insights_api.contracts import (
    AnalyticsSubmission,
    InsightReportSubmission,
    MacroInsightSubmission,
    NormalizedSnapshotSubmission,
    ProjectInsightSubmission,
    PublicationDocumentSubmission,
    PublicationSubmission,
    RawSnapshotSubmission,
    RawSourceFileContent,
    WebReleaseSubmission,
)


def _read_utf8_text(path: Path) -> str:
    """Decode exact file bytes without newline translation."""
    return path.read_bytes().decode("utf-8")


def _load_optional_contract[ContractT: BaseModel](
    path: Path,
    contract_type: type[ContractT],
) -> ContractT | None:
    if not path.is_file():
        return None
    return contract_type.model_validate_json(path.read_text(encoding="utf-8"))


def load_raw_snapshot_submission(manifest_path: Path) -> RawSnapshotSubmission:
    snapshot = UpstreamSnapshot.model_validate_json(manifest_path.read_text(encoding="utf-8"))
    snapshot_root = manifest_path.parent
    files = [
        RawSourceFileContent(
            source_id=source_file.source_id,
            content=_read_utf8_text(snapshot_root / source_file.storage_path),
        )
        for source_file in snapshot.files
    ]
    return RawSnapshotSubmission(snapshot=snapshot, files=files)


def load_project_insight_submission(directory: Path) -> ProjectInsightSubmission:
    source_snapshots = _load_optional_contract(
        directory / "source-snapshots.json",
        ResearchSourceSnapshotCollection,
    )
    source_snapshot_contents = (
        {
            snapshot.snapshot_id: _read_utf8_text(directory / snapshot.content_path)
            for snapshot in source_snapshots.snapshots
        }
        if source_snapshots is not None
        else {}
    )
    return ProjectInsightSubmission(
        analysis=ProjectAnalysis.model_validate_json(
            directory.joinpath("project-analysis.json").read_text(encoding="utf-8")
        ),
        evidence=EvidenceCollection.model_validate_json(
            directory.joinpath("evidence.json").read_text(encoding="utf-8")
        ),
        agent_run=AgentRun.model_validate_json(
            directory.joinpath("agent-run.json").read_text(encoding="utf-8")
        ),
        brief_markdown=directory.joinpath("project-brief.md").read_text(encoding="utf-8"),
        analysis_job=_load_optional_contract(directory / "analysis-job.json", AnalysisJob),
        execution=_load_optional_contract(
            directory / "analysis-execution.json",
            AnalysisExecutionRecord,
        ),
        source_snapshots=source_snapshots,
        source_snapshot_contents=source_snapshot_contents,
        research_attempts=_load_optional_contract(
            directory / RESEARCH_ATTEMPT_LEDGER_FILENAME,
            ResearchAttemptLedger,
        ),
        review_resolution=_load_optional_contract(
            directory / "review-resolution.json",
            HumanReviewResolution,
        ),
    )


def load_normalized_snapshot_submission(path: Path) -> NormalizedSnapshotSubmission:
    return NormalizedSnapshotSubmission(
        snapshot=ParsedSourceSnapshot.model_validate_json(path.read_text(encoding="utf-8"))
    )


def load_publication_submission(manifest_path: Path) -> PublicationSubmission:
    manifest = ServingManifest.model_validate_json(manifest_path.read_text(encoding="utf-8"))
    version_root = manifest_path.parent
    documents = [
        PublicationDocumentSubmission(
            path=manifest_file.path,
            content=_read_utf8_text(version_root / manifest_file.path),
        )
        for manifest_file in manifest.files
    ]
    return PublicationSubmission(manifest=manifest, documents=documents)


def _serving_documents(
    manifest_path: Path,
    *,
    selected_paths: set[str] | None = None,
) -> list[PublicationDocumentSubmission]:
    manifest = ServingManifest.model_validate_json(manifest_path.read_text(encoding="utf-8"))
    version_root = manifest_path.parent
    return [
        PublicationDocumentSubmission(
            path=manifest_file.path,
            content=_read_utf8_text(version_root / manifest_file.path),
        )
        for manifest_file in manifest.files
        if selected_paths is None or manifest_file.path in selected_paths
    ]


def load_analytics_submission(
    manifest_path: Path,
    *,
    run_type: str = "current",
    period_start: date | None = None,
    period_end: date | None = None,
) -> AnalyticsSubmission:
    manifest = ServingManifest.model_validate_json(manifest_path.read_text(encoding="utf-8"))
    generated_date = manifest.generated_at.date()
    effective_start = period_start or generated_date
    effective_end = period_end or generated_date
    suffix = (
        manifest.data_version
        if run_type == "current"
        else (
            f"{run_type}-{effective_start.isoformat()}-"
            f"{effective_end.isoformat()}-{manifest.data_version}"
        )
    )
    selected_paths = {
        path
        for path in (
            "overview.json",
            "analytics.json",
            "reports.json",
            "analysis-health.json",
            "data-health.json",
        )
        if manifest_path.parent.joinpath(path).is_file()
    }
    return AnalyticsSubmission(
        analytics_run_id=f"analytics-{suffix}",
        run_type=run_type,
        period_start=effective_start,
        period_end=effective_end,
        manifest=manifest,
        documents=_serving_documents(manifest_path, selected_paths=selected_paths),
    )


def load_web_release_submission(
    manifest_path: Path,
    *,
    analytics_run_id: str | None = None,
    report_ids: list[str] | None = None,
) -> WebReleaseSubmission:
    manifest = ServingManifest.model_validate_json(manifest_path.read_text(encoding="utf-8"))
    overview = json.loads(_read_utf8_text(manifest_path.parent / "overview.json"))
    manifest_files = {item.path: item for item in manifest.files}
    project_file = manifest_files.get("canonical.json") or manifest_files.get("projects.json")
    if project_file is None:
        raise ValueError("serving manifest must contain canonical.json or projects.json")
    return WebReleaseSubmission(
        release_id=f"web-release-{manifest.data_version}",
        analytics_run_id=analytics_run_id or f"analytics-{manifest.data_version}",
        report_ids=report_ids or [],
        source_revision=overview["meta"]["source_revision"],
        project_dataset_fingerprint=project_file.sha256,
        manifest=manifest,
        documents=_serving_documents(manifest_path),
    )


def load_macro_insight_submission(directory: Path) -> MacroInsightSubmission:
    return MacroInsightSubmission(
        job=MacroInsightJob.model_validate_json(
            directory.joinpath("macro-insight-job.json").read_text(encoding="utf-8")
        ),
        report=MacroInsightReport.model_validate_json(
            directory.joinpath("macro-insight.json").read_text(encoding="utf-8")
        ),
        evidence=MacroEvidenceMap.model_validate_json(
            directory.joinpath("metric-evidence-map.json").read_text(encoding="utf-8")
        ),
        agent_run=MacroAgentRun.model_validate_json(
            directory.joinpath("agent-run.json").read_text(encoding="utf-8")
        ),
        report_markdown=directory.joinpath("macro-report.md").read_text(encoding="utf-8"),
    )


def load_insight_report_submission(
    directory: Path,
    *,
    analytics_run_id: str | None = None,
) -> InsightReportSubmission:
    macro = load_macro_insight_submission(directory)
    review = MacroInsightReview.model_validate_json(
        directory.joinpath("owner-review.json").read_text(encoding="utf-8")
    )
    if review.report_bundle_sha256 != macro_bundle_sha256(directory):
        raise ValueError("Owner review does not match the current macro report bundle")
    return InsightReportSubmission(
        analytics_run_id=analytics_run_id or f"analytics-{macro.report.data_version}",
        job=macro.job,
        report=macro.report,
        evidence=macro.evidence,
        agent_run=macro.agent_run,
        review=review,
        report_markdown=macro.report_markdown,
    )

from __future__ import annotations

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
)
from cid_insights.contracts.research import (
    RESEARCH_ATTEMPT_LEDGER_FILENAME,
    ResearchAttemptLedger,
)
from cid_insights.contracts.review import HumanReviewResolution
from cid_insights.contracts.serving import ServingManifest
from cid_insights.contracts.source import ParsedSourceSnapshot, UpstreamSnapshot
from pydantic import BaseModel

from cid_insights_api.contracts import (
    MacroInsightSubmission,
    NormalizedSnapshotSubmission,
    ProjectInsightSubmission,
    PublicationDocumentSubmission,
    PublicationSubmission,
    RawSnapshotSubmission,
    RawSourceFileContent,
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

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from cid_insights.contracts.analysis import (
    AgentRun,
    AnalysisBundle,
    AnalysisJob,
    EvidenceCollection,
    ProjectAnalysis,
)
from cid_insights.contracts.identity import IdentityReviewReport, ProjectIdentityPolicy
from cid_insights.contracts.link_health import LinkHealthPolicy, LinkHealthSnapshot
from cid_insights.contracts.metrics import AnalyticsPayload
from cid_insights.contracts.review import AutomatedReviewDecision, HumanReviewResolution
from cid_insights.contracts.serving import (
    AnalysisHealthPayload,
    DataHealthPayload,
    OverviewPayload,
    ProjectDetailPayload,
    ProjectIndexPayload,
    ReportsPayload,
    ServingManifest,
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

PUBLIC_SCHEMA_MODELS = {
    "analysis-job.schema.json": AnalysisJob,
    "project-analysis.schema.json": ProjectAnalysis,
    "evidence.schema.json": EvidenceCollection,
    "agent-run.schema.json": AgentRun,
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
    "analytics.schema.json": AnalyticsPayload,
    "project-index.schema.json": ProjectIndexPayload,
    "project-detail.schema.json": ProjectDetailPayload,
    "reports.schema.json": ReportsPayload,
    "analysis-health.schema.json": AnalysisHealthPayload,
    "data-health.schema.json": DataHealthPayload,
    "serving-manifest.schema.json": ServingManifest,
}


def analysis_bundle_sha256(directory: Path) -> str | None:
    """Hash the exact Agent-owned bundle files when all required files exist."""
    paths = [directory / filename for filename in ANALYSIS_BUNDLE_FILENAMES]
    if not all(path.is_file() for path in paths):
        return None
    digest = hashlib.sha256()
    for path in paths:
        digest.update(path.name.encode("utf-8"))
        digest.update(b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()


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
        review_resolution=review_resolution,
        brief_path=brief_path,
    )

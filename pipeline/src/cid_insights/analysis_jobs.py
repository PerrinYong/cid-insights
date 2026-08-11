from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

from cid_insights.contracts.analysis import (
    AnalysisBundle,
    AnalysisJob,
    PriorAnalysisReference,
    SourceRecordInput,
)
from cid_insights.contracts.files import analysis_bundle_sha256
from cid_insights.contracts.source import (
    ChangeKind,
    ChangeSet,
    ParsedSourceSnapshot,
    ProjectChange,
    SourceRecord,
)
from cid_insights.model_policy import PROJECT_INSIGHT_MODEL_POLICY
from cid_insights.source_records import representative_source_records

PROJECT_INSIGHT_PROMPT_VERSION = "project-research-2.18"

ANALYSIS_REASON_PRIORITY = {
    ChangeKind.PRIMARY_URL_CHANGED: 0,
    ChangeKind.STATUS_CHANGED: 1,
    ChangeKind.LINK_UNREACHABLE: 2,
    ChangeKind.MATERIAL_DESCRIPTION_CHANGED: 3,
    ChangeKind.PROJECT_ADDED: 4,
}


def _research_targets(record: SourceRecord) -> list[str]:
    targets = ["upstream_record", "project_homepage"]
    if project_repository_url(record):
        targets.extend(["github_readme", "repository_metadata"])
    return targets


def project_repository_url(record: SourceRecord) -> str | None:
    for candidate_url in [record.project_url, *record.more_information_urls]:
        parsed_url = urlsplit(candidate_url)
        if parsed_url.hostname == "github.com" and len(parsed_url.path.strip("/").split("/")) >= 2:
            return candidate_url
    return None


def source_record_input(record: SourceRecord) -> SourceRecordInput:
    return SourceRecordInput(
        name=record.project_name,
        description=record.project_description,
        developer=record.developer_name,
        project_url=record.project_url,
        github_url=project_repository_url(record),
        source_board=record.source_board,
        collected_on=record.collected_on,
    )


def analysis_input_fingerprint(source_record: SourceRecordInput) -> str:
    fingerprint_fields = source_record.model_dump(mode="json", exclude={"collected_on"})
    serialized = json.dumps(
        fingerprint_fields,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(serialized.encode()).hexdigest()


def content_refresh_analysis_id(*, project_id: str, run_id: str) -> str:
    """Return a Run-unique immutable Analysis ID for rapid same-day refresh Pilots."""
    run_digest = hashlib.sha256(run_id.encode("utf-8")).hexdigest()[:12]
    return f"analysis-{project_id}-{run_digest}"


def create_analysis_job_for_record(
    *,
    run_id: str,
    run_directory: Path,
    taxonomy_version: str,
    record: SourceRecord,
    reason: str,
    trigger_mode: str,
    triggered_via: str,
    requested_at: datetime | None = None,
    prior_analysis: tuple[AnalysisBundle, Path] | None = None,
    analysis_mode: str | None = None,
) -> AnalysisJob:
    if analysis_mode == "content_quality_refresh":
        if prior_analysis is None:
            raise ValueError("content quality refresh requires a prior analysis")
        reason = "content_quality_refresh"
    elif prior_analysis is not None:
        reason = "perspective_upgrade"
        analysis_mode = "perspective_upgrade"
    else:
        analysis_mode = "full_research"
    job_id = f"{run_id}-{record.project_id}-{reason}"
    job_source_record = source_record_input(record)
    prior_reference = None
    if prior_analysis is not None:
        prior_bundle, prior_directory = prior_analysis
        bundle_sha256 = analysis_bundle_sha256(prior_directory)
        if bundle_sha256 is None:
            raise ValueError(f"prior analysis bundle is incomplete: {prior_directory}")
        prior_reference = PriorAnalysisReference(
            analysis_id=prior_bundle.analysis.analysis_id,
            schema_version=prior_bundle.analysis.schema_version,
            bundle_sha256=bundle_sha256,
        )
    return AnalysisJob(
        schema_version="1.6" if analysis_mode == "content_quality_refresh" else "1.4",
        job_id=job_id,
        run_id=run_id,
        project_id=record.project_id,
        required_analysis_id=(
            content_refresh_analysis_id(project_id=record.project_id, run_id=run_id)
            if analysis_mode == "content_quality_refresh"
            else None
        ),
        source_fingerprint=analysis_input_fingerprint(job_source_record),
        reason=reason,
        source_record=job_source_record,
        research_targets=_research_targets(record),
        required_schema="project-analysis-2.2",
        prompt_version=PROJECT_INSIGHT_PROMPT_VERSION,
        evidence_snapshot_requirement="required",
        taxonomy_version=taxonomy_version,
        output_directory=(run_directory / "jobs" / "pending" / job_id / "output").as_posix(),
        trigger_mode=trigger_mode,
        triggered_via=triggered_via,
        requested_at=requested_at or datetime.now(timezone.utc),
        required_model=PROJECT_INSIGHT_MODEL_POLICY.model,
        required_reasoning_effort=PROJECT_INSIGHT_MODEL_POLICY.reasoning_effort,
        required_service_tier=PROJECT_INSIGHT_MODEL_POLICY.service_tier,
        analysis_mode=analysis_mode,
        prior_analysis=prior_reference,
    )


def create_analysis_jobs(
    *,
    run_id: str,
    run_directory: Path,
    taxonomy_version: str,
    change_set: ChangeSet,
    parsed_snapshot: ParsedSourceSnapshot,
    triggered_via: str = "pipeline_cli",
) -> list[AnalysisJob]:
    records_by_project = representative_source_records(parsed_snapshot)
    triggering_changes_by_project: dict[str, list[ProjectChange]] = {}
    for change in change_set.changes:
        if change.kind in ANALYSIS_REASON_PRIORITY and change.current_source_record_id:
            triggering_changes_by_project.setdefault(change.project_id, []).append(change)

    jobs: list[AnalysisJob] = []
    requested_at = datetime.now(timezone.utc)
    for project_id, changes in sorted(triggering_changes_by_project.items()):
        selected_change = min(
            changes,
            key=lambda change: ANALYSIS_REASON_PRIORITY[change.kind],
        )
        record = records_by_project[project_id]
        jobs.append(
            create_analysis_job_for_record(
                run_id=run_id,
                run_directory=run_directory,
                taxonomy_version=taxonomy_version,
                record=record,
                reason=selected_change.kind.value,
                trigger_mode="incremental_change",
                triggered_via=triggered_via,
                requested_at=requested_at,
            )
        )
    return jobs

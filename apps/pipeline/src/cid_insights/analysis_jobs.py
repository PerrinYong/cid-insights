from __future__ import annotations

import hashlib
import json
from pathlib import Path
from urllib.parse import urlsplit

from cid_insights.contracts.analysis import AnalysisJob, SourceRecordInput
from cid_insights.contracts.source import (
    ChangeKind,
    ChangeSet,
    ParsedSourceSnapshot,
    ProjectChange,
    SourceRecord,
)

ANALYSIS_REASON_PRIORITY = {
    ChangeKind.PRIMARY_URL_CHANGED: 0,
    ChangeKind.STATUS_CHANGED: 1,
    ChangeKind.MATERIAL_DESCRIPTION_CHANGED: 2,
    ChangeKind.PROJECT_ADDED: 3,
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


def create_analysis_jobs(
    *,
    run_id: str,
    run_directory: Path,
    taxonomy_version: str,
    change_set: ChangeSet,
    parsed_snapshot: ParsedSourceSnapshot,
) -> list[AnalysisJob]:
    records_by_id = {record.source_record_id: record for record in parsed_snapshot.records}
    triggering_changes_by_project: dict[str, list[ProjectChange]] = {}
    for change in change_set.changes:
        if change.kind in ANALYSIS_REASON_PRIORITY and change.current_source_record_id:
            triggering_changes_by_project.setdefault(change.project_id, []).append(change)

    jobs: list[AnalysisJob] = []
    for project_id, changes in sorted(triggering_changes_by_project.items()):
        selected_change = min(
            changes,
            key=lambda change: ANALYSIS_REASON_PRIORITY[change.kind],
        )
        record = records_by_id[selected_change.current_source_record_id]
        job_source_record = source_record_input(record)
        jobs.append(
            AnalysisJob(
                job_id=f"{run_id}-{project_id}-{selected_change.kind.value}",
                run_id=run_id,
                project_id=project_id,
                source_fingerprint=analysis_input_fingerprint(job_source_record),
                reason=selected_change.kind.value,
                source_record=job_source_record,
                research_targets=_research_targets(record),
                taxonomy_version=taxonomy_version,
                output_directory=(
                    run_directory
                    / "jobs"
                    / "pending"
                    / f"{run_id}-{project_id}-{selected_change.kind.value}"
                    / "output"
                ).as_posix(),
            )
        )
    return jobs

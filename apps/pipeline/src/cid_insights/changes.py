from __future__ import annotations

from datetime import datetime, timezone

from cid_insights.contracts.source import (
    ChangeKind,
    ChangeSet,
    ParsedSourceSnapshot,
    ProjectChange,
    SourceRecord,
)
from cid_insights.identity import normalize_name, stable_identifier


def _record_preference(record: SourceRecord) -> tuple[bool, bool, str, int]:
    return (
        record.archived_source,
        record.project_status.value == "closed",
        record.source_id,
        record.line_start,
    )


def _representative_records(snapshot: ParsedSourceSnapshot) -> dict[str, SourceRecord]:
    grouped: dict[str, list[SourceRecord]] = {}
    for record in snapshot.records:
        grouped.setdefault(record.project_id, []).append(record)
    return {
        project_id: min(project_records, key=_record_preference)
        for project_id, project_records in grouped.items()
    }


def _logical_identity(record: SourceRecord) -> tuple[str, str]:
    return record.developer_id, normalize_name(record.project_name)


def _change(
    *,
    kind: ChangeKind,
    project_id: str,
    previous: SourceRecord | None,
    current: SourceRecord | None,
    changed_fields: list[str],
) -> ProjectChange:
    return ProjectChange(
        change_id=stable_identifier(
            "change",
            kind.value,
            project_id,
            previous.source_record_id if previous else "",
            current.source_record_id if current else "",
            ",".join(changed_fields),
        ),
        kind=kind,
        project_id=project_id,
        previous_source_record_id=previous.source_record_id if previous else None,
        current_source_record_id=current.source_record_id if current else None,
        changed_fields=changed_fields,
    )


def detect_project_changes(
    *,
    current: ParsedSourceSnapshot,
    baseline: ParsedSourceSnapshot | None,
) -> ChangeSet:
    current_records = _representative_records(current)
    if baseline is None:
        changes = [
            _change(
                kind=ChangeKind.PROJECT_ADDED,
                project_id=record.project_id,
                previous=None,
                current=record,
                changed_fields=[],
            )
            for record in current_records.values()
        ]
        return ChangeSet(
            current_snapshot_id=current.source_snapshot_id,
            generated_at=datetime.now(timezone.utc),
            changes=sorted(changes, key=lambda change: change.project_id),
        )

    baseline_records = _representative_records(baseline)
    matched_current_ids: set[str] = set()
    matched_baseline_ids: set[str] = set()
    pairs: list[tuple[str, SourceRecord, SourceRecord]] = []

    for project_id in sorted(current_records.keys() & baseline_records.keys()):
        pairs.append((project_id, baseline_records[project_id], current_records[project_id]))
        matched_current_ids.add(project_id)
        matched_baseline_ids.add(project_id)

    unmatched_baseline_by_logical_identity: dict[tuple[str, str], list[SourceRecord]] = {}
    for project_id, record in baseline_records.items():
        if project_id not in matched_baseline_ids:
            unmatched_baseline_by_logical_identity.setdefault(_logical_identity(record), []).append(
                record
            )

    for current_project_id, current_record in current_records.items():
        if current_project_id in matched_current_ids:
            continue
        candidates = unmatched_baseline_by_logical_identity.get(
            _logical_identity(current_record),
            [],
        )
        if len(candidates) == 1:
            baseline_record = candidates[0]
            pairs.append((baseline_record.project_id, baseline_record, current_record))
            matched_current_ids.add(current_project_id)
            matched_baseline_ids.add(baseline_record.project_id)

    changes: list[ProjectChange] = []
    for stable_project_id, previous, current_record in pairs:
        if previous.canonical_project_url != current_record.canonical_project_url:
            changes.append(
                _change(
                    kind=ChangeKind.PRIMARY_URL_CHANGED,
                    project_id=stable_project_id,
                    previous=previous,
                    current=current_record,
                    changed_fields=["project_url"],
                )
            )
        if previous.project_status != current_record.project_status:
            changes.append(
                _change(
                    kind=ChangeKind.STATUS_CHANGED,
                    project_id=stable_project_id,
                    previous=previous,
                    current=current_record,
                    changed_fields=["project_status"],
                )
            )
        material_fields = []
        if previous.project_description != current_record.project_description:
            material_fields.append("project_description")
        if previous.project_name != current_record.project_name:
            material_fields.append("project_name")
        if material_fields:
            changes.append(
                _change(
                    kind=ChangeKind.MATERIAL_DESCRIPTION_CHANGED,
                    project_id=stable_project_id,
                    previous=previous,
                    current=current_record,
                    changed_fields=material_fields,
                )
            )
        location_fields = []
        if previous.source_id != current_record.source_id:
            location_fields.append("source_id")
        if previous.source_path != current_record.source_path:
            location_fields.append("source_path")
        if previous.collected_on != current_record.collected_on:
            location_fields.append("collected_on")
        if location_fields:
            changes.append(
                _change(
                    kind=ChangeKind.SOURCE_MOVED,
                    project_id=stable_project_id,
                    previous=previous,
                    current=current_record,
                    changed_fields=location_fields,
                )
            )
        if (
            previous.raw_markdown != current_record.raw_markdown
            and not material_fields
            and previous.project_status == current_record.project_status
            and previous.canonical_project_url == current_record.canonical_project_url
        ):
            changes.append(
                _change(
                    kind=ChangeKind.FORMATTING_ONLY_CHANGED,
                    project_id=stable_project_id,
                    previous=previous,
                    current=current_record,
                    changed_fields=["raw_markdown"],
                )
            )

    for project_id, record in current_records.items():
        if project_id not in matched_current_ids:
            changes.append(
                _change(
                    kind=ChangeKind.PROJECT_ADDED,
                    project_id=project_id,
                    previous=None,
                    current=record,
                    changed_fields=[],
                )
            )
    for project_id, record in baseline_records.items():
        if project_id not in matched_baseline_ids:
            changes.append(
                _change(
                    kind=ChangeKind.PROJECT_REMOVED,
                    project_id=project_id,
                    previous=record,
                    current=None,
                    changed_fields=[],
                )
            )

    return ChangeSet(
        baseline_snapshot_id=baseline.source_snapshot_id,
        current_snapshot_id=current.source_snapshot_id,
        generated_at=datetime.now(timezone.utc),
        changes=sorted(changes, key=lambda change: (change.project_id, change.kind.value)),
    )

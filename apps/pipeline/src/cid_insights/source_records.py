from __future__ import annotations

from collections.abc import Iterable

from cid_insights.contracts.source import ParsedSourceSnapshot, SourceRecord


def source_record_preference(record: SourceRecord) -> tuple[bool, bool, str, int]:
    """Return the stable preference used for a project's canonical source record."""
    return (
        record.archived_source,
        record.project_status.value == "closed",
        record.source_id,
        record.line_start,
    )


def representative_source_record(records: Iterable[SourceRecord]) -> SourceRecord:
    return min(records, key=source_record_preference)


def representative_source_records(
    snapshot: ParsedSourceSnapshot,
) -> dict[str, SourceRecord]:
    records_by_project: dict[str, list[SourceRecord]] = {}
    for record in snapshot.records:
        records_by_project.setdefault(record.project_id, []).append(record)
    return {
        project_id: representative_source_record(project_records)
        for project_id, project_records in records_by_project.items()
    }

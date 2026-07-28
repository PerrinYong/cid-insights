from copy import deepcopy

from cid_insights.changes import detect_project_changes
from cid_insights.contracts.source import ParsedSourceSnapshot, SourceRecord


def _record(**updates) -> SourceRecord:
    values = {
        "source_record_id": "record-" + "a" * 20,
        "source_snapshot_id": "source-aaaaaaaaaaaaaaaa",
        "source_revision": "a" * 40,
        "source_id": "consumer",
        "source_path": "README.md",
        "source_board": "general",
        "archived_source": False,
        "line_start": 10,
        "line_end": 10,
        "collected_on": "2026-07-29",
        "developer_id": "developer-" + "b" * 20,
        "developer_name": "Developer",
        "developer_links": [],
        "project_id": "project-" + "c" * 20,
        "project_name": "Project",
        "project_url": "https://example.com",
        "canonical_project_url": "https://example.com/",
        "project_status": "active",
        "project_description": "Original description",
        "more_information_urls": [],
        "raw_markdown": "* original",
    }
    values.update(updates)
    return SourceRecord.model_validate(values)


def _snapshot(snapshot_id: str, record: SourceRecord) -> ParsedSourceSnapshot:
    return ParsedSourceSnapshot(
        source_snapshot_id=snapshot_id,
        source_revision="a" * 40,
        parsed_at="2026-07-29T00:00:00Z",
        records=[record],
    )


def test_formatting_only_changes_do_not_become_material_changes() -> None:
    previous = _record()
    current = previous.model_copy(
        update={
            "source_snapshot_id": "source-bbbbbbbbbbbbbbbb",
            "source_record_id": "record-" + "d" * 20,
            "raw_markdown": "- reformatted",
        }
    )

    changes = detect_project_changes(
        current=_snapshot("source-bbbbbbbbbbbbbbbb", current),
        baseline=_snapshot("source-aaaaaaaaaaaaaaaa", previous),
    )

    assert [change.kind.value for change in changes.changes] == ["formatting_only_changed"]


def test_url_change_is_matched_by_developer_and_project_name() -> None:
    previous = _record()
    current_values = deepcopy(previous.model_dump(mode="json"))
    current_values.update(
        {
            "source_record_id": "record-" + "e" * 20,
            "source_snapshot_id": "source-bbbbbbbbbbbbbbbb",
            "project_id": "project-" + "f" * 20,
            "project_url": "https://new.example.com",
            "canonical_project_url": "https://new.example.com/",
            "raw_markdown": "* new url",
        }
    )
    current = SourceRecord.model_validate(current_values)

    changes = detect_project_changes(
        current=_snapshot("source-bbbbbbbbbbbbbbbb", current),
        baseline=_snapshot("source-aaaaaaaaaaaaaaaa", previous),
    )

    assert {change.kind.value for change in changes.changes} == {
        "primary_url_changed",
    }
    assert changes.changes[0].project_id == previous.project_id


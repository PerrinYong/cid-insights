from pathlib import Path

from cid_insights.analysis_jobs import (
    analysis_input_fingerprint,
    create_analysis_jobs,
    source_record_input,
)
from cid_insights.contracts.source import (
    ChangeKind,
    ChangeSet,
    ParsedSourceSnapshot,
    ProjectChange,
    ProjectStatus,
    SourceRecord,
)
from cid_insights.source_records import representative_source_record


def _source_record(
    *,
    source_id: str,
    source_record_id: str,
    description: str,
    project_id: str = "project-deadbeef",
    status: ProjectStatus = ProjectStatus.ACTIVE,
    archived: bool = False,
) -> SourceRecord:
    return SourceRecord(
        source_record_id=source_record_id,
        source_snapshot_id="source-test",
        source_revision="a" * 40,
        source_id=source_id,
        source_path=f"{source_id}.md",
        source_board=source_id,
        archived_source=archived,
        line_start=10,
        line_end=10,
        developer_id="developer-deadbeef",
        developer_name="Example",
        project_id=project_id,
        project_name="Example Project",
        project_url="https://example.com",
        canonical_project_url="https://example.com/",
        project_status=status,
        project_description=description,
        raw_markdown=description,
    )


def test_representative_record_prefers_current_active_source() -> None:
    archived_record = _source_record(
        source_id="archive",
        source_record_id="record-aaaa",
        description="Archived description",
        archived=True,
    )
    closed_record = _source_record(
        source_id="consumer",
        source_record_id="record-bbbb",
        description="Closed description",
        status=ProjectStatus.CLOSED,
    )
    active_record = _source_record(
        source_id="programmer",
        source_record_id="record-cccc",
        description="Current description",
    )

    assert (
        representative_source_record([archived_record, closed_record, active_record])
        is active_record
    )


def test_analysis_job_fingerprint_uses_the_canonical_representative_record(
    tmp_path: Path,
) -> None:
    preferred_record = _source_record(
        source_id="consumer",
        source_record_id="record-aaaa",
        description="Canonical description",
    )
    changed_secondary_record = _source_record(
        source_id="programmer",
        source_record_id="record-bbbb",
        description="Secondary description changed",
    )
    snapshot = ParsedSourceSnapshot(
        source_snapshot_id="source-test",
        source_revision="a" * 40,
        parsed_at="2026-07-29T00:00:00Z",
        detected_project_entry_count=2,
        records=[changed_secondary_record, preferred_record],
    )
    change_set = ChangeSet(
        current_snapshot_id=snapshot.source_snapshot_id,
        generated_at="2026-07-29T00:01:00Z",
        changes=[
            ProjectChange(
                change_id="change-deadbeef",
                kind=ChangeKind.MATERIAL_DESCRIPTION_CHANGED,
                project_id=preferred_record.project_id,
                current_source_record_id=changed_secondary_record.source_record_id,
                changed_fields=["project_description"],
            )
        ],
    )

    jobs = create_analysis_jobs(
        run_id="2026-07-29",
        run_directory=tmp_path / "run",
        taxonomy_version="2026.1",
        change_set=change_set,
        parsed_snapshot=snapshot,
    )

    assert len(jobs) == 1
    assert jobs[0].source_record.description == "Canonical description"
    assert jobs[0].source_fingerprint == analysis_input_fingerprint(
        source_record_input(preferred_record)
    )
    assert jobs[0].schema_version == "1.4"
    assert jobs[0].analysis_mode == "full_research"
    assert jobs[0].prior_analysis is None
    assert jobs[0].required_model == "gpt-5.6-terra"
    assert jobs[0].required_reasoning_effort == "medium"
    assert jobs[0].required_service_tier == "standard"
    assert jobs[0].prompt_version == "project-research-2.18"


def test_analysis_job_uses_current_project_id_after_primary_url_change(
    tmp_path: Path,
) -> None:
    current_record = _source_record(
        source_id="consumer",
        source_record_id="record-cccccccc",
        description="Current description",
        project_id="project-cccccccc",
    )
    snapshot = ParsedSourceSnapshot(
        source_snapshot_id="source-current",
        source_revision="b" * 40,
        parsed_at="2026-09-05T00:00:00Z",
        detected_project_entry_count=1,
        records=[current_record],
    )
    change_set = ChangeSet(
        baseline_snapshot_id="source-baseline",
        current_snapshot_id=snapshot.source_snapshot_id,
        generated_at="2026-09-05T00:01:00Z",
        changes=[
            ProjectChange(
                change_id="change-aaaaaaaa",
                kind=ChangeKind.PRIMARY_URL_CHANGED,
                project_id="project-bbbbbbbb",
                previous_source_record_id="record-bbbbbbbb",
                current_source_record_id=current_record.source_record_id,
                changed_fields=["project_url"],
            )
        ],
    )

    jobs = create_analysis_jobs(
        run_id="2026-09-05",
        run_directory=tmp_path / "run",
        taxonomy_version="2026.1",
        change_set=change_set,
        parsed_snapshot=snapshot,
    )

    assert len(jobs) == 1
    assert jobs[0].project_id == current_record.project_id
    assert jobs[0].source_record.name == current_record.project_name

from datetime import date, datetime, timezone

import pytest
from cid_insights.contracts.identity import (
    IdentityDecisionStatus,
    IdentityDisposition,
    ProjectIdentityDecision,
    ProjectIdentityPolicy,
    SourceIdentityAssignment,
    SourceIdentityDecision,
)
from cid_insights.contracts.source import (
    IssueSeverity,
    ParsedSourceSnapshot,
    ProjectStatus,
    SourceParseIssue,
    SourceRecord,
)
from cid_insights.identity_review import (
    apply_project_identity_policy,
    build_identity_review_report,
    identity_review_matches_source,
)
from pydantic import ValidationError

PROJECT_A = "project-" + "a" * 20
PROJECT_B = "project-" + "b" * 20
DEVELOPER = "developer-" + "c" * 20
DECIDED_AT = datetime(2026, 7, 29, tzinfo=timezone.utc)


def _record(
    *,
    project_id: str,
    record_suffix: str,
    project_url: str,
    more_information_urls: list[str] | None = None,
    project_name: str = "Example Product",
) -> SourceRecord:
    return SourceRecord(
        source_record_id=f"record-{record_suffix * 20}",
        source_snapshot_id="source-demo",
        source_revision="d" * 40,
        source_id="consumer",
        source_path="README.md",
        source_board="general",
        archived_source=False,
        line_start=1,
        line_end=1,
        collected_on=date(2026, 7, 29),
        developer_id=DEVELOPER,
        developer_name="Example Developer",
        developer_github_url="https://github.com/example",
        developer_links=["https://github.com/example"],
        project_id=project_id,
        project_name=project_name,
        project_url=project_url,
        canonical_project_url=project_url,
        project_status=ProjectStatus.ACTIVE,
        project_description="Example description",
        more_information_urls=more_information_urls or [],
        raw_markdown="* example",
    )


def _snapshot(*records: SourceRecord) -> ParsedSourceSnapshot:
    return ParsedSourceSnapshot(
        source_snapshot_id="source-demo",
        source_revision="d" * 40,
        parsed_at=DECIDED_AT,
        detected_project_entry_count=len(records),
        records=list(records),
    )


def _decision(
    *,
    disposition: IdentityDisposition,
    status: IdentityDecisionStatus = IdentityDecisionStatus.ACTIVE,
) -> ProjectIdentityDecision:
    return ProjectIdentityDecision(
        decision_id="identity-decision-" + "e" * 20,
        disposition=disposition,
        status=status,
        project_ids=[PROJECT_A, PROJECT_B],
        canonical_project_id=(PROJECT_A if disposition is IdentityDisposition.MERGE else None),
        reason="Reviewed against official project sources.",
        evidence_urls=["https://example.com/a", "https://example.com/b"],
        decided_at=DECIDED_AT,
        decided_by="test-reviewer",
    )


def test_active_merge_resolves_alias_and_closes_detected_candidate() -> None:
    raw_snapshot = _snapshot(
        _record(
            project_id=PROJECT_A,
            record_suffix="a",
            project_url="https://example.com",
        ),
        _record(
            project_id=PROJECT_B,
            record_suffix="b",
            project_url="https://apps.example.com/product",
        ),
    )
    policy = ProjectIdentityPolicy(
        policy_version="test",
        decisions=[_decision(disposition=IdentityDisposition.MERGE)],
    )

    resolved = apply_project_identity_policy(raw_snapshot, policy)
    report = build_identity_review_report(
        raw_snapshot=raw_snapshot,
        policy=policy,
        generated_at=DECIDED_AT,
    )

    assert {record.project_id for record in resolved.records} == {PROJECT_A}
    assert {record.project_id for record in raw_snapshot.records} == {PROJECT_A, PROJECT_B}
    assert report.summary.raw_project_count == 2
    assert report.summary.resolved_project_count == 1
    assert report.summary.unresolved_candidate_count == 0
    assert report.candidates[0].disposition is IdentityDisposition.MERGE


def test_keep_separate_resolves_review_without_collapsing_projects() -> None:
    repository_url = "https://github.com/example/shared"
    raw_snapshot = _snapshot(
        _record(
            project_id=PROJECT_A,
            record_suffix="a",
            project_url="https://example.com/product",
            more_information_urls=[repository_url],
            project_name="Consumer Product",
        ),
        _record(
            project_id=PROJECT_B,
            record_suffix="b",
            project_url=repository_url,
            project_name="Reusable Framework",
        ),
    )
    policy = ProjectIdentityPolicy(
        policy_version="test",
        decisions=[_decision(disposition=IdentityDisposition.KEEP_SEPARATE)],
    )

    resolved = apply_project_identity_policy(raw_snapshot, policy)
    report = build_identity_review_report(
        raw_snapshot=raw_snapshot,
        policy=policy,
        generated_at=DECIDED_AT,
    )

    assert {record.project_id for record in resolved.records} == {PROJECT_A, PROJECT_B}
    assert report.summary.unresolved_candidate_count == 0
    assert report.candidates[0].disposition is IdentityDisposition.KEEP_SEPARATE


def test_reverted_decision_is_auditable_but_no_longer_changes_identity() -> None:
    raw_snapshot = _snapshot(
        _record(
            project_id=PROJECT_A,
            record_suffix="a",
            project_url="https://example.com",
        ),
        _record(
            project_id=PROJECT_B,
            record_suffix="b",
            project_url="https://apps.example.com/product",
        ),
    )
    policy = ProjectIdentityPolicy(
        policy_version="test",
        decisions=[
            _decision(
                disposition=IdentityDisposition.MERGE,
                status=IdentityDecisionStatus.REVERTED,
            )
        ],
    )

    resolved = apply_project_identity_policy(raw_snapshot, policy)
    report = build_identity_review_report(
        raw_snapshot=raw_snapshot,
        policy=policy,
        generated_at=DECIDED_AT,
    )

    assert {record.project_id for record in resolved.records} == {PROJECT_A, PROJECT_B}
    assert report.summary.active_merge_decision_count == 0
    assert report.summary.unresolved_candidate_count == 1
    assert report.candidates[0].decision_id is None


def test_github_issue_links_do_not_create_false_repository_candidates() -> None:
    raw_snapshot = _snapshot(
        _record(
            project_id=PROJECT_A,
            record_suffix="a",
            project_url="https://example.com/a",
            more_information_urls=["https://github.com/example/shared/issues/1"],
            project_name="Product A",
        ),
        _record(
            project_id=PROJECT_B,
            record_suffix="b",
            project_url="https://example.com/b",
            more_information_urls=["https://github.com/example/shared/issues/1"],
            project_name="Product B",
        ),
    )

    report = build_identity_review_report(
        raw_snapshot=raw_snapshot,
        policy=ProjectIdentityPolicy(policy_version="test"),
        generated_at=DECIDED_AT,
    )

    assert report.candidates == []


def test_policy_rejects_conflicting_active_alias_targets() -> None:
    project_c = "project-" + "f" * 20
    first = _decision(disposition=IdentityDisposition.MERGE)
    second = first.model_copy(
        update={
            "decision_id": "identity-decision-" + "1" * 20,
            "project_ids": [PROJECT_B, project_c],
            "canonical_project_id": project_c,
        }
    )

    with pytest.raises(ValidationError, match="conflicting merge targets"):
        ProjectIdentityPolicy(policy_version="test", decisions=[first, second])


def test_policy_rejects_multiple_active_decisions_for_one_candidate() -> None:
    first = _decision(disposition=IdentityDisposition.MERGE)
    duplicate = first.model_copy(update={"decision_id": "identity-decision-" + "1" * 20})

    with pytest.raises(ValidationError, match="multiple active identity decisions"):
        ProjectIdentityPolicy(policy_version="test", decisions=[first, duplicate])


def test_identity_report_counts_source_url_conflicts() -> None:
    raw_snapshot = _snapshot(
        _record(
            project_id=PROJECT_A,
            record_suffix="a",
            project_url="https://example.com",
        ),
        _record(
            project_id=PROJECT_A,
            record_suffix="b",
            project_url="https://example.com",
            project_name="Different Product",
        ),
    )
    raw_snapshot.issues.append(
        SourceParseIssue(
            issue_id="issue-" + "2" * 20,
            source_id="consumer",
            source_path="README.md",
            line_number=1,
            severity=IssueSeverity.WARNING,
            code="duplicate_project_identity",
            message="conflicting source identity",
            raw_markdown="* example",
        )
    )

    report = build_identity_review_report(
        raw_snapshot=raw_snapshot,
        policy=ProjectIdentityPolicy(policy_version="test"),
        generated_at=DECIDED_AT,
    )

    assert report.summary.source_identity_conflict_count == 1
    assert report.summary.unresolved_source_identity_conflict_count == 1
    assert report.source_identity_conflicts[0].decision_id is None
    assert report.source_identity_conflicts[0].records[0].source_path == "README.md"
    assert report.source_identity_conflicts[0].records[0].line_start == 1


def test_source_identity_decision_separates_distinct_projects_that_share_url() -> None:
    first_record = _record(
        project_id=PROJECT_A,
        record_suffix="a",
        project_url="https://example.com",
        project_name="First Product",
    )
    second_record = _record(
        project_id=PROJECT_A,
        record_suffix="b",
        project_url="https://example.com",
        project_name="Second Product",
    )
    raw_snapshot = _snapshot(first_record, second_record)
    raw_snapshot.issues.append(
        SourceParseIssue(
            issue_id="issue-" + "2" * 20,
            source_id="consumer",
            source_path="README.md",
            line_number=1,
            severity=IssueSeverity.WARNING,
            code="duplicate_project_identity",
            message="conflicting source identity",
            raw_markdown="* example",
        )
    )
    policy = ProjectIdentityPolicy(
        policy_version="test",
        source_record_decisions=[
            SourceIdentityDecision(
                decision_id="source-identity-decision-" + "3" * 20,
                disposition=IdentityDisposition.KEEP_SEPARATE,
                canonical_project_url="https://example.com",
                assignments=[
                    SourceIdentityAssignment(
                        source_record_id=first_record.source_record_id,
                        project_id=PROJECT_A,
                    ),
                    SourceIdentityAssignment(
                        source_record_id=second_record.source_record_id,
                        project_id=PROJECT_B,
                    ),
                ],
                reason="The URL was reused for two different products.",
                evidence_urls=["https://example.com"],
                decided_at=DECIDED_AT,
                decided_by="test-reviewer",
            )
        ],
    )

    resolved = apply_project_identity_policy(raw_snapshot, policy)
    report = build_identity_review_report(
        raw_snapshot=raw_snapshot,
        policy=policy,
        generated_at=DECIDED_AT,
    )

    assert {record.project_id for record in resolved.records} == {PROJECT_A, PROJECT_B}
    assert report.summary.source_identity_conflict_count == 1
    assert report.summary.unresolved_source_identity_conflict_count == 0
    assert report.summary.active_source_identity_decision_count == 1
    assert report.summary.unmatched_source_identity_decision_count == 0
    assert report.source_identity_conflicts[0].disposition is IdentityDisposition.KEEP_SEPARATE
    assert report.source_identity_conflicts[0].resolved_project_ids == [
        PROJECT_A,
        PROJECT_B,
    ]
    assert identity_review_matches_source(
        report=report,
        parsed_snapshot=resolved,
    )


def test_source_identity_policy_rejects_overlapping_active_decisions() -> None:
    assignment_a = SourceIdentityAssignment(
        source_record_id="record-" + "a" * 20,
        project_id=PROJECT_A,
    )
    assignment_b = SourceIdentityAssignment(
        source_record_id="record-" + "b" * 20,
        project_id=PROJECT_B,
    )
    first = SourceIdentityDecision(
        decision_id="source-identity-decision-" + "1" * 20,
        disposition=IdentityDisposition.KEEP_SEPARATE,
        canonical_project_url="https://example.com",
        assignments=[assignment_a, assignment_b],
        reason="First review.",
        evidence_urls=["https://example.com/a"],
        decided_at=DECIDED_AT,
        decided_by="test-reviewer",
    )
    second = first.model_copy(
        update={
            "decision_id": "source-identity-decision-" + "2" * 20,
            "evidence_urls": ["https://example.com/b"],
        }
    )

    with pytest.raises(ValidationError, match="multiple active identity decisions"):
        ProjectIdentityPolicy(
            policy_version="test",
            source_record_decisions=[first, second],
        )


def test_identity_report_exposes_source_decision_that_no_longer_matches_source() -> None:
    first_record = _record(
        project_id=PROJECT_A,
        record_suffix="a",
        project_url="https://example.com",
        project_name="First Product",
    )
    second_record = _record(
        project_id=PROJECT_A,
        record_suffix="b",
        project_url="https://example.com",
        project_name="Second Product",
    )
    stale_decision = SourceIdentityDecision(
        decision_id="source-identity-decision-" + "3" * 20,
        disposition=IdentityDisposition.KEEP_SEPARATE,
        canonical_project_url="https://example.com",
        assignments=[
            SourceIdentityAssignment(
                source_record_id=first_record.source_record_id,
                project_id=PROJECT_B,
            ),
            SourceIdentityAssignment(
                source_record_id="record-" + "f" * 20,
                project_id=PROJECT_A,
            ),
        ],
        reason="Previous source group.",
        evidence_urls=["https://example.com"],
        decided_at=DECIDED_AT,
        decided_by="test-reviewer",
    )

    raw_snapshot = _snapshot(first_record, second_record)
    policy = ProjectIdentityPolicy(
        policy_version="test",
        source_record_decisions=[stale_decision],
    )
    resolved = apply_project_identity_policy(raw_snapshot, policy)
    report = build_identity_review_report(
        raw_snapshot=raw_snapshot,
        policy=policy,
        generated_at=DECIDED_AT,
    )

    assert {record.project_id for record in resolved.records} == {PROJECT_A}
    assert report.summary.unresolved_source_identity_conflict_count == 1
    assert report.summary.unmatched_source_identity_decision_count == 1
    assert report.source_identity_conflicts[0].decision_id is None


def test_identity_report_rejects_same_size_but_different_identity_set() -> None:
    parsed_snapshot = _snapshot(
        _record(
            project_id=PROJECT_A,
            record_suffix="a",
            project_url="https://example.com/a",
        ),
        _record(
            project_id=PROJECT_B,
            record_suffix="b",
            project_url="https://example.com/b",
        ),
    )
    report = build_identity_review_report(
        raw_snapshot=parsed_snapshot,
        policy=ProjectIdentityPolicy(policy_version="test"),
        generated_at=DECIDED_AT,
    )
    changed_snapshot = parsed_snapshot.model_copy(deep=True)
    changed_snapshot.records[1].project_id = "project-" + "f" * 20

    assert identity_review_matches_source(
        report=report,
        parsed_snapshot=parsed_snapshot,
    )
    assert not identity_review_matches_source(
        report=report,
        parsed_snapshot=changed_snapshot,
    )

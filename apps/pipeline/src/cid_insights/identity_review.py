from __future__ import annotations

import hashlib
import json
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

from cid_insights.contracts.identity import (
    IdentityCandidateConfidence,
    IdentityCandidateRecord,
    IdentityCandidateSignal,
    IdentityDecisionStatus,
    IdentityDisposition,
    IdentityReviewReport,
    IdentityReviewSummary,
    ProjectIdentityCandidate,
    ProjectIdentityDecision,
    ProjectIdentityPolicy,
    SourceIdentityConflict,
    SourceIdentityDecision,
)
from cid_insights.contracts.source import ParsedSourceSnapshot, SourceRecord
from cid_insights.identity import canonicalize_public_url, normalize_name, stable_identifier


def load_project_identity_policy(path: Path) -> ProjectIdentityPolicy:
    return ProjectIdentityPolicy.model_validate_json(path.read_text(encoding="utf-8"))


def _active_decisions(policy: ProjectIdentityPolicy) -> list[ProjectIdentityDecision]:
    return [
        decision
        for decision in policy.decisions
        if decision.status is IdentityDecisionStatus.ACTIVE
    ]


def _project_aliases(policy: ProjectIdentityPolicy) -> dict[str, str]:
    aliases: dict[str, str] = {}
    for decision in _active_decisions(policy):
        if decision.disposition is not IdentityDisposition.MERGE:
            continue
        assert decision.canonical_project_id is not None
        for project_id in decision.project_ids:
            if project_id != decision.canonical_project_id:
                aliases[project_id] = decision.canonical_project_id
    return aliases


def _source_identity_conflict_groups(
    records: list[SourceRecord],
) -> dict[frozenset[str], list[SourceRecord]]:
    records_by_project_id: dict[str, list[SourceRecord]] = defaultdict(list)
    for record in records:
        records_by_project_id[record.project_id].append(record)

    groups: dict[frozenset[str], list[SourceRecord]] = {}
    for project_records in records_by_project_id.values():
        developer_ids = {record.developer_id for record in project_records}
        project_names = {normalize_name(record.project_name) for record in project_records}
        if len(project_records) < 2 or (len(developer_ids) == 1 and len(project_names) == 1):
            continue
        groups[frozenset(record.source_record_id for record in project_records)] = project_records
    return groups


def _matching_source_identity_decisions(
    snapshot: ParsedSourceSnapshot,
    policy: ProjectIdentityPolicy,
) -> dict[frozenset[str], SourceIdentityDecision]:
    conflict_groups = _source_identity_conflict_groups(snapshot.records)
    matching_decisions: dict[frozenset[str], SourceIdentityDecision] = {}
    for decision in policy.source_record_decisions:
        if decision.status is not IdentityDecisionStatus.ACTIVE:
            continue
        source_record_ids = frozenset(
            assignment.source_record_id for assignment in decision.assignments
        )
        project_records = conflict_groups.get(source_record_ids)
        if project_records is None:
            continue
        if decision.canonical_project_url != project_records[0].canonical_project_url:
            continue
        matching_decisions[source_record_ids] = decision
    return matching_decisions


def _source_record_project_ids(
    snapshot: ParsedSourceSnapshot,
    policy: ProjectIdentityPolicy,
) -> dict[str, str]:
    return {
        assignment.source_record_id: assignment.project_id
        for decision in _matching_source_identity_decisions(snapshot, policy).values()
        for assignment in decision.assignments
    }


def resolve_project_identity(project_id: str, policy: ProjectIdentityPolicy) -> str:
    aliases = _project_aliases(policy)
    resolved_id = project_id
    while resolved_id in aliases:
        resolved_id = aliases[resolved_id]
    return resolved_id


def apply_project_identity_policy(
    snapshot: ParsedSourceSnapshot,
    policy: ProjectIdentityPolicy,
) -> ParsedSourceSnapshot:
    aliases = _project_aliases(policy)
    source_record_project_ids = _source_record_project_ids(snapshot, policy)
    resolved_records = []
    for record in snapshot.records:
        resolved_id = source_record_project_ids.get(
            record.source_record_id,
            record.project_id,
        )
        while resolved_id in aliases:
            resolved_id = aliases[resolved_id]
        resolved_records.append(
            record.model_copy(update={"project_id": resolved_id})
            if resolved_id != record.project_id
            else record
        )
    return snapshot.model_copy(update={"records": resolved_records})


def project_identity_fingerprint(snapshot: ParsedSourceSnapshot) -> str:
    canonical_urls_by_project: dict[str, set[str]] = defaultdict(set)
    for record in snapshot.records:
        canonical_urls_by_project[record.project_id].add(record.canonical_project_url)
    payload = [
        {
            "project_id": project_id,
            "canonical_urls": sorted(canonical_urls),
        }
        for project_id, canonical_urls in sorted(canonical_urls_by_project.items())
    ]
    digest = hashlib.sha256(
        json.dumps(payload, ensure_ascii=False, sort_keys=True).encode()
    ).hexdigest()
    return f"project-identity-{digest[:20]}"


def _github_repository_url(value: str) -> str | None:
    try:
        canonical_url = canonicalize_public_url(value)
    except ValueError:
        return None
    parsed = urlsplit(canonical_url)
    if parsed.hostname != "github.com":
        return None
    path_parts = [part for part in parsed.path.split("/") if part]
    if len(path_parts) != 2:
        return None
    return f"https://github.com/{path_parts[0]}/{path_parts[1]}"


def _candidate_record(record: SourceRecord) -> IdentityCandidateRecord:
    return IdentityCandidateRecord(
        source_record_id=record.source_record_id,
        project_id=record.project_id,
        project_name=record.project_name,
        developer_id=record.developer_id,
        developer_name=record.developer_name,
        canonical_project_url=record.canonical_project_url,
        source_id=record.source_id,
        source_path=record.source_path,
        line_start=record.line_start,
        line_end=record.line_end,
        collected_on=record.collected_on,
        project_description=record.project_description,
    )


def _candidate_groups(
    records: list[SourceRecord],
) -> dict[tuple[str, ...], set[IdentityCandidateSignal]]:
    signals_by_project_ids: dict[tuple[str, ...], set[IdentityCandidateSignal]] = defaultdict(set)

    records_by_developer_and_name: dict[tuple[str, str], list[SourceRecord]] = defaultdict(list)
    for record in records:
        records_by_developer_and_name[
            (record.developer_id, normalize_name(record.project_name))
        ].append(record)
    for matching_records in records_by_developer_and_name.values():
        project_ids = tuple(sorted({record.project_id for record in matching_records}))
        if len(project_ids) > 1:
            signals_by_project_ids[project_ids].add(IdentityCandidateSignal.SAME_DEVELOPER_AND_NAME)

    records_by_repository: dict[str, list[SourceRecord]] = defaultdict(list)
    for record in records:
        repository_urls = {
            repository_url
            for raw_url in [record.project_url, *record.more_information_urls]
            if (repository_url := _github_repository_url(raw_url)) is not None
        }
        for repository_url in repository_urls:
            records_by_repository[repository_url].append(record)
    for matching_records in records_by_repository.values():
        project_ids = tuple(sorted({record.project_id for record in matching_records}))
        if len(project_ids) > 1:
            signals_by_project_ids[project_ids].add(
                IdentityCandidateSignal.SHARED_GITHUB_REPOSITORY
            )

    return signals_by_project_ids


def _source_identity_conflicts(
    *,
    raw_snapshot: ParsedSourceSnapshot,
    policy: ProjectIdentityPolicy,
) -> list[SourceIdentityConflict]:
    conflict_groups = _source_identity_conflict_groups(raw_snapshot.records)
    active_decisions_by_records = _matching_source_identity_decisions(
        raw_snapshot,
        policy,
    )
    conflicts: list[SourceIdentityConflict] = []
    for source_record_ids, project_records in conflict_groups.items():
        decision = active_decisions_by_records.get(source_record_ids)
        resolved_project_ids = (
            sorted({assignment.project_id for assignment in decision.assignments})
            if decision
            else []
        )
        canonical_project_url = project_records[0].canonical_project_url
        conflicts.append(
            SourceIdentityConflict(
                conflict_id=stable_identifier(
                    "source-identity-conflict",
                    "source-identity-conflict-v1",
                    canonical_project_url,
                    *sorted(source_record_ids),
                ),
                canonical_project_url=canonical_project_url,
                records=sorted(
                    [_candidate_record(record) for record in project_records],
                    key=lambda record: record.source_record_id,
                ),
                decision_id=decision.decision_id if decision else None,
                disposition=decision.disposition if decision else None,
                resolved_project_ids=resolved_project_ids,
            )
        )
    return sorted(
        conflicts,
        key=lambda conflict: (
            conflict.canonical_project_url,
            conflict.conflict_id,
        ),
    )


def build_identity_review_report(
    *,
    raw_snapshot: ParsedSourceSnapshot,
    policy: ProjectIdentityPolicy,
    generated_at: datetime | None = None,
) -> IdentityReviewReport:
    resolved_snapshot = apply_project_identity_policy(raw_snapshot, policy)
    decisions_by_project_ids = {
        tuple(sorted(decision.project_ids)): decision for decision in _active_decisions(policy)
    }
    records_by_project_id = defaultdict(list)
    for record in raw_snapshot.records:
        records_by_project_id[record.project_id].append(record)

    candidates = []
    for project_ids, signals in sorted(_candidate_groups(raw_snapshot.records).items()):
        decision = decisions_by_project_ids.get(project_ids)
        candidate_records = [
            record for project_id in project_ids for record in records_by_project_id[project_id]
        ]
        candidates.append(
            ProjectIdentityCandidate(
                candidate_id=stable_identifier(
                    "identity-candidate",
                    "project-identity-candidate-v1",
                    *project_ids,
                ),
                project_ids=list(project_ids),
                signals=sorted(signals, key=lambda signal: signal.value),
                confidence=(
                    IdentityCandidateConfidence.HIGH
                    if IdentityCandidateSignal.SAME_DEVELOPER_AND_NAME in signals
                    else IdentityCandidateConfidence.MEDIUM
                ),
                records=sorted(
                    [_candidate_record(record) for record in candidate_records],
                    key=lambda record: record.source_record_id,
                ),
                decision_id=decision.decision_id if decision else None,
                disposition=decision.disposition if decision else None,
            )
        )

    active_decisions = _active_decisions(policy)
    source_identity_conflicts = _source_identity_conflicts(
        raw_snapshot=raw_snapshot,
        policy=policy,
    )
    active_source_identity_decisions = [
        decision
        for decision in policy.source_record_decisions
        if decision.status is IdentityDecisionStatus.ACTIVE
    ]
    matched_source_identity_decision_ids = {
        conflict.decision_id
        for conflict in source_identity_conflicts
        if conflict.decision_id is not None
    }
    return IdentityReviewReport(
        source_snapshot_id=raw_snapshot.source_snapshot_id,
        source_revision=raw_snapshot.source_revision,
        policy_version=policy.policy_version,
        generated_at=generated_at or datetime.now(timezone.utc),
        summary=IdentityReviewSummary(
            source_record_count=len(raw_snapshot.records),
            raw_project_count=len({record.project_id for record in raw_snapshot.records}),
            resolved_project_count=len({record.project_id for record in resolved_snapshot.records}),
            candidate_count=len(candidates),
            unresolved_candidate_count=sum(
                candidate.decision_id is None for candidate in candidates
            ),
            active_merge_decision_count=sum(
                decision.disposition is IdentityDisposition.MERGE for decision in active_decisions
            ),
            active_keep_separate_decision_count=sum(
                decision.disposition is IdentityDisposition.KEEP_SEPARATE
                for decision in active_decisions
            ),
            source_identity_conflict_count=len(source_identity_conflicts),
            unresolved_source_identity_conflict_count=sum(
                conflict.decision_id is None for conflict in source_identity_conflicts
            ),
            active_source_identity_decision_count=len(active_source_identity_decisions),
            unmatched_source_identity_decision_count=sum(
                decision.decision_id not in matched_source_identity_decision_ids
                for decision in active_source_identity_decisions
            ),
            resolved_identity_fingerprint=project_identity_fingerprint(resolved_snapshot),
        ),
        candidates=candidates,
        source_identity_conflicts=source_identity_conflicts,
    )


def identity_review_fingerprint(report: IdentityReviewReport | None) -> str:
    if report is None:
        return "no-identity-review"
    stable_payload = report.model_dump(mode="json", exclude={"generated_at"})
    return stable_identifier(
        "identity-review",
        "identity-review-v1",
        json.dumps(stable_payload, ensure_ascii=False, sort_keys=True),
    )


def identity_review_matches_source(
    *,
    report: IdentityReviewReport,
    parsed_snapshot: ParsedSourceSnapshot,
) -> bool:
    return (
        report.source_snapshot_id == parsed_snapshot.source_snapshot_id
        and report.source_revision == parsed_snapshot.source_revision
        and report.summary.resolved_project_count
        == len({record.project_id for record in parsed_snapshot.records})
        and report.summary.resolved_identity_fingerprint
        == project_identity_fingerprint(parsed_snapshot)
        and report.summary.source_identity_conflict_count
        == sum(issue.code == "duplicate_project_identity" for issue in parsed_snapshot.issues)
    )

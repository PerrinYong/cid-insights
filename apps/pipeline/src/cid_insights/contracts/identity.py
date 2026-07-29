from __future__ import annotations

from datetime import date, datetime
from enum import Enum
from typing import Annotated, Literal

from pydantic import Field, HttpUrl, model_validator

from cid_insights.contracts.base import ContractModel

ProjectId = Annotated[str, Field(pattern=r"^project-[a-f0-9]+$")]


class IdentityDisposition(str, Enum):
    MERGE = "merge"
    KEEP_SEPARATE = "keep_separate"


class IdentityDecisionStatus(str, Enum):
    ACTIVE = "active"
    REVERTED = "reverted"


class IdentityCandidateSignal(str, Enum):
    SAME_DEVELOPER_AND_NAME = "same_developer_and_name"
    SHARED_GITHUB_REPOSITORY = "shared_github_repository"


class IdentityCandidateConfidence(str, Enum):
    HIGH = "high"
    MEDIUM = "medium"


class ProjectIdentityDecision(ContractModel):
    decision_id: str = Field(pattern=r"^identity-decision-[a-f0-9]+$")
    disposition: IdentityDisposition
    status: IdentityDecisionStatus = IdentityDecisionStatus.ACTIVE
    project_ids: list[ProjectId] = Field(min_length=2)
    canonical_project_id: ProjectId | None = None
    reason: str = Field(min_length=1)
    evidence_urls: list[HttpUrl] = Field(min_length=1)
    decided_at: datetime
    decided_by: str = Field(min_length=1)

    @model_validator(mode="after")
    def decision_shape_matches_disposition(self) -> ProjectIdentityDecision:
        if len(self.project_ids) != len(set(self.project_ids)):
            raise ValueError("identity decision project_ids must be unique")
        if len(self.evidence_urls) != len({str(url) for url in self.evidence_urls}):
            raise ValueError("identity decision evidence_urls must be unique")
        if self.disposition is IdentityDisposition.MERGE:
            if self.canonical_project_id not in self.project_ids:
                raise ValueError("merge canonical_project_id must be one of project_ids")
        elif self.canonical_project_id is not None:
            raise ValueError("keep_separate decisions cannot define canonical_project_id")
        return self


class SourceIdentityAssignment(ContractModel):
    source_record_id: str = Field(pattern=r"^record-[a-f0-9]+$")
    project_id: ProjectId


class SourceIdentityDecision(ContractModel):
    decision_id: str = Field(pattern=r"^source-identity-decision-[a-f0-9]+$")
    disposition: IdentityDisposition
    status: IdentityDecisionStatus = IdentityDecisionStatus.ACTIVE
    canonical_project_url: str = Field(min_length=1)
    assignments: list[SourceIdentityAssignment] = Field(min_length=2)
    reason: str = Field(min_length=1)
    evidence_urls: list[HttpUrl] = Field(min_length=1)
    decided_at: datetime
    decided_by: str = Field(min_length=1)

    @model_validator(mode="after")
    def assignments_match_disposition(self) -> SourceIdentityDecision:
        source_record_ids = [assignment.source_record_id for assignment in self.assignments]
        if len(source_record_ids) != len(set(source_record_ids)):
            raise ValueError("source identity assignment record ids must be unique")
        assigned_project_ids = {assignment.project_id for assignment in self.assignments}
        if self.disposition is IdentityDisposition.MERGE:
            if len(assigned_project_ids) != 1:
                raise ValueError("merge source identity decisions must assign one project id")
        elif len(assigned_project_ids) < 2:
            raise ValueError(
                "keep_separate source identity decisions must assign multiple project ids"
            )
        if len(self.evidence_urls) != len({str(url) for url in self.evidence_urls}):
            raise ValueError("source identity decision evidence_urls must be unique")
        return self


class ProjectIdentityPolicy(ContractModel):
    schema_version: Literal["1.0"] = "1.0"
    policy_version: str = Field(min_length=1)
    decisions: list[ProjectIdentityDecision] = Field(default_factory=list)
    source_record_decisions: list[SourceIdentityDecision] = Field(default_factory=list)

    @model_validator(mode="after")
    def active_merge_graph_must_be_unambiguous(self) -> ProjectIdentityPolicy:
        decision_ids = [decision.decision_id for decision in self.decisions]
        if len(decision_ids) != len(set(decision_ids)):
            raise ValueError("identity decision ids must be unique")

        aliases: dict[str, str] = {}
        dispositions_by_group: dict[frozenset[str], IdentityDisposition] = {}
        for decision in self.decisions:
            if decision.status is not IdentityDecisionStatus.ACTIVE:
                continue
            project_group = frozenset(decision.project_ids)
            if project_group in dispositions_by_group:
                raise ValueError("project group has multiple active identity decisions")
            dispositions_by_group[project_group] = decision.disposition
            if decision.disposition is not IdentityDisposition.MERGE:
                continue
            assert decision.canonical_project_id is not None
            for project_id in decision.project_ids:
                if project_id == decision.canonical_project_id:
                    continue
                existing = aliases.get(project_id)
                if existing is not None and existing != decision.canonical_project_id:
                    raise ValueError(f"project alias has conflicting merge targets: {project_id}")
                aliases[project_id] = decision.canonical_project_id

        for project_id in aliases:
            visited: set[str] = set()
            current = project_id
            while current in aliases:
                if current in visited:
                    raise ValueError(f"identity merge decisions contain a cycle: {project_id}")
                visited.add(current)
                current = aliases[current]

        source_decision_ids = [decision.decision_id for decision in self.source_record_decisions]
        if len(source_decision_ids) != len(set(source_decision_ids)):
            raise ValueError("source identity decision ids must be unique")
        assigned_records: set[str] = set()
        for decision in self.source_record_decisions:
            if decision.status is not IdentityDecisionStatus.ACTIVE:
                continue
            decision_record_ids = {
                assignment.source_record_id for assignment in decision.assignments
            }
            conflicting_records = assigned_records & decision_record_ids
            if conflicting_records:
                raise ValueError(
                    "source records have multiple active identity decisions: "
                    + ", ".join(sorted(conflicting_records))
                )
            assigned_records.update(decision_record_ids)
        return self


class IdentityCandidateRecord(ContractModel):
    source_record_id: str
    project_id: ProjectId
    project_name: str
    developer_id: str
    developer_name: str
    canonical_project_url: str
    source_id: str
    source_path: str = ""
    line_start: int | None = Field(default=None, ge=1)
    line_end: int | None = Field(default=None, ge=1)
    collected_on: date | None = None
    project_description: str = ""


class ProjectIdentityCandidate(ContractModel):
    candidate_id: str = Field(pattern=r"^identity-candidate-[a-f0-9]+$")
    project_ids: list[ProjectId] = Field(min_length=2)
    signals: list[IdentityCandidateSignal] = Field(min_length=1)
    confidence: IdentityCandidateConfidence
    records: list[IdentityCandidateRecord] = Field(min_length=2)
    decision_id: str | None = None
    disposition: IdentityDisposition | None = None


class SourceIdentityConflict(ContractModel):
    conflict_id: str = Field(pattern=r"^source-identity-conflict-[a-f0-9]+$")
    canonical_project_url: str
    records: list[IdentityCandidateRecord] = Field(min_length=2)
    decision_id: str | None = None
    disposition: IdentityDisposition | None = None
    resolved_project_ids: list[ProjectId] = Field(default_factory=list)


class IdentityReviewSummary(ContractModel):
    source_record_count: int = Field(ge=0)
    raw_project_count: int = Field(ge=0)
    resolved_project_count: int = Field(ge=0)
    candidate_count: int = Field(ge=0)
    unresolved_candidate_count: int = Field(ge=0)
    active_merge_decision_count: int = Field(ge=0)
    active_keep_separate_decision_count: int = Field(ge=0)
    source_identity_conflict_count: int = Field(ge=0)
    unresolved_source_identity_conflict_count: int = Field(default=0, ge=0)
    active_source_identity_decision_count: int = Field(default=0, ge=0)
    unmatched_source_identity_decision_count: int = Field(default=0, ge=0)
    resolved_identity_fingerprint: str | None = Field(
        default=None,
        pattern=r"^project-identity-[a-f0-9]+$",
    )


class IdentityReviewReport(ContractModel):
    schema_version: Literal["1.0"] = "1.0"
    source_snapshot_id: str
    source_revision: str
    policy_version: str
    generated_at: datetime
    summary: IdentityReviewSummary
    candidates: list[ProjectIdentityCandidate] = Field(default_factory=list)
    source_identity_conflicts: list[SourceIdentityConflict] = Field(default_factory=list)

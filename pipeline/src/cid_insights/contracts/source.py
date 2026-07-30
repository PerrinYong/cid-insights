from __future__ import annotations

from datetime import date, datetime
from enum import Enum
from typing import Literal

from pydantic import Field, model_validator

from cid_insights.contracts.base import ContractModel


class SourceDefinition(ContractModel):
    id: str = Field(pattern=r"^[a-z0-9][a-z0-9_-]*$")
    path: str = Field(min_length=1)
    audience: str = Field(min_length=1)
    archived: bool = False


class SourceManifest(ContractModel):
    schema_version: Literal["1.0"] = "1.0"
    repository: str = Field(min_length=1)
    branch: str = Field(min_length=1)
    sources: list[SourceDefinition] = Field(min_length=1)

    @model_validator(mode="after")
    def source_id_and_path_must_be_unique(self) -> SourceManifest:
        source_ids = [source.id for source in self.sources]
        source_paths = [source.path for source in self.sources]
        if len(source_ids) != len(set(source_ids)):
            raise ValueError("source ids must be unique")
        if len(source_paths) != len(set(source_paths)):
            raise ValueError("source paths must be unique")
        return self


class SourceFileSnapshot(ContractModel):
    source_id: str
    source_path: str
    audience: str
    archived: bool
    sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    byte_count: int = Field(ge=0)
    storage_path: str


class UpstreamSnapshot(ContractModel):
    schema_version: Literal["1.0"] = "1.0"
    snapshot_id: str = Field(pattern=r"^source-[a-f0-9]+$")
    repository: str
    repository_url: str
    branch: str
    revision: str = Field(pattern=r"^[a-f0-9]{40}$")
    fetched_at: datetime
    files: list[SourceFileSnapshot] = Field(min_length=1)


class ProjectStatus(str, Enum):
    ACTIVE = "active"
    DEVELOPING = "developing"
    CLOSED = "closed"
    UNKNOWN = "unknown"


class IssueSeverity(str, Enum):
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"


class SourceParseIssue(ContractModel):
    issue_id: str = Field(pattern=r"^issue-[a-f0-9]+$")
    source_id: str
    source_path: str
    line_number: int = Field(ge=1)
    severity: IssueSeverity
    code: str
    message: str
    raw_markdown: str


class SourceRecord(ContractModel):
    schema_version: Literal["1.0"] = "1.0"
    source_record_id: str = Field(pattern=r"^record-[a-f0-9]+$")
    source_snapshot_id: str
    source_revision: str
    source_id: str
    source_path: str
    source_board: str
    archived_source: bool
    line_start: int = Field(ge=1)
    line_end: int = Field(ge=1)
    collected_on: date | None = None
    developer_id: str = Field(pattern=r"^developer-[a-f0-9]+$")
    developer_name: str = Field(min_length=1)
    developer_location: str | None = None
    developer_github_url: str | None = None
    developer_links: list[str] = Field(default_factory=list)
    project_id: str = Field(pattern=r"^project-[a-f0-9]+$")
    project_name: str = Field(min_length=1)
    project_url: str
    canonical_project_url: str
    project_status: ProjectStatus
    project_description: str
    more_information_urls: list[str] = Field(default_factory=list)
    raw_markdown: str


class ParsedSourceSnapshot(ContractModel):
    schema_version: Literal["1.0"] = "1.0"
    source_snapshot_id: str
    source_revision: str
    parsed_at: datetime
    detected_project_entry_count: int = Field(default=0, ge=0)
    unparsed_project_entry_count: int = Field(default=0, ge=0)
    records: list[SourceRecord] = Field(default_factory=list)
    issues: list[SourceParseIssue] = Field(default_factory=list)


class ChangeKind(str, Enum):
    PROJECT_ADDED = "project_added"
    MATERIAL_DESCRIPTION_CHANGED = "material_description_changed"
    STATUS_CHANGED = "status_changed"
    PRIMARY_URL_CHANGED = "primary_url_changed"
    SOURCE_MOVED = "source_moved"
    PROJECT_REMOVED = "project_removed"
    FORMATTING_ONLY_CHANGED = "formatting_only_changed"
    LINK_UNREACHABLE = "link_unreachable"
    LINK_RECOVERED = "link_recovered"


class ProjectChange(ContractModel):
    change_id: str = Field(pattern=r"^change-[a-f0-9]+$")
    kind: ChangeKind
    project_id: str
    previous_source_record_id: str | None = None
    current_source_record_id: str | None = None
    changed_fields: list[str] = Field(default_factory=list)


class ChangeSet(ContractModel):
    schema_version: Literal["1.0"] = "1.0"
    baseline_snapshot_id: str | None = None
    current_snapshot_id: str
    generated_at: datetime
    changes: list[ProjectChange] = Field(default_factory=list)


class PreparedRunSummary(ContractModel):
    schema_version: Literal["1.0", "1.1"] = "1.1"
    run_id: str
    source_snapshot_id: str
    source_revision: str
    detected_project_entry_count: int = Field(ge=0)
    record_count: int = Field(ge=0)
    unique_project_count: int = Field(ge=0)
    parse_coverage: float = Field(ge=0, le=1)
    issue_count: int = Field(ge=0)
    error_count: int = Field(ge=0)
    baseline_error_count: int | None = Field(default=None, ge=0)
    new_error_count: int | None = Field(default=None, ge=0)
    resolved_error_count: int | None = Field(default=None, ge=0)
    change_count: int = Field(ge=0)
    analysis_job_count: int = Field(ge=0)
    skipped_analyzed_project_count: int = Field(default=0, ge=0)
    skipped_queued_project_count: int = Field(default=0, ge=0)
    triggered_via: str = "legacy_unknown"
    link_check_count: int = Field(default=0, ge=0)
    confirmed_unreachable_count: int = Field(default=0, ge=0)
    newly_confirmed_unreachable_count: int = Field(default=0, ge=0)
    active_identity_decision_count: int = Field(default=0, ge=0)
    unresolved_identity_candidate_count: int = Field(default=0, ge=0)
    source_identity_conflict_count: int = Field(default=0, ge=0)
    unresolved_source_identity_conflict_count: int = Field(default=0, ge=0)
    unmatched_source_identity_decision_count: int = Field(default=0, ge=0)
    parsed_snapshot_path: str
    change_set_path: str

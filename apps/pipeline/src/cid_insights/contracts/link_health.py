from __future__ import annotations

from datetime import datetime
from math import isclose
from typing import Literal

from pydantic import Field, model_validator

from cid_insights.contracts.base import ContractModel

LinkHealthStatus = Literal["healthy", "restricted", "unreachable", "unsafe"]
LinkHealthEventKind = Literal["confirmed_unreachable", "recovered", "unsafe_url"]


class LinkHealthPolicy(ContractModel):
    version: str
    enabled: bool = True
    maximum_checks_per_run: int = Field(default=100, ge=1, le=1000)
    concurrency: int = Field(default=12, ge=1, le=32)
    timeout_seconds: float = Field(default=8, gt=0, le=30)
    maximum_attempts_per_check: int = Field(default=2, ge=1, le=3)
    retry_backoff_seconds: float = Field(default=0.2, ge=0, le=5)
    confirmation_failures: int = Field(default=2, ge=2, le=10)
    maximum_new_confirmations_per_run: int = Field(default=5, ge=1, le=50)
    healthy_recheck_hours: int = Field(default=168, ge=1)
    confirmed_recheck_hours: int = Field(default=24, ge=1)
    head_fallback_status_codes: list[int] = Field(default_factory=lambda: [400, 404, 405, 501])
    restricted_status_codes: list[int] = Field(default_factory=lambda: [401, 403, 405, 429])
    user_agent: str = Field(
        default="CID-Insights-Link-Health/1.0 (+https://github.com/PerrinYong/chinese-independent-developer-insights)",
        min_length=1,
        max_length=300,
    )


class LinkProbeResult(ContractModel):
    status: LinkHealthStatus
    status_code: int | None = Field(default=None, ge=100, le=599)
    final_url: str | None = None
    response_time_ms: int = Field(ge=0)
    error_kind: str | None = Field(default=None, max_length=80)
    error_message: str | None = Field(default=None, max_length=300)

    @model_validator(mode="after")
    def failure_has_a_reason(self) -> LinkProbeResult:
        if self.status in {"unreachable", "unsafe"} and not self.error_kind:
            raise ValueError("unreachable and unsafe probe results require error_kind")
        return self


class ProjectLinkHealth(ContractModel):
    project_id: str = Field(pattern=r"^project-[a-f0-9]+$")
    url: str
    status: LinkHealthStatus
    checked_at: datetime
    probe_policy_version: str | None = None
    status_code: int | None = Field(default=None, ge=100, le=599)
    final_url: str | None = None
    response_time_ms: int = Field(ge=0)
    error_kind: str | None = None
    error_message: str | None = None
    consecutive_failures: int = Field(ge=0)
    confirmed_unreachable: bool = False

    @model_validator(mode="after")
    def confirmed_state_matches_failures(self) -> ProjectLinkHealth:
        if self.confirmed_unreachable and self.status != "unreachable":
            raise ValueError("confirmed unreachable link must have unreachable status")
        if self.status in {"healthy", "restricted"} and self.consecutive_failures:
            raise ValueError("reachable link cannot retain consecutive failures")
        return self


class LinkHealthEvent(ContractModel):
    event_id: str = Field(pattern=r"^link-event-[a-f0-9]+$")
    kind: LinkHealthEventKind
    project_id: str = Field(pattern=r"^project-[a-f0-9]+$")
    url: str
    occurred_at: datetime
    previous_status: LinkHealthStatus | None = None
    current_status: LinkHealthStatus
    consecutive_failures: int = Field(ge=0)


class LinkHealthSummary(ContractModel):
    total_project_count: int = Field(ge=0)
    checked_project_count: int = Field(ge=0)
    checked_this_run_count: int = Field(ge=0)
    reachable_project_count: int = Field(ge=0)
    failing_project_count: int = Field(ge=0)
    confirmed_unreachable_count: int = Field(ge=0)
    provisional_unreachable_count: int = Field(default=0, ge=0)
    unsafe_url_count: int = Field(ge=0)
    check_coverage: float = Field(ge=0, le=1)
    reachable_share: float | None = Field(default=None, ge=0, le=1)

    @model_validator(mode="after")
    def unreachable_counts_are_reconcilable(self) -> LinkHealthSummary:
        if self.confirmed_unreachable_count > self.failing_project_count:
            raise ValueError("confirmed unreachable count cannot exceed failing count")
        expected_provisional_count = self.failing_project_count - self.confirmed_unreachable_count
        if "provisional_unreachable_count" not in self.model_fields_set:
            # Link health 1.0 snapshots predate the explicit provisional count.
            self.provisional_unreachable_count = expected_provisional_count
        elif self.provisional_unreachable_count != expected_provisional_count:
            raise ValueError(
                "provisional unreachable count must reconcile failing and confirmed counts"
            )
        return self


class LinkHealthSnapshot(ContractModel):
    schema_version: Literal["1.0"] = "1.0"
    snapshot_id: str = Field(pattern=r"^link-health-[a-f0-9]+$")
    source_snapshot_id: str
    source_revision: str
    policy_version: str
    project_identity_fingerprint: str | None = Field(
        default=None,
        pattern=r"^project-identity-[a-f0-9]+$",
    )
    generated_at: datetime
    records: list[ProjectLinkHealth] = Field(default_factory=list)
    events: list[LinkHealthEvent] = Field(default_factory=list)
    summary: LinkHealthSummary

    @model_validator(mode="after")
    def summary_matches_records(self) -> LinkHealthSnapshot:
        project_ids = [record.project_id for record in self.records]
        if len(project_ids) != len(set(project_ids)):
            raise ValueError("link health records require unique project IDs")

        record_count = len(self.records)
        if self.summary.checked_project_count != record_count:
            raise ValueError("checked project count must match link health records")
        if self.summary.total_project_count < record_count:
            raise ValueError("total project count cannot be less than checked records")
        if self.summary.checked_this_run_count > record_count:
            raise ValueError("checked this run count cannot exceed checked project count")

        expected_reachable_count = sum(
            record.status in {"healthy", "restricted"} for record in self.records
        )
        expected_failing_count = sum(record.status == "unreachable" for record in self.records)
        expected_confirmed_count = sum(record.confirmed_unreachable for record in self.records)
        expected_unsafe_count = sum(record.status == "unsafe" for record in self.records)
        count_checks = (
            (
                "reachable project count",
                self.summary.reachable_project_count,
                expected_reachable_count,
            ),
            (
                "failing project count",
                self.summary.failing_project_count,
                expected_failing_count,
            ),
            (
                "confirmed unreachable count",
                self.summary.confirmed_unreachable_count,
                expected_confirmed_count,
            ),
            (
                "unsafe URL count",
                self.summary.unsafe_url_count,
                expected_unsafe_count,
            ),
        )
        for label, actual_count, expected_count in count_checks:
            if actual_count != expected_count:
                raise ValueError(f"{label} must match link health records")

        if self.summary.total_project_count:
            expected_coverage = record_count / self.summary.total_project_count
            if not isclose(
                self.summary.check_coverage,
                expected_coverage,
                rel_tol=0,
                abs_tol=1e-12,
            ):
                raise ValueError("check coverage must reconcile checked and total project counts")
        elif self.summary.check_coverage not in {0, 1}:
            # Link health 1.0 used both conventional values for an empty 0/0 dataset.
            raise ValueError("empty link health coverage must be zero or one")

        reachable_denominator = expected_reachable_count + expected_failing_count
        expected_reachable_share = (
            expected_reachable_count / reachable_denominator if reachable_denominator else None
        )
        if expected_reachable_share is None:
            if self.summary.reachable_share is not None:
                raise ValueError(
                    "reachable share must be absent when no reachable or failing links exist"
                )
        elif self.summary.reachable_share is None or not isclose(
            self.summary.reachable_share,
            expected_reachable_share,
            rel_tol=0,
            abs_tol=1e-12,
        ):
            raise ValueError("reachable share must reconcile reachable and failing project counts")
        return self

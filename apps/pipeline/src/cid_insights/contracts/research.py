from __future__ import annotations

from enum import Enum
from typing import Literal

from pydantic import AwareDatetime, Field, model_validator

from cid_insights.contracts.base import ContractModel

RESEARCH_ATTEMPT_LEDGER_FILENAME = "research-attempts.json"


class ResearchAttemptOutcome(str, Enum):
    IN_PROGRESS = "in_progress"
    SUCCESS = "success"
    FAILED = "failed"
    INTERRUPTED = "interrupted"


class ResearchRetryPolicy(ContractModel):
    max_attempts_per_job: int = Field(ge=1, le=20, strict=True)
    attempt_timeout_minutes: int = Field(ge=5, le=1440, strict=True)


class ResearchAttempt(ContractModel):
    attempt_number: int = Field(ge=1)
    started_at: AwareDatetime
    completed_at: AwareDatetime | None = None
    outcome: ResearchAttemptOutcome
    failure_code: str | None = Field(default=None, pattern=r"^[a-z0-9_]+$")
    failure_message: str | None = Field(default=None, max_length=1000)
    archived_output_directory: str | None = None

    @model_validator(mode="after")
    def validate_lifecycle(self) -> ResearchAttempt:
        if self.outcome is ResearchAttemptOutcome.IN_PROGRESS:
            if self.completed_at is not None:
                raise ValueError("in-progress research attempt cannot have completed_at")
            if self.failure_code is not None or self.failure_message is not None:
                raise ValueError("in-progress research attempt cannot have failure details")
        else:
            if self.completed_at is None:
                raise ValueError("completed research attempt requires completed_at")
            if self.completed_at < self.started_at:
                raise ValueError("research attempt completed_at cannot precede started_at")
        if self.outcome in {
            ResearchAttemptOutcome.FAILED,
            ResearchAttemptOutcome.INTERRUPTED,
        } and (self.failure_code is None or not self.failure_message):
            raise ValueError("failed or interrupted research attempt requires failure details")
        return self


class ResearchRetryAuthorization(ContractModel):
    authorized_at: AwareDatetime
    additional_attempts: int = Field(ge=1, le=10)
    note: str = Field(min_length=5, max_length=500)


class ResearchAttemptLedger(ContractModel):
    schema_version: Literal["1.0"] = "1.0"
    job_id: str
    run_id: str
    project_id: str
    base_max_attempts: int = Field(ge=1, le=20)
    attempt_timeout_minutes: int = Field(ge=5, le=1440)
    attempts: list[ResearchAttempt] = Field(default_factory=list)
    retry_authorizations: list[ResearchRetryAuthorization] = Field(default_factory=list)

    @property
    def allowed_attempt_count(self) -> int:
        return self.base_max_attempts + sum(
            authorization.additional_attempts for authorization in self.retry_authorizations
        )

    @property
    def retry_limit_reached(self) -> bool:
        return (
            len(self.attempts) >= self.allowed_attempt_count
            and not self.has_active_attempt
            and not self.succeeded
        )

    @property
    def has_active_attempt(self) -> bool:
        return bool(
            self.attempts and self.attempts[-1].outcome is ResearchAttemptOutcome.IN_PROGRESS
        )

    @property
    def succeeded(self) -> bool:
        return bool(self.attempts and self.attempts[-1].outcome is ResearchAttemptOutcome.SUCCESS)

    @model_validator(mode="after")
    def validate_sequence(self) -> ResearchAttemptLedger:
        expected_numbers = list(range(1, len(self.attempts) + 1))
        if [attempt.attempt_number for attempt in self.attempts] != expected_numbers:
            raise ValueError("research attempt numbers must be contiguous and start at one")
        if any(
            attempt.outcome is ResearchAttemptOutcome.IN_PROGRESS for attempt in self.attempts[:-1]
        ):
            raise ValueError("only the latest research attempt may be in progress")
        if any(attempt.outcome is ResearchAttemptOutcome.SUCCESS for attempt in self.attempts[:-1]):
            raise ValueError("successful research attempt must be terminal")
        return self


class ResearchAttemptStartResult(ContractModel):
    ledger_path: str
    attempt_number: int
    started_new_attempt: bool
    allowed_attempt_count: int
    remaining_attempt_count: int = Field(ge=0)

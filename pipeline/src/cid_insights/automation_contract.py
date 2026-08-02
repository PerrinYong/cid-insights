from __future__ import annotations

import json
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from cid_insights.analysis_provenance import model_meets_minimum_family
from cid_insights.contracts.review import QualityPolicy

_ALL_WEEKDAYS = {"MO", "TU", "WE", "TH", "FR", "SA", "SU"}


@dataclass(frozen=True)
class AutomationContractIssue:
    code: str
    message: str


@dataclass(frozen=True)
class AutomationContractInspection:
    required_check_count: int
    passed_check_count: int
    automation_id: str | None
    model: str | None
    recurrence: str | None
    issues: tuple[AutomationContractIssue, ...]

    @property
    def aligned(self) -> bool:
        return not self.issues


def default_local_automation_path(schedule_path: Path) -> Path:
    schedule = _load_daily_schedule(schedule_path)
    automation_id = _required_text(schedule["local_automation"], "automation_id")
    return Path.home() / ".codex" / "automations" / automation_id / "automation.toml"


def local_automation_is_enabled(schedule_path: Path) -> bool:
    """Return whether the schedule currently requires the Codex automation."""
    schedule = _load_daily_schedule(schedule_path)
    enabled = schedule["local_automation"].get("enabled", True)
    if not isinstance(enabled, bool):
        raise ValueError("local automation setting 'enabled' must be a boolean")
    return enabled


def _load_daily_schedule(schedule_path: Path) -> dict[str, Any]:
    schedule = json.loads(schedule_path.read_text(encoding="utf-8"))
    if not isinstance(schedule, dict):
        raise ValueError(f"daily schedule must be a JSON object: {schedule_path}")
    local_automation = schedule.get("local_automation")
    if not isinstance(local_automation, dict):
        raise ValueError(f"daily schedule must define a local_automation object: {schedule_path}")
    return schedule


def _required_text(values: dict[str, Any], key: str) -> str:
    value = values.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"local automation setting {key!r} must be non-empty text")
    return value.strip()


def _expected_time(value: str) -> tuple[int, int]:
    pieces = value.split(":")
    if len(pieces) != 2:
        raise ValueError("local automation setting 'at' must use HH:MM")
    try:
        hour, minute = (int(piece) for piece in pieces)
    except ValueError as error:
        raise ValueError("local automation setting 'at' must use HH:MM") from error
    if not 0 <= hour <= 23 or not 0 <= minute <= 59:
        raise ValueError("local automation setting 'at' must be a valid local time")
    return hour, minute


def _rrule_parts(rrule: str) -> dict[str, str]:
    if rrule.upper().startswith("RRULE:"):
        rrule = rrule[6:]
    parts: dict[str, str] = {}
    for segment in rrule.split(";"):
        key, separator, value = segment.partition("=")
        if not separator or not key or not value:
            raise ValueError(f"invalid local automation recurrence rule: {rrule}")
        parts[key.upper()] = value.upper()
    return parts


def _recurrence_matches(rrule: str, *, expected_hour: int, expected_minute: int) -> bool:
    parts = _rrule_parts(rrule)
    frequency = parts.get("FREQ")
    if frequency == "DAILY":
        byday = parts.get("BYDAY")
        daily = byday is None or set(byday.split(",")) == _ALL_WEEKDAYS
    elif frequency == "WEEKLY":
        daily = set(parts.get("BYDAY", "").split(",")) == _ALL_WEEKDAYS
    else:
        daily = False
    has_restricting_window = any(
        key in parts
        for key in (
            "BYMONTH",
            "BYMONTHDAY",
            "BYYEARDAY",
            "BYWEEKNO",
            "BYSETPOS",
            "COUNT",
            "UNTIL",
        )
    )
    return (
        daily
        and parts.get("INTERVAL", "1") == "1"
        and not has_restricting_window
        and parts.get("BYHOUR") == str(expected_hour)
        and parts.get("BYMINUTE") == str(expected_minute)
        and parts.get("BYSECOND", "0") == "0"
    )


def inspect_local_automation_contract(
    *,
    repository_root: Path,
    schedule_path: Path,
    automation_path: Path,
    quality_policy: QualityPolicy,
) -> AutomationContractInspection:
    schedule = _load_daily_schedule(schedule_path)
    local_expectation = schedule["local_automation"]
    automation_prompt = schedule.get("automation_prompt")
    if not isinstance(automation_prompt, str) or not automation_prompt.strip():
        raise ValueError("daily schedule must define a non-empty automation_prompt")

    expected_id = _required_text(local_expectation, "automation_id")
    expected_environment = _required_text(local_expectation, "execution_environment")
    expected_model = _required_text(local_expectation, "configured_model")
    expected_reasoning = _required_text(local_expectation, "reasoning_effort")
    expected_service_tier = _required_text(local_expectation, "service_tier")
    expected_notification = _required_text(local_expectation, "notification_policy")
    expected_hour, expected_minute = _expected_time(_required_text(local_expectation, "at"))

    if not automation_path.is_file():
        return AutomationContractInspection(
            required_check_count=13,
            passed_check_count=0,
            automation_id=None,
            model=None,
            recurrence=None,
            issues=(
                AutomationContractIssue(
                    code="local_automation_missing",
                    message=f"Codex local automation is missing: {automation_path}",
                ),
            ),
        )

    automation = tomllib.loads(automation_path.read_text(encoding="utf-8"))
    issues: list[AutomationContractIssue] = []
    passed_check_count = 0

    def check(code: str, condition: bool, message: str) -> None:
        nonlocal passed_check_count
        if condition:
            passed_check_count += 1
        else:
            issues.append(AutomationContractIssue(code=code, message=message))

    check(
        "automation_id_mismatch",
        automation.get("id") == expected_id,
        f"Codex automation id must be {expected_id!r}.",
    )
    check(
        "automation_kind_mismatch",
        automation.get("kind") == "cron",
        "Codex automation kind must be 'cron'.",
    )
    check(
        "automation_inactive",
        automation.get("status") == "ACTIVE",
        "Codex automation must be ACTIVE.",
    )
    check(
        "automation_model_mismatch",
        automation.get("model") == expected_model,
        f"Codex automation model must be {expected_model!r}.",
    )
    check(
        "automation_model_below_quality_floor",
        isinstance(automation.get("model"), str)
        and model_meets_minimum_family(
            automation["model"],
            quality_policy.analysis_provenance.minimum_model_family,
        ),
        (
            "Codex automation model must satisfy minimum family "
            f"{quality_policy.analysis_provenance.minimum_model_family!r}."
        ),
    )
    check(
        "automation_reasoning_effort_mismatch",
        automation.get("reasoning_effort") == expected_reasoning,
        f"Codex automation reasoning_effort must be {expected_reasoning!r}.",
    )
    check(
        "automation_service_tier_mismatch",
        automation.get("service_tier") == expected_service_tier,
        f"Codex automation service_tier must be {expected_service_tier!r}.",
    )
    check(
        "automation_notification_policy_mismatch",
        automation.get("notification_policy") == expected_notification,
        f"Codex automation notification_policy must be {expected_notification!r}.",
    )
    check(
        "automation_execution_environment_mismatch",
        automation.get("execution_environment") == expected_environment,
        f"Codex automation execution_environment must be {expected_environment!r}.",
    )
    target = automation.get("target")
    target_is_project = (
        isinstance(target, dict)
        and target.get("type") == "project"
        and isinstance(target.get("project_id"), str)
        and bool(target["project_id"].strip())
    )
    check(
        "automation_target_invalid",
        target_is_project,
        "Codex automation must target a concrete local Codex project.",
    )

    actual_workspaces = automation.get("cwds")
    resolved_root = repository_root.resolve()
    workspace_matches = (
        isinstance(actual_workspaces, list)
        and len(actual_workspaces) == 1
        and isinstance(actual_workspaces[0], str)
        and Path(actual_workspaces[0]).resolve() == resolved_root
    )
    check(
        "automation_workspace_mismatch",
        workspace_matches,
        f"Codex automation must target only repository root {resolved_root}.",
    )

    actual_prompt = automation.get("prompt")
    prompt_path = automation_prompt.strip()
    prompt_referenced = isinstance(actual_prompt, str) and (
        prompt_path in actual_prompt or prompt_path.replace("/", "\\") in actual_prompt
    )
    check(
        "automation_prompt_mismatch",
        prompt_referenced,
        f"Codex automation prompt must reference {prompt_path!r}.",
    )

    actual_rrule = automation.get("rrule")
    try:
        recurrence_matches = isinstance(actual_rrule, str) and _recurrence_matches(
            actual_rrule,
            expected_hour=expected_hour,
            expected_minute=expected_minute,
        )
    except ValueError:
        recurrence_matches = False
    check(
        "automation_recurrence_mismatch",
        recurrence_matches,
        (
            "Codex automation recurrence must run every day at "
            f"{expected_hour:02d}:{expected_minute:02d}."
        ),
    )

    return AutomationContractInspection(
        required_check_count=12,
        passed_check_count=passed_check_count,
        automation_id=automation.get("id") if isinstance(automation.get("id"), str) else None,
        model=(automation.get("model") if isinstance(automation.get("model"), str) else None),
        recurrence=actual_rrule if isinstance(actual_rrule, str) else None,
        issues=tuple(issues),
    )

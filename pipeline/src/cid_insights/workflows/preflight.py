from __future__ import annotations

import subprocess
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

from pydantic import Field

from cid_insights.automation_contract import (
    inspect_local_automation_contract,
    local_automation_is_enabled,
)
from cid_insights.contracts.base import ContractModel
from cid_insights.contracts.identity import IdentityReviewReport
from cid_insights.contracts.source import ParsedSourceSnapshot
from cid_insights.identity_review import (
    identity_review_matches_source,
    load_project_identity_policy,
)
from cid_insights.link_health import (
    link_health_snapshot_matches_source,
    load_link_health_policy,
    load_link_health_snapshot,
)
from cid_insights.quality import load_quality_policy, load_taxonomy
from cid_insights.research_attempts import load_research_retry_policy
from cid_insights.upstream import load_source_manifest
from cid_insights.workflows.coverage import load_research_capacity_settings


class ProductionReadinessIssue(ContractModel):
    code: str = Field(pattern=r"^[a-z0-9_]+$")
    message: str = Field(min_length=1)
    path: str | None = None


class ProductionReadinessReport(ContractModel):
    schema_version: Literal["1.1"] = "1.1"
    generated_at: datetime
    repository_root: str
    git_commit: str | None
    worktree_clean: bool
    local_automation_path: str | None
    local_automation_aligned: bool | None
    local_automation_id: str | None
    local_automation_model: str | None
    local_automation_recurrence: str | None
    required_check_count: int = Field(ge=0)
    passed_check_count: int = Field(ge=0)
    safe_to_start: bool
    issues: list[ProductionReadinessIssue]


def _git_output(repository_root: Path, *arguments: str) -> str:
    completed = subprocess.run(
        ["git", *arguments],
        cwd=repository_root,
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    return completed.stdout.rstrip()


def _validate_required_file(
    *,
    path: Path,
    check_code: str,
    loader: Callable[[Path], object],
    issues: list[ProductionReadinessIssue],
) -> object | None:
    if not path.is_file():
        issues.append(
            ProductionReadinessIssue(
                code=f"{check_code}_missing",
                message=f"Required production input is missing: {path}",
                path=path.as_posix(),
            )
        )
        return None
    try:
        return loader(path)
    except (OSError, TypeError, ValueError) as error:
        issues.append(
            ProductionReadinessIssue(
                code=f"{check_code}_invalid",
                message=str(error),
                path=path.as_posix(),
            )
        )
        return None


def inspect_production_readiness(
    *,
    repository_root: Path,
    baseline_path: Path,
    link_health_snapshot_path: Path,
    identity_review_path: Path,
    source_manifest_path: Path,
    identity_policy_path: Path,
    link_health_policy_path: Path,
    quality_policy_path: Path,
    taxonomy_path: Path,
    schedule_path: Path,
    local_automation_path: Path | None = None,
) -> ProductionReadinessReport:
    resolved_root = repository_root.resolve()
    issues: list[ProductionReadinessIssue] = []
    required_check_count = 11
    passed_check_count = 0
    git_commit: str | None = None
    worktree_clean = False
    local_automation_aligned: bool | None = None
    local_automation_id: str | None = None
    local_automation_model: str | None = None
    local_automation_recurrence: str | None = None

    try:
        detected_root = Path(_git_output(resolved_root, "rev-parse", "--show-toplevel")).resolve()
        if detected_root != resolved_root:
            issues.append(
                ProductionReadinessIssue(
                    code="repository_root_mismatch",
                    message=(
                        f"Expected repository root {resolved_root}, "
                        f"but Git resolved {detected_root}."
                    ),
                    path=resolved_root.as_posix(),
                )
            )
        else:
            passed_check_count += 1
        git_commit = _git_output(resolved_root, "rev-parse", "HEAD")
        worktree_changes = _git_output(
            resolved_root,
            "status",
            "--porcelain=v1",
            "--untracked-files=normal",
        )
        worktree_clean = not worktree_changes
        if worktree_clean:
            passed_check_count += 1
        else:
            changed_paths = [line[3:] for line in worktree_changes.splitlines() if len(line) > 3]
            displayed_paths = ", ".join(changed_paths[:10])
            if len(changed_paths) > 10:
                displayed_paths += f", … (+{len(changed_paths) - 10})"
            issues.append(
                ProductionReadinessIssue(
                    code="worktree_dirty",
                    message=(
                        "Git contains uncommitted, non-ignored changes. "
                        f"The unattended production cycle must not start: {displayed_paths}"
                    ),
                    path=resolved_root.as_posix(),
                )
            )
    except (OSError, subprocess.CalledProcessError, ValueError) as error:
        issues.append(
            ProductionReadinessIssue(
                code="git_repository_invalid",
                message=str(error),
                path=resolved_root.as_posix(),
            )
        )

    baseline = _validate_required_file(
        path=baseline_path,
        check_code="source_baseline",
        loader=lambda path: ParsedSourceSnapshot.model_validate_json(
            path.read_text(encoding="utf-8")
        ),
        issues=issues,
    )
    if baseline is not None:
        passed_check_count += 1

    quality_policy = _validate_required_file(
        path=quality_policy_path,
        check_code="quality_policy",
        loader=load_quality_policy,
        issues=issues,
    )
    if quality_policy is not None:
        passed_check_count += 1

    required_inputs: list[tuple[Path, str, Callable[[Path], object]]] = [
        (source_manifest_path, "source_manifest", load_source_manifest),
        (identity_policy_path, "identity_policy", load_project_identity_policy),
        (link_health_policy_path, "link_health_policy", load_link_health_policy),
        (taxonomy_path, "taxonomy", load_taxonomy),
        (schedule_path, "daily_schedule", load_research_capacity_settings),
        (schedule_path, "research_retry_policy", load_research_retry_policy),
    ]
    for path, check_code, loader in required_inputs:
        if (
            _validate_required_file(
                path=path,
                check_code=check_code,
                loader=loader,
                issues=issues,
            )
            is not None
        ):
            passed_check_count += 1

    try:
        automation_required = local_automation_is_enabled(schedule_path)
    except (OSError, TypeError, ValueError) as error:
        automation_required = True
        issues.append(
            ProductionReadinessIssue(
                code="local_automation_policy_invalid",
                message=str(error),
                path=schedule_path.as_posix(),
            )
        )
    if local_automation_path is not None and automation_required:
        required_check_count += 13
        if quality_policy is None:
            local_automation_aligned = False
            issues.append(
                ProductionReadinessIssue(
                    code="local_automation_contract_unverifiable",
                    message=(
                        "Codex local automation cannot be verified because the quality "
                        "policy is invalid."
                    ),
                    path=local_automation_path.as_posix(),
                )
            )
        else:
            try:
                automation_contract = inspect_local_automation_contract(
                    repository_root=resolved_root,
                    schedule_path=schedule_path,
                    automation_path=local_automation_path,
                    quality_policy=quality_policy,
                )
                passed_check_count += automation_contract.passed_check_count
                local_automation_aligned = automation_contract.aligned
                local_automation_id = automation_contract.automation_id
                local_automation_model = automation_contract.model
                local_automation_recurrence = automation_contract.recurrence
                issues.extend(
                    ProductionReadinessIssue(
                        code=issue.code,
                        message=issue.message,
                        path=local_automation_path.as_posix(),
                    )
                    for issue in automation_contract.issues
                )
            except (OSError, TypeError, ValueError) as error:
                local_automation_aligned = False
                issues.append(
                    ProductionReadinessIssue(
                        code="local_automation_invalid",
                        message=str(error),
                        path=local_automation_path.as_posix(),
                    )
                )
    elif local_automation_path is not None:
        local_automation_aligned = True

    compatibility_checks_passed = True
    if link_health_snapshot_path.is_file():
        try:
            link_health_snapshot = load_link_health_snapshot(link_health_snapshot_path)
            if (
                baseline is None
                or link_health_snapshot is None
                or not link_health_snapshot_matches_source(
                    snapshot=link_health_snapshot,
                    parsed_snapshot=baseline,
                )
            ):
                compatibility_checks_passed = False
                issues.append(
                    ProductionReadinessIssue(
                        code="link_health_snapshot_mismatch",
                        message="Link-health state does not match the current source baseline.",
                        path=link_health_snapshot_path.as_posix(),
                    )
                )
        except (OSError, TypeError, ValueError) as error:
            compatibility_checks_passed = False
            issues.append(
                ProductionReadinessIssue(
                    code="link_health_snapshot_invalid",
                    message=str(error),
                    path=link_health_snapshot_path.as_posix(),
                )
            )

    if identity_review_path.is_file():
        try:
            identity_review = IdentityReviewReport.model_validate_json(
                identity_review_path.read_text(encoding="utf-8")
            )
            if baseline is None or not identity_review_matches_source(
                report=identity_review,
                parsed_snapshot=baseline,
            ):
                compatibility_checks_passed = False
                issues.append(
                    ProductionReadinessIssue(
                        code="identity_review_mismatch",
                        message="Identity-review state does not match the current source baseline.",
                        path=identity_review_path.as_posix(),
                    )
                )
        except (OSError, TypeError, ValueError) as error:
            compatibility_checks_passed = False
            issues.append(
                ProductionReadinessIssue(
                    code="identity_review_invalid",
                    message=str(error),
                    path=identity_review_path.as_posix(),
                )
            )

    if compatibility_checks_passed:
        passed_check_count += 1

    return ProductionReadinessReport(
        generated_at=datetime.now(timezone.utc),
        repository_root=resolved_root.as_posix(),
        git_commit=git_commit,
        worktree_clean=worktree_clean,
        local_automation_path=(
            local_automation_path.resolve().as_posix()
            if local_automation_path is not None
            else None
        ),
        local_automation_aligned=local_automation_aligned,
        local_automation_id=local_automation_id,
        local_automation_model=local_automation_model,
        local_automation_recurrence=local_automation_recurrence,
        required_check_count=required_check_count,
        passed_check_count=passed_check_count,
        safe_to_start=not issues,
        issues=issues,
    )

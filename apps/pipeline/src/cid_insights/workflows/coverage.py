from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

from pydantic import Field, ValidationError

from cid_insights.analysis_provenance import analysis_run_meets_provenance_policy
from cid_insights.contracts.analysis import AgentRun, AnalysisJob
from cid_insights.contracts.base import ContractModel
from cid_insights.contracts.source import ParsedSourceSnapshot
from cid_insights.quality import load_quality_policy


class AnalysisCoverageStatus(ContractModel):
    schema_version: Literal["1.0"] = "1.0"
    generated_at: datetime
    source_snapshot_id: str
    source_revision: str
    quality_policy_version: str
    eligible_agents: list[str] = Field(min_length=1)
    minimum_model_family: str
    project_count: int = Field(ge=0)
    formal_analysis_project_count: int = Field(ge=0)
    eligible_analyzed_project_count: int = Field(ge=0)
    ineligible_formal_project_count: int = Field(ge=0)
    active_queued_project_count: int = Field(ge=0)
    remaining_unqueued_project_count: int = Field(ge=0)
    analysis_coverage: float = Field(ge=0, le=1)
    coverage_complete: bool


def formal_analysis_project_ids(analysis_root: Path) -> set[str]:
    if not analysis_root.is_dir():
        return set()
    return {
        project_directory.name
        for project_directory in analysis_root.glob("project-*")
        if project_directory.is_dir()
    }


def eligible_analysis_project_ids(
    analysis_root: Path,
    *,
    quality_policy_path: Path,
) -> set[str]:
    policy = load_quality_policy(quality_policy_path)
    eligible_project_ids: set[str] = set()
    if not analysis_root.is_dir():
        return eligible_project_ids

    for run_path in analysis_root.glob("project-*/analysis-*/agent-run.json"):
        try:
            run = AgentRun.model_validate_json(run_path.read_text(encoding="utf-8"))
        except (ValidationError, ValueError, OSError):
            continue
        if analysis_run_meets_provenance_policy(run, policy.analysis_provenance):
            eligible_project_ids.add(run_path.parents[1].name)
    return eligible_project_ids


def active_queued_project_ids(
    runs_root: Path,
    *,
    current_run_id: str | None = None,
) -> set[str]:
    """Return projects reserved by unfinished runs.

    Completed run directories are operational history, not active reservations.
    Invalid or missing state remains conservatively active to avoid duplicate work
    until the owner repairs it.
    """
    queued_project_ids: set[str] = set()
    if not runs_root.is_dir():
        return queued_project_ids

    for run_directory in runs_root.iterdir():
        if not run_directory.is_dir() or run_directory.name == current_run_id:
            continue
        state_path = run_directory / "run-state.json"
        try:
            run_phase = json.loads(state_path.read_text(encoding="utf-8")).get("phase")
        except (AttributeError, json.JSONDecodeError, OSError):
            run_phase = None
        if run_phase == "completed":
            continue

        for job_path in run_directory.glob("**/analysis-job.json"):
            try:
                job = AnalysisJob.model_validate_json(job_path.read_text(encoding="utf-8"))
            except (ValidationError, ValueError, OSError):
                continue
            queued_project_ids.add(job.project_id)
    return queued_project_ids


def inspect_analysis_coverage(
    *,
    baseline_path: Path,
    analysis_root: Path,
    runs_root: Path,
    quality_policy_path: Path,
) -> AnalysisCoverageStatus:
    baseline = ParsedSourceSnapshot.model_validate_json(baseline_path.read_text(encoding="utf-8"))
    policy = load_quality_policy(quality_policy_path)
    project_ids = {record.project_id for record in baseline.records}
    formal_project_ids = formal_analysis_project_ids(analysis_root) & project_ids
    eligible_project_ids = (
        eligible_analysis_project_ids(
            analysis_root,
            quality_policy_path=quality_policy_path,
        )
        & project_ids
    )
    queued_project_ids = (active_queued_project_ids(runs_root) & project_ids) - eligible_project_ids
    remaining_project_ids = project_ids - eligible_project_ids - queued_project_ids

    return AnalysisCoverageStatus(
        generated_at=datetime.now(timezone.utc),
        source_snapshot_id=baseline.source_snapshot_id,
        source_revision=baseline.source_revision,
        quality_policy_version=policy.version,
        eligible_agents=policy.analysis_provenance.eligible_agents,
        minimum_model_family=policy.analysis_provenance.minimum_model_family,
        project_count=len(project_ids),
        formal_analysis_project_count=len(formal_project_ids),
        eligible_analyzed_project_count=len(eligible_project_ids),
        ineligible_formal_project_count=len(formal_project_ids - eligible_project_ids),
        active_queued_project_count=len(queued_project_ids),
        remaining_unqueued_project_count=len(remaining_project_ids),
        analysis_coverage=(len(eligible_project_ids) / len(project_ids) if project_ids else 1),
        coverage_complete=project_ids <= eligible_project_ids,
    )

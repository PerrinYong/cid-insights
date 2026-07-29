from __future__ import annotations

import json
from datetime import datetime, timezone
from math import ceil
from pathlib import Path
from typing import Literal

from pydantic import Field, ValidationError

from cid_insights.analysis_catalog import load_latest_eligible_analysis_bundles
from cid_insights.analysis_jobs import analysis_input_fingerprint, source_record_input
from cid_insights.contracts.analysis import AnalysisBundle, AnalysisJob
from cid_insights.contracts.base import ContractModel
from cid_insights.contracts.source import ParsedSourceSnapshot
from cid_insights.quality import load_quality_policy
from cid_insights.source_records import representative_source_records


class AnalysisCoverageStatus(ContractModel):
    schema_version: Literal["1.2"] = "1.2"
    generated_at: datetime
    source_snapshot_id: str
    source_revision: str
    quality_policy_version: str
    eligible_agents: list[str] = Field(min_length=1)
    minimum_model_family: str
    project_count: int = Field(ge=0)
    formal_analysis_project_count: int = Field(ge=0)
    provenance_eligible_formal_project_count: int = Field(ge=0)
    eligible_analyzed_project_count: int = Field(ge=0)
    ineligible_formal_project_count: int = Field(ge=0)
    stale_formal_project_count: int = Field(ge=0)
    active_queued_project_count: int = Field(ge=0)
    remaining_unqueued_project_count: int = Field(ge=0)
    remaining_project_count: int = Field(ge=0)
    research_budget_per_cycle: int = Field(gt=0)
    minimum_full_budget_cycle_count: int = Field(ge=0)
    analysis_coverage: float = Field(ge=0, le=1)
    coverage_complete: bool


def load_research_budget(schedule_path: Path) -> int:
    try:
        schedule = json.loads(schedule_path.read_text(encoding="utf-8"))
        research_budget = schedule["research_budget_per_cycle"]
    except (KeyError, TypeError) as error:
        raise ValueError(
            f"daily schedule is missing research_budget_per_cycle: {schedule_path}"
        ) from error
    if isinstance(research_budget, bool) or not isinstance(research_budget, int):
        raise ValueError("research_budget_per_cycle must be an integer")
    if research_budget <= 0:
        raise ValueError("research_budget_per_cycle must be greater than zero")
    return research_budget


def minimum_full_budget_cycles(*, remaining_project_count: int, research_budget: int) -> int:
    if remaining_project_count < 0:
        raise ValueError("remaining_project_count must not be negative")
    if research_budget <= 0:
        raise ValueError("research_budget must be greater than zero")
    return ceil(remaining_project_count / research_budget)


def formal_analysis_project_ids(analysis_root: Path) -> set[str]:
    if not analysis_root.is_dir():
        return set()
    return {
        project_directory.name
        for project_directory in analysis_root.glob("project-*")
        if project_directory.is_dir()
    }


def _current_analysis_project_ids(
    parsed_snapshot: ParsedSourceSnapshot,
    *,
    analyses: dict[str, AnalysisBundle],
) -> set[str]:
    representative_records = representative_source_records(parsed_snapshot)
    return {
        project_id
        for project_id, bundle in analyses.items()
        if project_id in representative_records
        and bundle.run.source_fingerprint
        == analysis_input_fingerprint(source_record_input(representative_records[project_id]))
    }


def current_analysis_project_ids(
    parsed_snapshot: ParsedSourceSnapshot,
    *,
    analysis_root: Path,
    quality_policy_path: Path,
) -> set[str]:
    policy = load_quality_policy(quality_policy_path)
    analyses = load_latest_eligible_analysis_bundles(analysis_root, policy)
    return _current_analysis_project_ids(parsed_snapshot, analyses=analyses)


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
    schedule_path: Path,
) -> AnalysisCoverageStatus:
    baseline = ParsedSourceSnapshot.model_validate_json(baseline_path.read_text(encoding="utf-8"))
    policy = load_quality_policy(quality_policy_path)
    project_ids = {record.project_id for record in baseline.records}
    formal_project_ids = formal_analysis_project_ids(analysis_root) & project_ids
    eligible_analyses = load_latest_eligible_analysis_bundles(analysis_root, policy)
    provenance_eligible_project_ids = set(eligible_analyses) & project_ids
    eligible_project_ids = _current_analysis_project_ids(
        baseline,
        analyses=eligible_analyses,
    )
    stale_project_ids = provenance_eligible_project_ids - eligible_project_ids
    queued_project_ids = (active_queued_project_ids(runs_root) & project_ids) - eligible_project_ids
    remaining_project_ids = project_ids - eligible_project_ids - queued_project_ids
    research_budget = load_research_budget(schedule_path)
    remaining_project_count = len(queued_project_ids) + len(remaining_project_ids)

    return AnalysisCoverageStatus(
        generated_at=datetime.now(timezone.utc),
        source_snapshot_id=baseline.source_snapshot_id,
        source_revision=baseline.source_revision,
        quality_policy_version=policy.version,
        eligible_agents=policy.analysis_provenance.eligible_agents,
        minimum_model_family=policy.analysis_provenance.minimum_model_family,
        project_count=len(project_ids),
        formal_analysis_project_count=len(formal_project_ids),
        provenance_eligible_formal_project_count=len(provenance_eligible_project_ids),
        eligible_analyzed_project_count=len(eligible_project_ids),
        ineligible_formal_project_count=len(formal_project_ids - provenance_eligible_project_ids),
        stale_formal_project_count=len(stale_project_ids),
        active_queued_project_count=len(queued_project_ids),
        remaining_unqueued_project_count=len(remaining_project_ids),
        remaining_project_count=remaining_project_count,
        research_budget_per_cycle=research_budget,
        minimum_full_budget_cycle_count=minimum_full_budget_cycles(
            remaining_project_count=remaining_project_count,
            research_budget=research_budget,
        ),
        analysis_coverage=(len(eligible_project_ids) / len(project_ids) if project_ids else 1),
        coverage_complete=project_ids <= eligible_project_ids,
    )

from __future__ import annotations

import json
from datetime import datetime, timezone
from math import ceil
from pathlib import Path
from statistics import median
from typing import Annotated, Literal

from pydantic import Field, ValidationError

from cid_insights.analysis_catalog import load_latest_eligible_analysis_bundles
from cid_insights.analysis_jobs import analysis_input_fingerprint, source_record_input
from cid_insights.contracts.analysis import AnalysisBundle, AnalysisJob
from cid_insights.contracts.base import ContractModel
from cid_insights.contracts.source import ParsedSourceSnapshot
from cid_insights.project_classifications import current_classifications
from cid_insights.quality import load_quality_policy
from cid_insights.source_records import representative_source_records

CAMPAIGN_SUPERSESSION_FILENAME = "campaign-supersession.json"


def _run_reservation_was_superseded(run_directory: Path) -> bool:
    """Recognize auditable markers that release a program-managed reservation."""
    marker_path = run_directory / CAMPAIGN_SUPERSESSION_FILENAME
    try:
        marker = json.loads(marker_path.read_text(encoding="utf-8"))
    except (AttributeError, json.JSONDecodeError, OSError):
        return False
    return (
        isinstance(marker, dict)
        and marker.get("schema_version") == "1.0"
        and marker.get("run_id") == run_directory.name
        and marker.get("reason") in {"execution_contract_superseded", "isolated_worker_attempt"}
        and isinstance(marker.get("campaign_id"), str)
        and isinstance(marker.get("superseded_at"), str)
    )


class CoverageCapacityScenario(ContractModel):
    target_days: int = Field(gt=0)
    required_daily_research_budget: int = Field(ge=0)
    estimated_research_minutes_per_day: float | None = Field(default=None, ge=0)


class AnalysisCoverageStatus(ContractModel):
    schema_version: Literal["1.3"] = "1.3"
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
    classification_only_project_count: int = Field(default=0, ge=0)
    ineligible_formal_project_count: int = Field(ge=0)
    stale_formal_project_count: int = Field(ge=0)
    active_queued_project_count: int = Field(ge=0)
    remaining_unqueued_project_count: int = Field(ge=0)
    remaining_project_count: int = Field(ge=0)
    research_budget_per_cycle: int = Field(gt=0)
    minimum_full_budget_cycle_count: int = Field(ge=0)
    duration_sample_count: int = Field(ge=0)
    median_analysis_duration_seconds: float | None = Field(default=None, ge=0)
    estimated_minutes_per_configured_cycle: float | None = Field(default=None, ge=0)
    estimated_total_research_hours_remaining: float | None = Field(default=None, ge=0)
    capacity_scenarios: list[CoverageCapacityScenario]
    capacity_limitations: list[str] = Field(min_length=1)
    analysis_coverage: float = Field(ge=0, le=1)
    coverage_complete: bool


class ResearchCapacitySettings(ContractModel):
    research_budget_per_cycle: int = Field(gt=0, strict=True)
    coverage_planning_horizons_days: list[Annotated[int, Field(gt=0, strict=True)]] = Field(
        min_length=1
    )


def load_research_capacity_settings(schedule_path: Path) -> ResearchCapacitySettings:
    try:
        schedule = json.loads(schedule_path.read_text(encoding="utf-8"))
        settings = ResearchCapacitySettings.model_validate(
            {
                "research_budget_per_cycle": schedule["research_budget_per_cycle"],
                "coverage_planning_horizons_days": schedule["coverage_planning_horizons_days"],
            }
        )
    except (KeyError, TypeError) as error:
        raise ValueError(
            f"daily schedule is missing research capacity settings: {schedule_path}"
        ) from error
    if len(settings.coverage_planning_horizons_days) != len(
        set(settings.coverage_planning_horizons_days)
    ):
        raise ValueError("coverage_planning_horizons_days must not contain duplicates")
    if settings.coverage_planning_horizons_days != sorted(settings.coverage_planning_horizons_days):
        raise ValueError("coverage_planning_horizons_days must be sorted")
    return settings


def load_research_budget(schedule_path: Path) -> int:
    try:
        research_budget = json.loads(schedule_path.read_text(encoding="utf-8"))[
            "research_budget_per_cycle"
        ]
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


def build_capacity_scenarios(
    *,
    remaining_project_count: int,
    target_days: list[int],
    median_duration_seconds: float | None,
) -> list[CoverageCapacityScenario]:
    if remaining_project_count < 0:
        raise ValueError("remaining_project_count must not be negative")
    return [
        CoverageCapacityScenario(
            target_days=horizon,
            required_daily_research_budget=(
                ceil(remaining_project_count / horizon) if remaining_project_count else 0
            ),
            estimated_research_minutes_per_day=(
                round(
                    ceil(remaining_project_count / horizon) * median_duration_seconds / 60,
                    1,
                )
                if median_duration_seconds is not None
                else None
            ),
        )
        for horizon in target_days
    ]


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
        if _run_reservation_was_superseded(run_directory):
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
    classified_ids = (
        set(current_classifications(runs_root.parent, baseline))
        - eligible_project_ids
        - queued_project_ids
    )
    remaining_project_ids = project_ids - eligible_project_ids - queued_project_ids - classified_ids
    capacity_settings = load_research_capacity_settings(schedule_path)
    research_budget = capacity_settings.research_budget_per_cycle
    remaining_project_count = len(queued_project_ids) + len(remaining_project_ids)
    durations = [
        max(0.0, (bundle.run.completed_at - bundle.run.started_at).total_seconds())
        for project_id, bundle in eligible_analyses.items()
        if project_id in eligible_project_ids
    ]
    median_duration_seconds = float(median(durations)) if durations else None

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
        classification_only_project_count=len(classified_ids),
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
        duration_sample_count=len(durations),
        median_analysis_duration_seconds=median_duration_seconds,
        estimated_minutes_per_configured_cycle=(
            round(research_budget * median_duration_seconds / 60, 1)
            if median_duration_seconds is not None
            else None
        ),
        estimated_total_research_hours_remaining=(
            round(remaining_project_count * median_duration_seconds / 3600, 1)
            if median_duration_seconds is not None
            else None
        ),
        capacity_scenarios=build_capacity_scenarios(
            remaining_project_count=remaining_project_count,
            target_days=capacity_settings.coverage_planning_horizons_days,
            median_duration_seconds=median_duration_seconds,
        ),
        capacity_limitations=[
            (
                "耗时来自当前合格 Agent Run 的起止时间，包含研究与编辑过程，"
                "不等同于模型推理时长或计费时长。"
            ),
            (
                "情景假设每天执行一个完整研究循环、当前中位耗时可代表剩余项目，"
                "且未计入未来新增、失败重试、人工复核、重分析、停机或并行执行。"
            ),
            ("情景只给出目标周期所需的最低日吞吐，不会自动修改日程额度，也不是完成日期承诺。"),
            "宿主未报告 token 或费用时，程序不会根据墙钟耗时推算成本。",
        ],
        analysis_coverage=(len(eligible_project_ids) / len(project_ids) if project_ids else 1),
        coverage_complete=project_ids <= eligible_project_ids,
    )

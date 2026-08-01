from __future__ import annotations

import csv
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

from pydantic import Field, ValidationError

from cid_insights.analysis_provenance import analysis_bundle_meets_publication_policy
from cid_insights.contracts.analysis import (
    AnalysisExecutionRecord,
    AnalysisJob,
)
from cid_insights.contracts.base import ContractModel
from cid_insights.contracts.files import (
    analysis_bundle_relative_paths,
    load_analysis_bundle,
)
from cid_insights.quality import load_quality_policy


class AnalysisHistory(ContractModel):
    schema_version: Literal["1.0"] = "1.0"
    generated_at: datetime
    eligible_project_count: int = Field(ge=0)
    execution_count: int = Field(ge=0)
    executions: list[AnalysisExecutionRecord]


def _jobs_by_id(runs_root: Path) -> dict[str, AnalysisJob]:
    jobs: dict[str, AnalysisJob] = {}
    if not runs_root.is_dir():
        return jobs
    for job_path in runs_root.glob("*/**/analysis-job.json"):
        try:
            job = AnalysisJob.model_validate_json(job_path.read_text(encoding="utf-8"))
        except (ValidationError, ValueError, OSError):
            continue
        jobs[job.job_id] = job
    return jobs


def build_analysis_history(
    *,
    analysis_root: Path,
    runs_root: Path,
    quality_policy_path: Path,
) -> AnalysisHistory:
    policy = load_quality_policy(quality_policy_path)
    jobs_by_id = _jobs_by_id(runs_root)
    executions: list[AnalysisExecutionRecord] = []
    for analysis_path in sorted(analysis_root.glob("project-*/analysis-*/project-analysis.json")):
        artifact_directory = analysis_path.parent
        bundle = load_analysis_bundle(artifact_directory)
        if not analysis_bundle_meets_publication_policy(
            bundle.run,
            bundle.analysis.schema_version,
            policy.analysis_provenance,
        ):
            continue
        if bundle.execution is not None:
            executions.append(bundle.execution)
            continue
        job = bundle.job or jobs_by_id.get(bundle.run.job_id)
        run_id = (
            job.run_id
            if job is not None
            else (
                bundle.research_attempts.run_id
                if bundle.research_attempts is not None
                else "legacy_unknown"
            )
        )
        executions.append(
            AnalysisExecutionRecord(
                schema_version="1.1" if bundle.run.service_tier is not None else "1.0",
                analysis_id=bundle.analysis.analysis_id,
                project_id=bundle.analysis.project_id,
                job_id=bundle.run.job_id,
                run_id=run_id,
                source_fingerprint=bundle.run.source_fingerprint,
                trigger_mode=(
                    job.trigger_mode
                    if job is not None and job.trigger_mode is not None
                    else "legacy_unknown"
                ),
                triggered_via=(
                    job.triggered_via
                    if job is not None and job.triggered_via is not None
                    else "legacy_unknown"
                ),
                requested_at=(
                    job.requested_at
                    if job is not None and job.requested_at is not None
                    else bundle.run.started_at
                ),
                reason=job.reason if job is not None else "legacy_unknown",
                agent=bundle.run.agent,
                model=bundle.run.model,
                execution_surface=bundle.run.execution_surface or "legacy_unknown",
                orchestration_prompt=bundle.run.orchestration_prompt or "legacy_unknown",
                reasoning_effort=bundle.run.reasoning_effort,
                service_tier=bundle.run.service_tier,
                prompt_version=bundle.run.prompt_version,
                started_at=bundle.run.started_at,
                completed_at=bundle.run.completed_at,
                artifact_directory=artifact_directory.relative_to(analysis_root).as_posix(),
                result_files=[
                    relative_path.as_posix()
                    for relative_path in analysis_bundle_relative_paths(artifact_directory)
                ],
            )
        )
    executions.sort(
        key=lambda execution: (
            execution.completed_at,
            execution.project_id,
            execution.analysis_id,
        )
    )
    return AnalysisHistory(
        generated_at=datetime.now(timezone.utc),
        eligible_project_count=len({execution.project_id for execution in executions}),
        execution_count=len(executions),
        executions=executions,
    )


def write_analysis_history(
    *,
    analysis_root: Path,
    runs_root: Path,
    quality_policy_path: Path,
    json_output: Path,
    csv_output: Path,
) -> tuple[Path, Path]:
    history = build_analysis_history(
        analysis_root=analysis_root,
        runs_root=runs_root,
        quality_policy_path=quality_policy_path,
    )
    json_output.parent.mkdir(parents=True, exist_ok=True)
    json_output.write_text(
        history.model_dump_json(indent=2) + "\n",
        encoding="utf-8",
    )
    csv_output.parent.mkdir(parents=True, exist_ok=True)
    field_names = [
        "project_id",
        "analysis_id",
        "requested_at",
        "started_at",
        "completed_at",
        "trigger_mode",
        "triggered_via",
        "reason",
        "agent",
        "model",
        "execution_surface",
        "orchestration_prompt",
        "reasoning_effort",
        "service_tier",
        "prompt_version",
        "run_id",
        "job_id",
        "source_fingerprint",
        "artifact_directory",
        "result_files",
    ]
    with csv_output.open("w", encoding="utf-8-sig", newline="") as output_file:
        writer = csv.DictWriter(output_file, fieldnames=field_names)
        writer.writeheader()
        for execution in history.executions:
            row = execution.model_dump(mode="json")
            writer.writerow(
                {
                    field_name: (
                        "|".join(row[field_name])
                        if field_name == "result_files"
                        else row.get(field_name)
                    )
                    for field_name in field_names
                }
            )
    return json_output, csv_output

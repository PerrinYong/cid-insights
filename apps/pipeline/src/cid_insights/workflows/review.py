from __future__ import annotations

import json
import shutil
from datetime import datetime, timezone
from pathlib import Path

from pydantic import ValidationError

from cid_insights.contracts.analysis import AnalysisBundle
from cid_insights.contracts.review import (
    AnalysisProcessingSummary,
    ReviewDisposition,
)
from cid_insights.quality import (
    ANALYSIS_BUNDLE_FILENAMES,
    load_analysis_job,
    load_quality_policy,
    load_taxonomy,
    validate_analysis_job_output,
)
from cid_insights.workflows.daily import DailyPhase, DailyRunState


def _write_json(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def _move_job(job_directory: Path, destination_root: Path) -> Path:
    destination = destination_root / job_directory.name
    if destination.exists():
        raise FileExistsError(f"job destination already exists: {destination}")
    destination_root.mkdir(parents=True, exist_ok=True)
    return Path(shutil.move(str(job_directory), str(destination)))


def _publish_validated_bundle(
    *,
    bundle: AnalysisBundle,
    source_directory: Path,
    validated_root: Path,
) -> Path:
    destination = validated_root / bundle.analysis.project_id / bundle.analysis.analysis_id
    if destination.exists():
        if all(
            (destination / filename).read_bytes() == (source_directory / filename).read_bytes()
            for filename in ANALYSIS_BUNDLE_FILENAMES
        ):
            return destination
        raise FileExistsError(f"validated analysis has conflicting content: {destination}")
    temporary_destination = destination.with_name(f".{destination.name}.tmp")
    if temporary_destination.exists():
        shutil.rmtree(temporary_destination)
    temporary_destination.mkdir(parents=True, exist_ok=False)
    try:
        for filename in ANALYSIS_BUNDLE_FILENAMES:
            shutil.copy2(
                source_directory / filename,
                temporary_destination / filename,
            )
        destination.parent.mkdir(parents=True, exist_ok=True)
        temporary_destination.replace(destination)
    except Exception:
        shutil.rmtree(temporary_destination, ignore_errors=True)
        raise
    return destination


def _update_run_state(
    *,
    run_directory: Path,
    approved_count: int,
    review_required_count: int,
    rejected_count: int,
    pending_count: int,
) -> None:
    state_path = run_directory / "run-state.json"
    if not state_path.is_file():
        return
    run_state = DailyRunState.model_validate_json(state_path.read_text(encoding="utf-8"))
    run_state.job_counts.update(
        {
            "approved": approved_count,
            "review_required": review_required_count,
            "rejected": rejected_count,
            "pending": pending_count,
        }
    )
    if run_state.phase is DailyPhase.PREPARED:
        run_state.transition(
            DailyPhase.RESEARCHING,
            "Agent outputs are available for deterministic validation.",
        )
        run_state.transition(
            DailyPhase.VALIDATING,
            "Completed structural, evidence, taxonomy, and confidence checks.",
        )
        if review_required_count:
            run_state.transition(
                DailyPhase.REVIEW_PENDING,
                f"{review_required_count} analyses require human review.",
            )
        elif rejected_count or pending_count:
            run_state.transition(
                DailyPhase.PARTIAL,
                (f"{rejected_count} analyses were rejected and {pending_count} remain pending."),
            )
        else:
            run_state.transition(
                DailyPhase.AGGREGATING,
                f"{approved_count} analyses are approved for canonical merging.",
            )
    _write_json(state_path, run_state.model_dump(mode="json"))


def process_analysis_outputs(
    *,
    run_directory: Path,
    quality_policy_path: Path,
    taxonomy_path: Path,
) -> Path:
    policy = load_quality_policy(quality_policy_path)
    taxonomy = load_taxonomy(taxonomy_path)
    pending_root = run_directory / "jobs" / "pending"
    approved_count = 0
    review_required_count = 0
    rejected_count = 0
    pending_count = 0

    for job_directory in sorted(path for path in pending_root.iterdir() if path.is_dir()):
        job_path = job_directory / "analysis-job.json"
        output_directory = job_directory / "output"
        if not all(
            (output_directory / filename).is_file() for filename in ANALYSIS_BUNDLE_FILENAMES
        ):
            pending_count += 1
            continue

        try:
            job = load_analysis_job(job_path)
            decision, bundle = validate_analysis_job_output(
                job=job,
                output_directory=output_directory,
                policy=policy,
                taxonomy=taxonomy,
            )
            _write_json(
                output_directory / "review-decision.json",
                decision.model_dump(mode="json"),
            )
            if decision.disposition is ReviewDisposition.APPROVED:
                if bundle is None:
                    raise RuntimeError("approved analysis must have a validated bundle")
                _publish_validated_bundle(
                    bundle=bundle,
                    source_directory=output_directory,
                    validated_root=run_directory / "validated",
                )
                _move_job(job_directory, run_directory / "jobs" / "completed")
                approved_count += 1
            elif decision.disposition is ReviewDisposition.REVIEW_REQUIRED:
                _move_job(job_directory, run_directory / "review-queue")
                review_required_count += 1
            else:
                _move_job(job_directory, run_directory / "jobs" / "failed")
                rejected_count += 1
        except (
            ValidationError,
            ValueError,
            FileNotFoundError,
            OSError,
            RuntimeError,
        ) as error:
            _write_json(
                job_directory / "processing-error.json",
                {
                    "job_directory": job_directory.name,
                    "error_type": type(error).__name__,
                    "message": str(error),
                    "failed_at": datetime.now(timezone.utc).isoformat(),
                },
            )
            _move_job(job_directory, run_directory / "jobs" / "failed")
            rejected_count += 1

    summary = AnalysisProcessingSummary(
        run_id=run_directory.name,
        processed_at=datetime.now(timezone.utc),
        approved_count=approved_count,
        review_required_count=review_required_count,
        rejected_count=rejected_count,
        pending_count=pending_count,
    )
    summary_path = run_directory / "quality" / "analysis-processing-summary.json"
    _write_json(summary_path, summary.model_dump(mode="json"))
    _update_run_state(
        run_directory=run_directory,
        approved_count=approved_count,
        review_required_count=review_required_count,
        rejected_count=rejected_count,
        pending_count=pending_count,
    )
    return summary_path

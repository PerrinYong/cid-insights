from __future__ import annotations

import json
import shutil
from datetime import datetime, timezone
from pathlib import Path

from pydantic import ValidationError

from cid_insights.contracts.analysis import (
    AnalysisBundle,
    AnalysisExecutionRecord,
    AnalysisJob,
)
from cid_insights.contracts.files import (
    ANALYSIS_EXECUTION_RECORD_FILENAME,
    ANALYSIS_JOB_FILENAME,
    analysis_bundle_relative_paths,
    analysis_bundle_sha256,
    analysis_output_is_complete,
)
from cid_insights.contracts.research import RESEARCH_ATTEMPT_LEDGER_FILENAME
from cid_insights.contracts.review import (
    AnalysisProcessingSummary,
    AutomatedReviewDecision,
    HumanReviewResolution,
    ReviewDisposition,
)
from cid_insights.project_classifications import load_classifications
from cid_insights.quality import (
    load_analysis_job,
    load_quality_policy,
    load_taxonomy,
    validate_analysis_job_output,
)
from cid_insights.research_attempts import research_output_is_ready_for_processing
from cid_insights.workflows.daily import DailyPhase, DailyPhaseEvent, DailyRunState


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


def _apply_matching_human_review(
    *,
    decision: AutomatedReviewDecision,
    output_directory: Path,
    resolution_path: Path,
) -> AutomatedReviewDecision:
    """Approve only review reasons explicitly covered by the current reviewed bundle."""
    if decision.disposition is not ReviewDisposition.REVIEW_REQUIRED:
        return decision
    if not resolution_path.is_file() or decision.bundle_sha256 is None:
        return decision
    resolution = HumanReviewResolution.model_validate_json(
        resolution_path.read_text(encoding="utf-8")
    )
    if resolution.resolved_bundle_sha256 != analysis_bundle_sha256(output_directory):
        return decision
    if not set(decision.reasons).issubset(resolution.initial_reasons):
        return decision
    return decision.model_copy(update={"disposition": ReviewDisposition.APPROVED, "reasons": []})


def resume_review_job(
    *,
    run_directory: Path,
    job_id: str,
    reviewer_note: str,
) -> Path:
    """Return one manually corrected review or rejected item to validation."""
    if not job_id or Path(job_id).name != job_id:
        raise ValueError("job_id must be a single directory name")
    if not reviewer_note.strip():
        raise ValueError("reviewer_note must explain the review resolution")

    review_directory = run_directory / "review-queue" / job_id
    failed_directory = run_directory / "jobs" / "failed" / job_id
    if review_directory.is_dir():
        source_directory = review_directory
        fallback_disposition = ReviewDisposition.REVIEW_REQUIRED
    elif failed_directory.is_dir():
        source_directory = failed_directory
        fallback_disposition = ReviewDisposition.REJECTED
    else:
        raise FileNotFoundError(f"review or rejected job does not exist: {job_id}")
    pending_root = run_directory / "jobs" / "pending"
    state_path = run_directory / "run-state.json"
    run_state = None
    if state_path.is_file():
        run_state = DailyRunState.model_validate_json(state_path.read_text(encoding="utf-8"))
        if run_state.phase not in {DailyPhase.REVIEW_PENDING, DailyPhase.PARTIAL}:
            raise ValueError(
                "review jobs can only be resumed while the run is review_pending or partial: "
                f"{run_state.phase.value}"
            )
    decision_path = source_directory / "output" / "review-decision.json"
    decision = (
        AutomatedReviewDecision.model_validate_json(decision_path.read_text(encoding="utf-8"))
        if decision_path.is_file()
        else None
    )
    processing_error_path = source_directory / "processing-error.json"
    resolution_kind = (
        "metadata_correction"
        if source_directory == failed_directory
        and processing_error_path.is_file()
        and decision is not None
        and decision.disposition is ReviewDisposition.APPROVED
        else "requeue_after_review"
    )
    job_path = source_directory / "analysis-job.json"
    job = load_analysis_job(job_path) if job_path.is_file() else None
    resolved_bundle_sha256 = analysis_bundle_sha256(source_directory / "output")
    resolution_path = source_directory / "review-resolution.json"
    previous_resolution = (
        HumanReviewResolution.model_validate_json(resolution_path.read_text(encoding="utf-8"))
        if resolution_path.is_file()
        else None
    )
    initial_bundle_sha256 = (
        previous_resolution.initial_bundle_sha256
        if previous_resolution is not None
        else decision.bundle_sha256
        if decision is not None
        else None
    )
    resolution = HumanReviewResolution(
        job_id=job_id,
        run_id=decision.run_id if decision is not None else run_directory.name,
        project_id=(
            decision.project_id
            if decision is not None
            else job.project_id
            if job is not None
            else job_id
        ),
        resolution=resolution_kind,
        reviewer_note=reviewer_note.strip(),
        initial_disposition=(
            previous_resolution.initial_disposition
            if previous_resolution is not None
            else decision.disposition
            if decision is not None
            else fallback_disposition
        ),
        initial_reasons=(
            previous_resolution.initial_reasons
            if previous_resolution is not None
            else decision.reasons
            if decision is not None
            else []
        ),
        initial_bundle_sha256=initial_bundle_sha256,
        resolved_bundle_sha256=resolved_bundle_sha256,
        content_changed=(
            initial_bundle_sha256 != resolved_bundle_sha256
            if initial_bundle_sha256 is not None and resolved_bundle_sha256 is not None
            else None
        ),
        resolved_at=datetime.now(timezone.utc),
    )
    _write_json(
        resolution_path,
        resolution.model_dump(mode="json"),
    )
    if processing_error_path.is_file():
        processing_error_path.unlink()
    resumed_directory = _move_job(source_directory, pending_root)

    if run_state is not None:
        if run_state.phase is DailyPhase.REVIEW_PENDING:
            run_state.transition(
                DailyPhase.PARTIAL,
                f"{job_id} was manually reviewed and returned for deterministic validation.",
            )
        else:
            run_state.events.append(
                DailyPhaseEvent(
                    phase=DailyPhase.PARTIAL,
                    at=datetime.now(timezone.utc),
                    summary=(
                        f"{job_id} was manually reviewed and returned for deterministic validation."
                    ),
                )
            )
        run_state.job_counts["pending"] = len(list(pending_root.iterdir()))
        run_state.job_counts["review_required"] = len(
            list((run_directory / "review-queue").iterdir())
        )
        run_state.job_counts["rejected"] = len(list((run_directory / "jobs" / "failed").iterdir()))
        _write_json(state_path, run_state.model_dump(mode="json"))
    return resumed_directory


def _publish_validated_bundle(
    *,
    bundle: AnalysisBundle,
    source_directory: Path,
    validated_root: Path,
) -> Path:
    destination = validated_root / bundle.analysis.project_id / bundle.analysis.analysis_id
    review_resolution_path = source_directory.parent / "review-resolution.json"
    job_path = source_directory.parent / ANALYSIS_JOB_FILENAME
    job = AnalysisJob.model_validate_json(job_path.read_text(encoding="utf-8"))
    source_files = {
        relative_path: source_directory / relative_path
        for relative_path in analysis_bundle_relative_paths(source_directory)
        if relative_path != Path(ANALYSIS_EXECUTION_RECORD_FILENAME)
    }
    research_attempt_ledger_path = source_directory.parent / RESEARCH_ATTEMPT_LEDGER_FILENAME
    if research_attempt_ledger_path.is_file():
        source_files[Path(RESEARCH_ATTEMPT_LEDGER_FILENAME)] = research_attempt_ledger_path
    if review_resolution_path.is_file():
        source_files[Path("review-resolution.json")] = review_resolution_path
    source_files[Path(ANALYSIS_JOB_FILENAME)] = job_path
    result_files = sorted(
        [
            *(relative_path.as_posix() for relative_path in source_files),
            ANALYSIS_EXECUTION_RECORD_FILENAME,
        ]
    )
    execution = AnalysisExecutionRecord(
        schema_version="1.1" if bundle.run.service_tier is not None else "1.0",
        analysis_id=bundle.analysis.analysis_id,
        project_id=bundle.analysis.project_id,
        job_id=bundle.run.job_id,
        run_id=job.run_id,
        source_fingerprint=bundle.run.source_fingerprint,
        trigger_mode=job.trigger_mode or "legacy_unknown",
        triggered_via=job.triggered_via or "legacy_unknown",
        requested_at=job.requested_at or bundle.run.started_at,
        reason=job.reason,
        agent=bundle.run.agent,
        model=bundle.run.model,
        execution_surface=bundle.run.execution_surface or "legacy_unknown",
        orchestration_prompt=bundle.run.orchestration_prompt or "legacy_unknown",
        reasoning_effort=bundle.run.reasoning_effort,
        service_tier=bundle.run.service_tier,
        prompt_version=bundle.run.prompt_version,
        started_at=bundle.run.started_at,
        completed_at=bundle.run.completed_at,
        artifact_directory=(f"{bundle.analysis.project_id}/{bundle.analysis.analysis_id}"),
        result_files=result_files,
    )
    execution_content = execution.model_dump_json(indent=2) + "\n"
    if destination.exists():
        if (
            all(
                (destination / relative_path).is_file()
                and (destination / relative_path).read_bytes() == source_path.read_bytes()
                for relative_path, source_path in source_files.items()
            )
            and (destination / ANALYSIS_EXECUTION_RECORD_FILENAME).is_file()
            and (destination / ANALYSIS_EXECUTION_RECORD_FILENAME).read_text(encoding="utf-8")
            == execution_content
        ):
            return destination
        raise FileExistsError(f"validated analysis has conflicting content: {destination}")
    temporary_destination = destination.with_name(f".{destination.name}.tmp")
    if temporary_destination.exists():
        shutil.rmtree(temporary_destination)
    temporary_destination.mkdir(parents=True, exist_ok=False)
    try:
        for relative_path, source_path in source_files.items():
            destination_path = temporary_destination / relative_path
            destination_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(
                source_path,
                destination_path,
            )
        (temporary_destination / ANALYSIS_EXECUTION_RECORD_FILENAME).write_text(
            execution_content,
            encoding="utf-8",
        )
        destination.parent.mkdir(parents=True, exist_ok=True)
        temporary_destination.replace(destination)
    except Exception:
        shutil.rmtree(temporary_destination, ignore_errors=True)
        raise
    return destination


def _quarantine_agent_execution_record(output_directory: Path) -> None:
    """Preserve but exclude an Agent-authored record that the program owns."""
    execution_path = output_directory / ANALYSIS_EXECUTION_RECORD_FILENAME
    if not execution_path.is_file():
        return
    quarantine_path = output_directory / "analysis-execution.agent-output.json"
    if quarantine_path.exists():
        if quarantine_path.read_bytes() != execution_path.read_bytes():
            raise ValueError("Agent produced conflicting non-authoritative execution records")
        execution_path.unlink()
        return
    execution_path.replace(quarantine_path)


def _update_run_state(
    *,
    run_directory: Path,
    approved_count: int,
    classification_only_count: int,
    review_required_count: int,
    rejected_count: int,
    pending_count: int,
) -> None:
    state_path = run_directory / "run-state.json"
    if not state_path.is_file():
        return
    run_state = DailyRunState.model_validate_json(state_path.read_text(encoding="utf-8"))
    if classification_only_count:
        run_state.job_counts["classification_only"] = classification_only_count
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
    if run_state.phase in {DailyPhase.RESEARCHING, DailyPhase.PARTIAL}:
        run_state.transition(
            DailyPhase.VALIDATING,
            "Completed structural, evidence, taxonomy, and confidence checks.",
        )
    if run_state.phase is DailyPhase.VALIDATING:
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
    is_empty_maintenance_run = not any(
        (approved_count, review_required_count, rejected_count, pending_count)
    ) and (
        (run_directory / "manual-review-summary.json").is_file()
        or (run_directory / "backfill-summary.json").is_file()
    )
    if is_empty_maintenance_run and run_state.phase is DailyPhase.AGGREGATING:
        run_state.transition(
            DailyPhase.PUBLICATION_READY,
            "No new analyses require canonical publication.",
        )
        run_state.transition(
            DailyPhase.COMPLETED,
            "Duplicate-only analysis run completed without changing canonical assets.",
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
    classifications = load_classifications(run_directory.parent.parent, taxonomy)

    for job_directory in sorted(path for path in pending_root.iterdir() if path.is_dir()):
        job_path = job_directory / "analysis-job.json"
        output_directory = job_directory / "output"
        label = None

        try:
            job = load_analysis_job(job_path)
            label = classifications.get(job.project_id)
            if label:
                label.check_source(job.source_record)
                process_path = job_directory / "codex-process.json"
                if (
                    job.job_id != job_directory.name
                    or job.run_id != run_directory.name
                    or job.source_fingerprint != label.source_fingerprint
                    or job.taxonomy_version != label.taxonomy_version
                    or job.trigger_mode != "incremental_change"
                    or job.analysis_mode != "full_research"
                    or job.prior_analysis is not None
                    or (job_directory / RESEARCH_ATTEMPT_LEDGER_FILENAME).exists()
                    or (job_directory / "review-resolution.json").exists()
                    or (
                        process_path.exists()
                        and json.loads(process_path.read_bytes()).get("status") != "exited"
                    )
                    or any(output_directory.iterdir())
                ):
                    raise ValueError("Classification cannot replace active or existing research")
                _move_job(job_directory, run_directory / "jobs" / "classified")
                continue
            if not analysis_output_is_complete(output_directory, job):
                continue
            if not research_output_is_ready_for_processing(job_directory):
                continue
            _quarantine_agent_execution_record(output_directory)
            decision, bundle = validate_analysis_job_output(
                job=job,
                output_directory=output_directory,
                policy=policy,
                taxonomy=taxonomy,
            )
            decision = _apply_matching_human_review(
                decision=decision,
                output_directory=output_directory,
                resolution_path=job_directory / "review-resolution.json",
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
            elif decision.disposition is ReviewDisposition.REVIEW_REQUIRED:
                _move_job(job_directory, run_directory / "review-queue")
            else:
                _move_job(job_directory, run_directory / "jobs" / "failed")
        except (
            ValidationError,
            ValueError,
            FileNotFoundError,
            OSError,
            RuntimeError,
        ) as error:
            if label is not None:
                # The Job may still be in use. Preserve it in place for inspection.
                raise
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

    approved_count = len(list((run_directory / "jobs" / "completed").iterdir()))
    classification_only_count = len(
        list((run_directory / "jobs" / "classified").glob("*/analysis-job.json"))
    )
    review_required_count = len(list((run_directory / "review-queue").iterdir()))
    rejected_count = len(list((run_directory / "jobs" / "failed").iterdir()))
    pending_count = len(list(pending_root.iterdir()))
    summary = AnalysisProcessingSummary(
        run_id=run_directory.name,
        processed_at=datetime.now(timezone.utc),
        approved_count=approved_count,
        classification_only_count=classification_only_count,
        review_required_count=review_required_count,
        rejected_count=rejected_count,
        pending_count=pending_count,
    )
    summary_path = run_directory / "quality" / "analysis-processing-summary.json"
    _write_json(summary_path, summary.model_dump(mode="json"))
    _update_run_state(
        run_directory=run_directory,
        approved_count=approved_count,
        classification_only_count=classification_only_count,
        review_required_count=review_required_count,
        rejected_count=rejected_count,
        pending_count=pending_count,
    )
    return summary_path

from __future__ import annotations

import json
import shutil
import tempfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from cid_insights.analysis_catalog import (
    prune_project_analysis_directories,
    semantic_audit_allows_bundle,
)
from cid_insights.analysis_provenance import analysis_bundle_meets_publication_policy
from cid_insights.analytical_snapshot import build_analytical_snapshot
from cid_insights.contracts.files import analysis_bundle_sha256, load_analysis_bundle
from cid_insights.contracts.identity import IdentityReviewReport
from cid_insights.contracts.link_health import LinkHealthSnapshot
from cid_insights.contracts.review import QualityPolicy
from cid_insights.contracts.source import ParsedSourceSnapshot
from cid_insights.identity_review import identity_review_matches_source
from cid_insights.link_health import link_health_snapshot_matches_source
from cid_insights.quality import load_quality_policy
from cid_insights.serving import build_serving_bundle, publish_frontend_bundle
from cid_insights.source_storage import promote_current_source_directory
from cid_insights.workflows.daily import DailyPhase, DailyRunState


@dataclass(frozen=True)
class PublishedOutputs:
    promoted_analysis_count: int
    serving_manifest_path: Path
    analytical_manifest_path: Path
    frontend_manifest_path: Path
    effective_link_health_path: Path | None
    effective_identity_review_path: Path | None


def _write_json(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = path.with_name(f".{path.name}.tmp")
    temporary_path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    temporary_path.replace(path)


def _same_analysis_bundle(source: Path, destination: Path) -> bool:
    source_bundle_sha256 = analysis_bundle_sha256(source)
    destination_bundle_sha256 = analysis_bundle_sha256(destination)
    required_files_match = (
        source_bundle_sha256 is not None and source_bundle_sha256 == destination_bundle_sha256
    )
    source_resolution = source / "review-resolution.json"
    destination_resolution = destination / "review-resolution.json"
    return required_files_match and (
        source_resolution.exists() == destination_resolution.exists()
        and (
            not source_resolution.exists()
            or source_resolution.read_bytes() == destination_resolution.read_bytes()
        )
    )


def _promote_validated_analyses(
    *,
    validated_root: Path,
    analysis_root: Path,
    quality_policy: QualityPolicy | None = None,
) -> int:
    effective_quality_policy = quality_policy or load_quality_policy(
        Path("config/quality/defaults.json")
    )
    promoted_count = 0
    for analysis_path in sorted(validated_root.glob("project-*/analysis-*/project-analysis.json")):
        source_directory = analysis_path.parent
        bundle = load_analysis_bundle(source_directory)
        project_root = analysis_root / bundle.analysis.project_id
        if project_root.is_symlink() or project_root.is_junction():
            raise ValueError(f"unsafe analysis project directory: {project_root}")
        destination = project_root / bundle.analysis.analysis_id
        current = project_root / "current"
        if current.exists():
            existing = load_analysis_bundle(current)
            if existing.analysis.project_id != bundle.analysis.project_id:
                raise ValueError(f"current analysis project mismatch: {current}")
            if existing.analysis.analysis_id == bundle.analysis.analysis_id:
                destination = current
        if not analysis_bundle_meets_publication_policy(
            bundle.run, bundle.analysis.schema_version, effective_quality_policy.analysis_provenance
        ):
            raise ValueError(f"validated analysis is not publication eligible: {source_directory}")
        if destination.exists():
            if not _same_analysis_bundle(source_directory, destination):
                raise FileExistsError(f"analysis version has conflicting content: {destination}")
        else:
            project_root.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(dir=project_root, prefix=".stage-") as staging:
                temporary_destination = Path(staging) / "bundle"
                shutil.copytree(source_directory, temporary_destination)
                if not _same_analysis_bundle(source_directory, temporary_destination):
                    raise ValueError(f"staged analysis differs from validated input: {destination}")
                temporary_destination.rename(destination)
        promoted_count += 1

        if semantic_audit_allows_bundle(bundle):
            prune_project_analysis_directories(
                analysis_root=analysis_root,
                quality_policy=effective_quality_policy,
                project_ids={bundle.analysis.project_id},
            )
    return promoted_count


def _promote_source_baseline(
    *,
    parsed_snapshot_path: Path,
    baseline_path: Path,
) -> None:
    snapshot = ParsedSourceSnapshot.model_validate_json(
        parsed_snapshot_path.read_text(encoding="utf-8")
    )
    _write_json(baseline_path, snapshot.model_dump(mode="json"))


def _promote_raw_source(
    *,
    run_directory: Path,
    baseline_path: Path,
    expected_snapshot_id: str,
) -> Path:
    candidate = run_directory / "input" / "source-snapshots" / expected_snapshot_id
    if not candidate.is_dir():
        raise FileNotFoundError(f"raw source snapshot is missing: {candidate}")
    return promote_current_source_directory(
        source_directory=candidate,
        current_directory=baseline_path.parent / "source",
        expected_snapshot_id=expected_snapshot_id,
    )


def _promote_link_health_baseline(
    *,
    run_snapshot_path: Path,
    baseline_path: Path,
) -> None:
    snapshot = LinkHealthSnapshot.model_validate_json(run_snapshot_path.read_text(encoding="utf-8"))
    _write_json(baseline_path, snapshot.model_dump(mode="json"))


def _promote_identity_review_baseline(
    *,
    run_review_path: Path,
    baseline_path: Path,
) -> None:
    report = IdentityReviewReport.model_validate_json(run_review_path.read_text(encoding="utf-8"))
    _write_json(baseline_path, report.model_dump(mode="json"))


def _resolve_link_health_snapshot(
    *,
    parsed_snapshot_path: Path,
    run_snapshot_path: Path,
    baseline_path: Path | None,
) -> Path | None:
    candidate_path = (
        run_snapshot_path
        if run_snapshot_path.is_file()
        else baseline_path
        if baseline_path is not None and baseline_path.is_file()
        else None
    )
    if candidate_path is None:
        return None

    source_snapshot = ParsedSourceSnapshot.model_validate_json(
        parsed_snapshot_path.read_text(encoding="utf-8")
    )
    link_health_snapshot = LinkHealthSnapshot.model_validate_json(
        candidate_path.read_text(encoding="utf-8")
    )
    if not link_health_snapshot_matches_source(
        snapshot=link_health_snapshot,
        parsed_snapshot=source_snapshot,
    ):
        return None
    return candidate_path


def _resolve_identity_review(
    *,
    parsed_snapshot_path: Path,
    run_review_path: Path,
    baseline_path: Path | None,
) -> Path | None:
    candidate_path = (
        run_review_path
        if run_review_path.is_file()
        else baseline_path
        if baseline_path is not None and baseline_path.is_file()
        else None
    )
    if candidate_path is None:
        return None

    source_snapshot = ParsedSourceSnapshot.model_validate_json(
        parsed_snapshot_path.read_text(encoding="utf-8")
    )
    report = IdentityReviewReport.model_validate_json(candidate_path.read_text(encoding="utf-8"))
    if not identity_review_matches_source(
        report=report,
        parsed_snapshot=source_snapshot,
    ):
        return None
    return candidate_path


def _publish_validated_outputs(
    *,
    run_directory: Path,
    parsed_snapshot_path: Path,
    analysis_root: Path,
    serving_root: Path,
    public_data_root: Path,
    taxonomy_version: str,
    quality_policy_path: Path,
    link_health_baseline_path: Path | None,
    identity_review_baseline_path: Path | None,
    analytical_root: Path | None,
    require_quality_baselines: bool = False,
) -> PublishedOutputs:
    run_link_health_path = run_directory / "quality" / "link-health" / "snapshot.json"
    identity_review_path = run_directory / "quality" / "identity" / "review.json"
    effective_link_health_path = _resolve_link_health_snapshot(
        parsed_snapshot_path=parsed_snapshot_path,
        run_snapshot_path=run_link_health_path,
        baseline_path=link_health_baseline_path,
    )
    effective_identity_review_path = _resolve_identity_review(
        parsed_snapshot_path=parsed_snapshot_path,
        run_review_path=identity_review_path,
        baseline_path=identity_review_baseline_path,
    )
    if require_quality_baselines and effective_link_health_path is None:
        raise ValueError(
            "maintenance publication requires a link health snapshot that matches "
            "the current source baseline"
        )
    if require_quality_baselines and effective_identity_review_path is None:
        raise ValueError(
            "maintenance publication requires an identity review that matches "
            "the current source baseline"
        )
    quality_policy = load_quality_policy(quality_policy_path)
    promoted_analysis_count = _promote_validated_analyses(
        validated_root=run_directory / "validated",
        analysis_root=analysis_root,
        quality_policy=quality_policy,
    )
    serving_manifest_path = build_serving_bundle(
        parsed_snapshot_path=parsed_snapshot_path,
        analysis_root=analysis_root,
        serving_root=serving_root,
        taxonomy_version=taxonomy_version,
        quality_policy=quality_policy,
        link_health_snapshot_path=effective_link_health_path,
        identity_review_path=effective_identity_review_path,
    )
    analytical_manifest_path = build_analytical_snapshot(
        serving_manifest_path=serving_manifest_path,
        output_root=(
            analytical_root if analytical_root is not None else serving_root.parent / "analytical"
        ),
    )
    frontend_manifest_path = publish_frontend_bundle(
        serving_manifest_path=serving_manifest_path,
        public_data_root=public_data_root,
        macro_insight_root=serving_root.parent / "macro-insights",
    )
    return PublishedOutputs(
        promoted_analysis_count=promoted_analysis_count,
        serving_manifest_path=serving_manifest_path,
        analytical_manifest_path=analytical_manifest_path,
        frontend_manifest_path=frontend_manifest_path,
        effective_link_health_path=effective_link_health_path,
        effective_identity_review_path=effective_identity_review_path,
    )


def _job_directory_count(path: Path) -> int:
    return sum(entry.is_dir() for entry in path.iterdir()) if path.is_dir() else 0


def _validated_analysis_count(validated_root: Path) -> int:
    return sum(1 for _ in validated_root.glob("project-*/analysis-*/project-analysis.json"))


def _is_maintenance_run(run_directory: Path) -> bool:
    return any(
        (run_directory / summary_name).is_file()
        for summary_name in ("backfill-summary.json", "manual-review-summary.json")
    )


def promote_approved_maintenance_analyses(
    *,
    run_directory: Path,
    analysis_root: Path,
    quality_policy_path: Path = Path("config/quality/defaults.json"),
) -> Path:
    """Promote validated maintenance analyses without rebuilding derived products."""
    if not _is_maintenance_run(run_directory):
        raise ValueError("analysis promotion is limited to backfill or manual-review runs")

    summary_path = run_directory / "analysis-promotion-summary.json"
    state_path = run_directory / "run-state.json"
    run_state = DailyRunState.model_validate_json(state_path.read_text(encoding="utf-8"))
    if run_state.phase is DailyPhase.COMPLETED and summary_path.is_file():
        return summary_path
    if run_state.phase not in {DailyPhase.PARTIAL, DailyPhase.AGGREGATING}:
        raise ValueError(
            "maintenance run must be partial or aggregating before analysis promotion: "
            f"{run_state.phase.value}"
        )

    pending_count = _job_directory_count(run_directory / "jobs" / "pending")
    review_required_count = _job_directory_count(run_directory / "review-queue")
    rejected_count = _job_directory_count(run_directory / "jobs" / "failed")
    approved_count = _job_directory_count(run_directory / "jobs" / "completed")
    if review_required_count or rejected_count:
        raise ValueError("resolve review-required and rejected jobs before analysis promotion")
    if not approved_count:
        raise ValueError("analysis promotion requires at least one approved job")
    if pending_count and run_state.phase is not DailyPhase.PARTIAL:
        raise ValueError("maintenance runs with pending jobs must remain partial")
    if not pending_count and run_state.phase is DailyPhase.PARTIAL:
        raise ValueError("fully resolved maintenance runs must be aggregating before promotion")
    validated_count = _validated_analysis_count(run_directory / "validated")
    if validated_count != approved_count:
        raise ValueError(
            "approved maintenance jobs and validated analyses must match before promotion: "
            f"{approved_count} approved, {validated_count} validated"
        )

    quality_policy = load_quality_policy(quality_policy_path)
    promoted_count = _promote_validated_analyses(
        validated_root=run_directory / "validated",
        analysis_root=analysis_root,
        quality_policy=quality_policy,
    )
    if not pending_count and run_state.phase is DailyPhase.AGGREGATING:
        run_state.transition(
            DailyPhase.PUBLICATION_READY,
            "Validated maintenance analyses were promoted to the formal store.",
        )
        run_state.transition(
            DailyPhase.COMPLETED,
            "Maintenance run completed without rebuilding derived products.",
        )
        _write_json(state_path, run_state.model_dump(mode="json"))
    _write_json(
        summary_path,
        {
            "schema_version": "1.0",
            "run_id": run_directory.name,
            "promoted_at": datetime.now(timezone.utc).isoformat(),
            "approved_analysis_count": approved_count,
            "pending_analysis_count": pending_count,
            "promoted_analysis_count": promoted_count,
            "derived_products_rebuilt": False,
            "run_completed": not pending_count,
        },
    )
    return summary_path


def promote_daily_run(
    *,
    run_directory: Path,
    analysis_root: Path,
    baseline_path: Path,
    link_health_baseline_path: Path | None = None,
    identity_review_baseline_path: Path | None = None,
    quality_policy_path: Path = Path("config/quality/defaults.json"),
) -> Path:
    """Promote a resolved daily run and its source baselines without compiling views."""
    if _is_maintenance_run(run_directory):
        raise ValueError("daily promotion cannot process a backfill or manual-review run")

    summary_path = run_directory / "analysis-promotion-summary.json"
    state_path = run_directory / "run-state.json"
    run_state = DailyRunState.model_validate_json(state_path.read_text(encoding="utf-8"))
    if run_state.phase is DailyPhase.COMPLETED and summary_path.is_file():
        return summary_path
    if run_state.phase is not DailyPhase.AGGREGATING:
        raise ValueError(
            "run must resolve pending, rejected, and review-required jobs before promotion: "
            f"{run_state.phase.value}"
        )

    quality_policy = load_quality_policy(quality_policy_path)
    promoted_count = _promote_validated_analyses(
        validated_root=run_directory / "validated",
        analysis_root=analysis_root,
        quality_policy=quality_policy,
    )
    parsed_snapshot_path = run_directory / "parsed" / "source-snapshot.json"
    parsed_snapshot = ParsedSourceSnapshot.model_validate_json(
        parsed_snapshot_path.read_text(encoding="utf-8")
    )
    _promote_raw_source(
        run_directory=run_directory,
        baseline_path=baseline_path,
        expected_snapshot_id=parsed_snapshot.source_snapshot_id,
    )
    _promote_source_baseline(parsed_snapshot_path=parsed_snapshot_path, baseline_path=baseline_path)
    run_link_health_path = run_directory / "quality" / "link-health" / "snapshot.json"
    if link_health_baseline_path is not None and run_link_health_path.is_file():
        _promote_link_health_baseline(
            run_snapshot_path=run_link_health_path,
            baseline_path=link_health_baseline_path,
        )
    identity_review_path = run_directory / "quality" / "identity" / "review.json"
    if identity_review_baseline_path is not None and identity_review_path.is_file():
        _promote_identity_review_baseline(
            run_review_path=identity_review_path,
            baseline_path=identity_review_baseline_path,
        )

    run_state.transition(
        DailyPhase.PUBLICATION_READY,
        "Validated analyses and source baselines were promoted.",
    )
    run_state.transition(
        DailyPhase.COMPLETED,
        "Daily run completed without rebuilding derived products.",
    )
    _write_json(state_path, run_state.model_dump(mode="json"))
    _write_json(
        summary_path,
        {
            "schema_version": "1.0",
            "run_id": run_directory.name,
            "promoted_at": datetime.now(timezone.utc).isoformat(),
            "promoted_analysis_count": promoted_count,
            "baseline_path": baseline_path.as_posix(),
            "source_baseline_advanced": True,
            "derived_products_rebuilt": False,
            "run_completed": True,
        },
    )
    return summary_path


def publish_approved_maintenance_analyses(
    *,
    run_directory: Path,
    baseline_path: Path,
    analysis_root: Path,
    serving_root: Path,
    public_data_root: Path,
    taxonomy_version: str,
    quality_policy_path: Path,
    link_health_baseline_path: Path | None = None,
    identity_review_baseline_path: Path | None = None,
    analytical_root: Path | None = None,
) -> Path:
    """Publish approved maintenance results without advancing the source baseline."""
    if not _is_maintenance_run(run_directory):
        raise ValueError("maintenance publication is limited to backfill or manual-review runs")

    state_path = run_directory / "run-state.json"
    run_state = DailyRunState.model_validate_json(state_path.read_text(encoding="utf-8"))
    if run_state.phase not in {
        DailyPhase.PARTIAL,
        DailyPhase.AGGREGATING,
        DailyPhase.COMPLETED,
    }:
        raise ValueError(
            "maintenance run must be partial, aggregating, or completed before publication: "
            f"{run_state.phase.value}"
        )

    pending_count = _job_directory_count(run_directory / "jobs" / "pending")
    review_required_count = _job_directory_count(run_directory / "review-queue")
    rejected_count = _job_directory_count(run_directory / "jobs" / "failed")
    approved_count = _job_directory_count(run_directory / "jobs" / "completed")
    if review_required_count or rejected_count:
        raise ValueError("resolve review-required and rejected jobs before maintenance publication")
    if not approved_count:
        raise ValueError("maintenance publication requires at least one approved job")
    if pending_count and run_state.phase is not DailyPhase.PARTIAL:
        raise ValueError("maintenance runs with pending jobs must remain partial")
    if not pending_count and run_state.phase is DailyPhase.PARTIAL:
        raise ValueError("fully resolved maintenance runs must be aggregating before publication")
    validated_count = _validated_analysis_count(run_directory / "validated")
    if validated_count != approved_count:
        raise ValueError(
            "approved maintenance jobs and validated analyses must match before publication: "
            f"{approved_count} approved, {validated_count} validated"
        )

    outputs = _publish_validated_outputs(
        run_directory=run_directory,
        parsed_snapshot_path=baseline_path,
        analysis_root=analysis_root,
        serving_root=serving_root,
        public_data_root=public_data_root,
        taxonomy_version=taxonomy_version,
        quality_policy_path=quality_policy_path,
        link_health_baseline_path=link_health_baseline_path,
        identity_review_baseline_path=identity_review_baseline_path,
        analytical_root=analytical_root,
        require_quality_baselines=True,
    )
    is_partial_publication = bool(pending_count)
    summary_path = run_directory / (
        "partial-publication-summary.json"
        if is_partial_publication
        else "maintenance-publication-summary.json"
    )
    if not is_partial_publication and run_state.phase is DailyPhase.AGGREGATING:
        run_state.transition(
            DailyPhase.PUBLICATION_READY,
            "Approved maintenance analyses were published against the current source baseline.",
        )
        run_state.transition(
            DailyPhase.COMPLETED,
            "Maintenance run completed without advancing the source baseline.",
        )
        _write_json(state_path, run_state.model_dump(mode="json"))
    _write_json(
        summary_path,
        {
            "schema_version": "1.0",
            "run_id": run_directory.name,
            "published_at": datetime.now(timezone.utc).isoformat(),
            "approved_analysis_count": approved_count,
            "pending_analysis_count": pending_count,
            "promoted_analysis_count": outputs.promoted_analysis_count,
            "serving_manifest_path": outputs.serving_manifest_path.as_posix(),
            "analytical_manifest_path": outputs.analytical_manifest_path.as_posix(),
            "frontend_manifest_path": outputs.frontend_manifest_path.as_posix(),
            "baseline_path": baseline_path.as_posix(),
            "source_baseline_advanced": False,
            "run_completed": not is_partial_publication,
        },
    )
    return summary_path


def publish_daily_run(
    *,
    run_directory: Path,
    analysis_root: Path,
    serving_root: Path,
    public_data_root: Path,
    baseline_path: Path,
    taxonomy_version: str,
    quality_policy_path: Path,
    link_health_baseline_path: Path | None = None,
    identity_review_baseline_path: Path | None = None,
    analytical_root: Path | None = None,
) -> Path:
    """Promote one validated run and atomically advance all public pointers."""
    if _is_maintenance_run(run_directory):
        raise ValueError(
            "daily publication cannot publish a backfill or manual-review run; "
            "use maintenance publication to preserve the source baseline"
        )

    summary_path = run_directory / "publication-summary.json"
    state_path = run_directory / "run-state.json"
    run_state = DailyRunState.model_validate_json(state_path.read_text(encoding="utf-8"))
    if run_state.phase is DailyPhase.COMPLETED and summary_path.is_file():
        return summary_path
    if run_state.phase is not DailyPhase.AGGREGATING:
        raise ValueError(
            "run must resolve pending, rejected, and review-required jobs before publication: "
            f"{run_state.phase.value}"
        )

    parsed_snapshot_path = run_directory / "parsed" / "source-snapshot.json"
    run_link_health_path = run_directory / "quality" / "link-health" / "snapshot.json"
    identity_review_path = run_directory / "quality" / "identity" / "review.json"
    outputs = _publish_validated_outputs(
        run_directory=run_directory,
        parsed_snapshot_path=parsed_snapshot_path,
        analysis_root=analysis_root,
        serving_root=serving_root,
        public_data_root=public_data_root,
        taxonomy_version=taxonomy_version,
        quality_policy_path=quality_policy_path,
        link_health_baseline_path=link_health_baseline_path,
        identity_review_baseline_path=identity_review_baseline_path,
        analytical_root=analytical_root,
    )
    _promote_source_baseline(
        parsed_snapshot_path=parsed_snapshot_path,
        baseline_path=baseline_path,
    )
    if link_health_baseline_path is not None and run_link_health_path.is_file():
        _promote_link_health_baseline(
            run_snapshot_path=run_link_health_path,
            baseline_path=link_health_baseline_path,
        )
    if identity_review_baseline_path is not None and identity_review_path.is_file():
        _promote_identity_review_baseline(
            run_review_path=identity_review_path,
            baseline_path=identity_review_baseline_path,
        )

    run_state = DailyRunState.model_validate_json(state_path.read_text(encoding="utf-8"))
    run_state.transition(
        DailyPhase.PUBLICATION_READY,
        "Checksummed analytical, serving, and browser payloads were published.",
    )
    run_state.transition(
        DailyPhase.COMPLETED,
        "Source baseline advanced after successful publication.",
    )
    _write_json(state_path, run_state.model_dump(mode="json"))
    summary = {
        "schema_version": "1.0",
        "run_id": run_directory.name,
        "published_at": datetime.now(timezone.utc).isoformat(),
        "promoted_analysis_count": outputs.promoted_analysis_count,
        "serving_manifest_path": outputs.serving_manifest_path.as_posix(),
        "analytical_manifest_path": outputs.analytical_manifest_path.as_posix(),
        "frontend_manifest_path": outputs.frontend_manifest_path.as_posix(),
        "baseline_path": baseline_path.as_posix(),
        "link_health_baseline_path": (
            link_health_baseline_path.as_posix()
            if outputs.effective_link_health_path is not None
            and link_health_baseline_path is not None
            else None
        ),
        "identity_review_baseline_path": (
            identity_review_baseline_path.as_posix()
            if outputs.effective_identity_review_path is not None
            and identity_review_baseline_path is not None
            else None
        ),
    }
    _write_json(summary_path, summary)
    return summary_path

from __future__ import annotations

import json
import os
import shutil
import tempfile
from datetime import date, datetime, timezone
from enum import Enum
from pathlib import Path

from pydantic import Field

from cid_insights.analysis_catalog import (
    load_content_quality_refresh_baseline_directories,
    load_latest_eligible_analysis_directories,
    load_latest_eligible_analysis_directory_for_project,
    load_latest_reusable_analysis_directories,
)
from cid_insights.analysis_jobs import (
    PROJECT_INSIGHT_PROMPT_VERSION,
    analysis_input_fingerprint,
    create_analysis_job_for_record,
    create_analysis_jobs,
    source_record_input,
)
from cid_insights.analysis_provenance import analysis_bundle_meets_publication_policy
from cid_insights.changes import detect_project_changes
from cid_insights.contracts.analysis import AnalysisBundle
from cid_insights.contracts.base import ContractModel
from cid_insights.contracts.files import analysis_bundle_relative_paths, load_analysis_bundle
from cid_insights.contracts.review import ReviewDisposition
from cid_insights.contracts.source import (
    IssueSeverity,
    ParsedSourceSnapshot,
    PreparedRunSummary,
    SourceManifest,
    SourceRecord,
    UpstreamSnapshot,
)
from cid_insights.identity_review import (
    apply_project_identity_policy,
    build_identity_review_report,
    load_project_identity_policy,
)
from cid_insights.link_health import (
    LinkProbe,
    build_link_health_snapshot,
    link_health_project_changes,
    load_link_health_policy,
    load_link_health_snapshot,
    probe_project_url,
)
from cid_insights.project_classifications import current_classifications, load_classifications
from cid_insights.quality import load_quality_policy, load_taxonomy, review_analysis_bundle
from cid_insights.source_markdown import parse_upstream_snapshot
from cid_insights.source_records import representative_source_record
from cid_insights.source_storage import (
    promote_current_source_directory,
    validate_current_source_directory,
)
from cid_insights.upstream import capture_upstream_snapshot, load_source_manifest
from cid_insights.workflows.backfill_selection import (
    BackfillCandidate,
    BackfillSelectionStrategy,
    select_backfill_candidates,
)
from cid_insights.workflows.coverage import (
    active_queued_project_ids,
    current_analysis_project_ids,
)


class DailyPhase(str, Enum):
    CREATED = "created"
    PREPARED = "prepared"
    RESEARCHING = "researching"
    VALIDATING = "validating"
    REVIEW_PENDING = "review_pending"
    AGGREGATING = "aggregating"
    PUBLICATION_READY = "publication_ready"
    COMPLETED = "completed"
    PARTIAL = "partial"
    FAILED = "failed"


DAILY_PHASE_TRANSITIONS: dict[DailyPhase, set[DailyPhase]] = {
    DailyPhase.CREATED: {DailyPhase.PREPARED, DailyPhase.FAILED},
    DailyPhase.PREPARED: {DailyPhase.RESEARCHING, DailyPhase.FAILED},
    DailyPhase.RESEARCHING: {
        DailyPhase.VALIDATING,
        DailyPhase.PARTIAL,
        DailyPhase.FAILED,
    },
    DailyPhase.VALIDATING: {
        DailyPhase.REVIEW_PENDING,
        DailyPhase.AGGREGATING,
        DailyPhase.PARTIAL,
        DailyPhase.FAILED,
    },
    DailyPhase.REVIEW_PENDING: {DailyPhase.AGGREGATING, DailyPhase.PARTIAL},
    DailyPhase.AGGREGATING: {
        DailyPhase.PUBLICATION_READY,
        DailyPhase.PARTIAL,
        DailyPhase.FAILED,
    },
    DailyPhase.PUBLICATION_READY: {DailyPhase.COMPLETED, DailyPhase.FAILED},
    DailyPhase.PARTIAL: {
        DailyPhase.RESEARCHING,
        DailyPhase.VALIDATING,
        DailyPhase.AGGREGATING,
    },
    DailyPhase.FAILED: {DailyPhase.PREPARED},
    DailyPhase.COMPLETED: set(),
}


class DailyPhaseEvent(ContractModel):
    phase: DailyPhase
    at: datetime
    summary: str


class DailyRunState(ContractModel):
    schema_version: str = "1.0"
    run_id: str
    phase: DailyPhase = DailyPhase.CREATED
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    events: list[DailyPhaseEvent] = Field(default_factory=list)
    job_counts: dict[str, int] = Field(default_factory=dict)

    def transition(self, next_phase: DailyPhase, summary: str) -> None:
        if next_phase not in DAILY_PHASE_TRANSITIONS[self.phase]:
            raise ValueError(f"invalid daily transition: {self.phase} -> {next_phase}")
        self.phase = next_phase
        self.events.append(
            DailyPhaseEvent(phase=next_phase, at=datetime.now(timezone.utc), summary=summary)
        )


class BackfillRunSummary(ContractModel):
    schema_version: str = "1.4"
    run_id: str
    source_snapshot_id: str
    source_revision: str
    collected_from: date | None = None
    collected_through: date | None = None
    selection_strategy: BackfillSelectionStrategy
    requested_limit: int = Field(ge=1)
    candidate_project_count: int = Field(ge=0)
    selected_project_count: int = Field(ge=0)
    selected_developer_count: int = Field(ge=0)
    remaining_unanalyzed_count: int = Field(ge=0)
    total_unanalyzed_count: int = Field(ge=0)
    skipped_outside_window_count: int = Field(ge=0)
    skipped_queued_count: int = Field(ge=0)
    analysis_job_count: int = Field(ge=0)
    perspective_upgrade_job_count: int = Field(default=0, ge=0)
    full_research_job_count: int = Field(default=0, ge=0)
    parsed_snapshot_path: str
    triggered_via: str = "legacy_unknown"


class ManualReviewRunSummary(ContractModel):
    schema_version: str = "1.1"
    run_id: str
    source_snapshot_id: str
    source_revision: str
    requested_project_ids: list[str] = Field(min_length=1)
    selected_project_count: int = Field(ge=0)
    skipped_analyzed_project_ids: list[str] = Field(default_factory=list)
    analysis_job_count: int = Field(ge=0)
    parsed_snapshot_path: str
    triggered_via: str = "pipeline_cli"


def create_daily_run_workspace(runs_root: Path, run_id: str) -> Path:
    run_directory = runs_root / run_id
    for relative_directory in (
        "input/source-snapshots",
        "parsed",
        "change-events",
        "jobs/pending",
        "jobs/completed",
        "jobs/failed",
        "quality",
        "quality/identity",
        "quality/link-health",
        "review-queue",
        "validated",
        "metrics",
        "serving",
        "logs",
    ):
        (run_directory / relative_directory).mkdir(parents=True, exist_ok=True)

    initial_state = DailyRunState(run_id=run_id)
    state_path = run_directory / "run-state.json"
    if state_path.exists():
        existing_state = DailyRunState.model_validate_json(state_path.read_text(encoding="utf-8"))
        if existing_state.run_id != run_id:
            raise ValueError(f"run state does not match requested run_id: {run_id}")
        return run_directory
    state_path.write_text(
        json.dumps(initial_state.model_dump(mode="json"), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return run_directory


def _write_contract(path: Path, contract: ContractModel) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(contract.model_dump(mode="json"), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def _stage_current_parsed_snapshot(*, source_path: Path, destination_path: Path) -> None:
    """Freeze the current catalog without serializing another full copy when possible."""
    destination_path.parent.mkdir(parents=True, exist_ok=True)
    if destination_path.exists():
        destination_path.unlink()
    try:
        os.link(source_path, destination_path)
    except OSError:
        shutil.copy2(source_path, destination_path)


def _load_baseline(
    path: Path | None,
    *,
    identity_policy_path: Path | None = None,
) -> ParsedSourceSnapshot | None:
    if path is None:
        return None
    snapshot = ParsedSourceSnapshot.model_validate_json(path.read_text(encoding="utf-8"))
    if identity_policy_path is None:
        return snapshot
    return apply_project_identity_policy(
        snapshot,
        load_project_identity_policy(identity_policy_path),
    )


def _source_parse_error_keys(
    snapshot: ParsedSourceSnapshot,
) -> set[tuple[str, str, str, str]]:
    # Line numbers are intentionally excluded: inserting unrelated source lines
    # must not turn an unchanged parser error into a false new/resolved pair.
    return {
        (
            issue.source_id,
            issue.source_path,
            issue.code,
            issue.raw_markdown.strip(),
        )
        for issue in snapshot.issues
        if issue.severity is IssueSeverity.ERROR
    }


def bootstrap_source_baseline(
    *,
    baseline_path: Path,
    source_manifest_path: Path,
    identity_policy_path: Path = Path("config/identity/project-decisions.json"),
    repository_url: str | None = None,
    local_repository: Path | None = None,
    force: bool = False,
) -> Path:
    """Initialize incremental state without creating a full-history Agent backlog."""
    if baseline_path.is_file() and not force:
        ParsedSourceSnapshot.model_validate_json(baseline_path.read_text(encoding="utf-8"))
        return baseline_path
    if baseline_path.exists() and not baseline_path.is_file():
        raise ValueError(f"baseline path is not a file: {baseline_path}")

    source_manifest = load_source_manifest(source_manifest_path)
    with tempfile.TemporaryDirectory(prefix="cid-insights-baseline-") as temporary_root:
        snapshots_root = Path(temporary_root) / "source-snapshots"
        source_snapshot = capture_upstream_snapshot(
            manifest=source_manifest,
            snapshots_root=snapshots_root,
            repository_url=repository_url,
            local_repository=local_repository,
        )
        raw_snapshot = parse_upstream_snapshot(
            snapshot=source_snapshot,
            snapshots_root=snapshots_root,
        )
        parsed_snapshot = apply_project_identity_policy(
            raw_snapshot,
            load_project_identity_policy(identity_policy_path),
        )
        promote_current_source_directory(
            source_directory=snapshots_root / source_snapshot.snapshot_id,
            current_directory=baseline_path.parent / "source",
            expected_snapshot_id=source_snapshot.snapshot_id,
        )

    baseline_path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = baseline_path.with_name(f".{baseline_path.name}.tmp")
    _write_contract(temporary_path, parsed_snapshot)
    temporary_path.replace(baseline_path)
    return baseline_path


def _backfill_candidate(records: list[SourceRecord]) -> BackfillCandidate:
    collected_dates = [record.collected_on for record in records if record.collected_on is not None]
    return BackfillCandidate(
        record=representative_source_record(records),
        first_collected_on=min(collected_dates, default=None),
    )


def _stage_prior_analysis(job_directory: Path, prior_directory: Path) -> None:
    destination = job_directory / "input" / "prior-analysis"
    for relative_path in analysis_bundle_relative_paths(prior_directory):
        source_path = prior_directory / relative_path
        destination_path = destination / relative_path
        destination_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source_path, destination_path)

    output_directory = job_directory / "output"
    seed_paths = {
        Path("project-analysis.json"),
        Path("project-brief.md"),
        Path("evidence.json"),
        Path("source-snapshots.json"),
    }
    for relative_path in analysis_bundle_relative_paths(prior_directory):
        if relative_path not in seed_paths and relative_path.parts[:1] != ("source-snapshots",):
            continue
        source_path = prior_directory / relative_path
        destination_path = output_directory / relative_path
        destination_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source_path, destination_path)


def _current_reusable_analysis_directories(
    *,
    records_by_project: dict[str, list[SourceRecord]],
    analysis_root: Path,
    quality_policy_path: Path,
) -> dict[str, tuple[AnalysisBundle, Path]]:
    reusable_analyses = load_latest_reusable_analysis_directories(
        analysis_root,
        load_quality_policy(quality_policy_path),
    )
    return {
        project_id: reusable_analysis
        for project_id, reusable_analysis in reusable_analyses.items()
        if project_id in records_by_project
        and reusable_analysis[0].run.source_fingerprint
        == analysis_input_fingerprint(
            source_record_input(representative_source_record(records_by_project[project_id]))
        )
    }


def prepare_backfill_run(
    *,
    runs_root: Path,
    run_id: str,
    baseline_path: Path,
    analysis_root: Path,
    quality_policy_path: Path,
    taxonomy_version: str,
    limit: int,
    collected_from: date | None = None,
    collected_through: date | None = None,
    selection_strategy: BackfillSelectionStrategy = "recent_first",
    triggered_via: str = "pipeline_cli",
) -> Path:
    """Create a bounded queue for unanalyzed projects, optionally within a date window."""
    if limit < 1:
        raise ValueError("backfill limit must be at least 1")
    if selection_strategy not in {"recent_first", "stable_sample", "trend_balanced"}:
        raise ValueError(f"unsupported backfill selection strategy: {selection_strategy}")
    if (
        collected_from is not None
        and collected_through is not None
        and collected_from > collected_through
    ):
        raise ValueError("collected_from must not be later than collected_through")
    run_directory = create_daily_run_workspace(runs_root, run_id)
    summary_path = run_directory / "backfill-summary.json"
    if summary_path.is_file():
        existing_summary = BackfillRunSummary.model_validate_json(
            summary_path.read_text(encoding="utf-8")
        )
        if (
            existing_summary.collected_from != collected_from
            or existing_summary.collected_through != collected_through
            or existing_summary.selection_strategy != selection_strategy
            or existing_summary.requested_limit != limit
            or (
                existing_summary.schema_version in {"1.3", "1.4"}
                and existing_summary.triggered_via != triggered_via
            )
        ):
            raise ValueError("backfill run already exists with a different selection request")
        return summary_path

    baseline = _load_baseline(baseline_path)
    if baseline is None:
        raise ValueError("backfill requires an initialized source baseline")
    quality_policy = load_quality_policy(quality_policy_path)
    analyzed_project_ids = current_analysis_project_ids(
        baseline,
        analysis_root=analysis_root,
        quality_policy_path=quality_policy_path,
    )
    queued_project_ids = active_queued_project_ids(
        runs_root,
        current_run_id=run_id,
    )
    records_by_project: dict[str, list[SourceRecord]] = {}
    for record in baseline.records:
        records_by_project.setdefault(record.project_id, []).append(record)
    current_reusable_analyses = _current_reusable_analysis_directories(
        records_by_project=records_by_project,
        analysis_root=analysis_root,
        quality_policy_path=quality_policy_path,
    )
    all_projects = [
        _backfill_candidate(project_records) for project_records in records_by_project.values()
    ]
    classified = current_classifications(runs_root.parent, baseline, taxonomy_version)
    candidates = [
        candidate
        for candidate in all_projects
        if candidate.record.project_id not in analyzed_project_ids
        and candidate.record.project_id not in classified
    ]
    window_candidates = [
        candidate
        for candidate in candidates
        if (collected_from is None or candidate.first_collected_on is not None)
        and (collected_from is None or candidate.first_collected_on >= collected_from)
        and (collected_through is None or candidate.first_collected_on is not None)
        and (collected_through is None or candidate.first_collected_on <= collected_through)
    ]
    eligible_candidates = [
        candidate
        for candidate in window_candidates
        if candidate.record.project_id not in queued_project_ids
    ]
    upgrade_candidates = [
        candidate
        for candidate in eligible_candidates
        if candidate.record.project_id in current_reusable_analyses
    ]
    full_research_candidates = [
        candidate
        for candidate in eligible_candidates
        if candidate.record.project_id not in current_reusable_analyses
    ]
    selected_upgrade_candidates = select_backfill_candidates(
        eligible_candidates=upgrade_candidates,
        all_projects=all_projects,
        analyzed_project_ids=analyzed_project_ids,
        queued_project_ids=queued_project_ids,
        selection_strategy=selection_strategy,
        guardrails=quality_policy.trend_guardrails,
        limit=limit,
    )
    selected_upgrade_ids = {
        candidate.record.project_id for candidate in selected_upgrade_candidates
    }
    remaining_limit = limit - len(selected_upgrade_candidates)
    selected_full_research_candidates = select_backfill_candidates(
        eligible_candidates=full_research_candidates,
        all_projects=all_projects,
        analyzed_project_ids=analyzed_project_ids,
        queued_project_ids=queued_project_ids | selected_upgrade_ids,
        selection_strategy=selection_strategy,
        guardrails=quality_policy.trend_guardrails,
        limit=remaining_limit,
    )
    selected_candidates = [
        *selected_upgrade_candidates,
        *selected_full_research_candidates,
    ]
    selected_records = [candidate.record for candidate in selected_candidates]
    jobs = [
        create_analysis_job_for_record(
            run_id=run_id,
            run_directory=run_directory,
            taxonomy_version=taxonomy_version,
            record=record,
            reason="historical_backfill",
            trigger_mode="incremental_queue",
            triggered_via=triggered_via,
            prior_analysis=current_reusable_analyses.get(record.project_id),
        )
        for record in selected_records
    ]
    parsed_snapshot_path = run_directory / "parsed" / "source-snapshot.json"
    _stage_current_parsed_snapshot(
        source_path=baseline_path,
        destination_path=parsed_snapshot_path,
    )
    for job in jobs:
        job_directory = run_directory / "jobs" / "pending" / job.job_id
        _write_contract(job_directory / "analysis-job.json", job)
        if job.prior_analysis is not None:
            _stage_prior_analysis(
                job_directory,
                current_reusable_analyses[job.project_id][1],
            )
        (job_directory / "output").mkdir(parents=True, exist_ok=True)

    summary = BackfillRunSummary(
        run_id=run_id,
        source_snapshot_id=baseline.source_snapshot_id,
        source_revision=baseline.source_revision,
        collected_from=collected_from,
        collected_through=collected_through,
        selection_strategy=selection_strategy,
        requested_limit=limit,
        candidate_project_count=len(window_candidates),
        selected_project_count=len(selected_records),
        selected_developer_count=len(
            {record.developer_id or record.project_id for record in selected_records}
        ),
        remaining_unanalyzed_count=max(0, len(window_candidates) - len(selected_records)),
        total_unanalyzed_count=len(candidates),
        skipped_outside_window_count=len(candidates) - len(window_candidates),
        skipped_queued_count=len(window_candidates) - len(eligible_candidates),
        analysis_job_count=len(jobs),
        perspective_upgrade_job_count=len(selected_upgrade_candidates),
        full_research_job_count=len(selected_full_research_candidates),
        parsed_snapshot_path=parsed_snapshot_path.as_posix(),
        triggered_via=triggered_via,
    )
    _write_contract(summary_path, summary)
    state_path = run_directory / "run-state.json"
    run_state = DailyRunState.model_validate_json(state_path.read_text(encoding="utf-8"))
    run_state.transition(
        DailyPhase.PREPARED,
        (
            f"Queued {len(jobs)} bounded historical analyses; "
            f"{summary.remaining_unanalyzed_count} remain unqueued."
        ),
    )
    run_state.job_counts["pending"] = len(jobs)
    _write_contract(state_path, run_state)
    return summary_path


def prepare_manual_review_run(
    *,
    runs_root: Path,
    run_id: str,
    baseline_path: Path,
    taxonomy_version: str,
    project_ids: list[str],
    analysis_root: Path = Path("data/analysis-artifacts"),
    quality_policy_path: Path = Path("config/quality/defaults.json"),
    triggered_via: str = "pipeline_cli",
) -> Path:
    """Create a duplicate-safe queue for projects explicitly selected by the owner."""
    requested_project_ids = sorted(set(project_ids))
    if not requested_project_ids:
        raise ValueError("manual review requires at least one project id")
    if set(requested_project_ids).intersection(load_classifications(runs_root.parent)):
        raise ValueError("Classification-only projects cannot enter full research")

    run_directory = create_daily_run_workspace(runs_root, run_id)
    summary_path = run_directory / "manual-review-summary.json"
    if summary_path.is_file():
        existing_summary = ManualReviewRunSummary.model_validate_json(
            summary_path.read_text(encoding="utf-8")
        )
        if existing_summary.requested_project_ids != requested_project_ids:
            raise ValueError("manual review run already exists for different projects")
        if existing_summary.triggered_via != triggered_via:
            raise ValueError("manual review run already exists with a different trigger")
        return summary_path

    baseline = _load_baseline(baseline_path)
    if baseline is None:
        raise ValueError("manual review requires an initialized source baseline")
    records_by_project: dict[str, list[SourceRecord]] = {}
    for record in baseline.records:
        records_by_project.setdefault(record.project_id, []).append(record)
    current_reusable_analyses = _current_reusable_analysis_directories(
        records_by_project=records_by_project,
        analysis_root=analysis_root,
        quality_policy_path=quality_policy_path,
    )
    missing_project_ids = [
        project_id for project_id in requested_project_ids if project_id not in records_by_project
    ]
    if missing_project_ids:
        raise ValueError(
            "manual review projects are absent from the source baseline: "
            + ", ".join(missing_project_ids)
        )
    queued_project_ids = active_queued_project_ids(
        runs_root,
        current_run_id=run_id,
    )
    conflicting_project_ids = sorted(set(requested_project_ids) & queued_project_ids)
    if conflicting_project_ids:
        raise ValueError(
            "manual review projects are already queued in another active run: "
            + ", ".join(conflicting_project_ids)
        )
    analyzed_project_ids = current_analysis_project_ids(
        baseline,
        analysis_root=analysis_root,
        quality_policy_path=quality_policy_path,
    )
    skipped_analyzed_project_ids = sorted(set(requested_project_ids) & analyzed_project_ids)
    selectable_project_ids = [
        project_id for project_id in requested_project_ids if project_id not in analyzed_project_ids
    ]

    selected_records = [
        representative_source_record(records_by_project[project_id])
        for project_id in selectable_project_ids
    ]
    jobs = [
        create_analysis_job_for_record(
            run_id=run_id,
            run_directory=run_directory,
            taxonomy_version=taxonomy_version,
            record=record,
            reason="manual_review",
            trigger_mode="specified_projects",
            triggered_via=triggered_via,
            prior_analysis=current_reusable_analyses.get(record.project_id),
        )
        for record in selected_records
    ]
    parsed_snapshot_path = run_directory / "parsed" / "source-snapshot.json"
    _stage_current_parsed_snapshot(
        source_path=baseline_path,
        destination_path=parsed_snapshot_path,
    )
    for job in jobs:
        job_directory = run_directory / "jobs" / "pending" / job.job_id
        _write_contract(job_directory / "analysis-job.json", job)
        if job.prior_analysis is not None:
            _stage_prior_analysis(
                job_directory,
                current_reusable_analyses[job.project_id][1],
            )
        (job_directory / "output").mkdir(parents=True, exist_ok=True)

    summary = ManualReviewRunSummary(
        run_id=run_id,
        source_snapshot_id=baseline.source_snapshot_id,
        source_revision=baseline.source_revision,
        requested_project_ids=requested_project_ids,
        selected_project_count=len(selected_records),
        skipped_analyzed_project_ids=skipped_analyzed_project_ids,
        analysis_job_count=len(jobs),
        parsed_snapshot_path=parsed_snapshot_path.as_posix(),
        triggered_via=triggered_via,
    )
    _write_contract(summary_path, summary)
    state_path = run_directory / "run-state.json"
    run_state = DailyRunState.model_validate_json(state_path.read_text(encoding="utf-8"))
    run_state.transition(
        DailyPhase.PREPARED,
        (
            f"Queued {len(jobs)} owner-selected analyses and skipped "
            f"{len(skipped_analyzed_project_ids)} current analyses."
        ),
    )
    run_state.job_counts["pending"] = len(jobs)
    _write_contract(state_path, run_state)
    return summary_path


def prepare_content_quality_refresh_run(
    *,
    runs_root: Path,
    run_id: str,
    baseline_path: Path,
    taxonomy_version: str,
    project_id: str,
    analysis_root: Path = Path("data/analysis-artifacts"),
    quality_policy_path: Path = Path("config/quality/defaults.json"),
    triggered_via: str = "pipeline_cli",
    refresh_baseline_directory: Path | None = None,
) -> Path:
    """Create one immutable refresh Job seeded by the stable pre-refresh Analysis."""
    run_directory = create_daily_run_workspace(runs_root, run_id)
    summary_path = run_directory / "manual-review-summary.json"
    if summary_path.is_file():
        existing_summary = ManualReviewRunSummary.model_validate_json(
            summary_path.read_text(encoding="utf-8")
        )
        if existing_summary.requested_project_ids != [project_id]:
            raise ValueError("content refresh run already exists for a different project")
        return summary_path

    baseline = _load_baseline(baseline_path)
    if baseline is None:
        raise ValueError("content quality refresh requires an initialized source baseline")
    records_by_project: dict[str, list[SourceRecord]] = {}
    for record in baseline.records:
        records_by_project.setdefault(record.project_id, []).append(record)
    if project_id not in records_by_project:
        raise ValueError(
            f"content refresh project is absent from the source baseline: {project_id}"
        )

    queued_project_ids = active_queued_project_ids(runs_root, current_run_id=run_id)
    if project_id in queued_project_ids:
        raise ValueError(f"content refresh project is already queued: {project_id}")

    quality_policy = load_quality_policy(quality_policy_path)
    if refresh_baseline_directory is None:
        current = load_latest_eligible_analysis_directories(analysis_root, quality_policy).get(
            project_id
        )
        refresh_baseline = load_content_quality_refresh_baseline_directories(
            analysis_root,
            quality_policy,
        ).get(project_id)
    else:
        analysis_root_resolved = analysis_root.resolve()
        baseline_directory = refresh_baseline_directory.resolve()
        try:
            baseline_directory.relative_to(analysis_root_resolved)
        except ValueError as error:
            raise ValueError(
                "content refresh baseline must be inside the formal analysis root"
            ) from error
        baseline_bundle = load_analysis_bundle(baseline_directory)
        if baseline_bundle.analysis.project_id != project_id:
            raise ValueError("content refresh baseline belongs to a different project")
        if not analysis_bundle_meets_publication_policy(
            baseline_bundle.run,
            baseline_bundle.analysis.schema_version,
            quality_policy.analysis_provenance,
        ):
            raise ValueError("content refresh baseline is not publication eligible")
        refresh_baseline = (baseline_bundle, baseline_directory)
        current = load_latest_eligible_analysis_directory_for_project(
            analysis_root,
            quality_policy,
            project_id,
        )
    if current is None:
        raise ValueError(
            "content refresh requires an eligible prior Analysis; "
            f"run normal research first: {project_id}"
        )
    if refresh_baseline is None:
        raise ValueError(
            "content refresh requires an eligible current Analysis baseline; "
            f"run normal research first: {project_id}"
        )
    current_bundle, _current_directory = current
    baseline_bundle, baseline_directory = refresh_baseline
    record = representative_source_record(records_by_project[project_id])
    current_fingerprint = analysis_input_fingerprint(source_record_input(record))
    if current_bundle.run.source_fingerprint != current_fingerprint:
        raise ValueError(
            "content refresh prior Analysis is stale; "
            f"process the source change first: {project_id}"
        )
    if baseline_bundle.run.source_fingerprint != current_fingerprint:
        raise ValueError(
            "content refresh current Analysis baseline is stale; "
            f"process the source change first: {project_id}"
        )

    taxonomy = load_taxonomy(
        quality_policy_path.parent.parent / "taxonomy" / f"{taxonomy_version}.json"
    )
    already_current = (
        current_bundle.run.prompt_version == PROJECT_INSIGHT_PROMPT_VERSION
        and current_bundle.job is not None
        and review_analysis_bundle(
            job=current_bundle.job,
            bundle=current_bundle,
            policy=quality_policy,
            taxonomy=taxonomy,
            enforce_current_refresh_contract=True,
        ).disposition
        is ReviewDisposition.APPROVED
    )
    jobs = []
    if not already_current:
        jobs.append(
            create_analysis_job_for_record(
                run_id=run_id,
                run_directory=run_directory,
                taxonomy_version=taxonomy_version,
                record=record,
                reason="content_quality_refresh",
                trigger_mode="content_quality_refresh",
                triggered_via=triggered_via,
                prior_analysis=refresh_baseline,
                analysis_mode="content_quality_refresh",
            )
        )

    parsed_snapshot_path = run_directory / "parsed" / "source-snapshot.json"
    _stage_current_parsed_snapshot(
        source_path=baseline_path,
        destination_path=parsed_snapshot_path,
    )
    for job in jobs:
        job_directory = run_directory / "jobs" / "pending" / job.job_id
        _write_contract(job_directory / "analysis-job.json", job)
        _stage_prior_analysis(job_directory, baseline_directory)
        anchor_template = {
            "schema_version": "1.0",
            "job_id": job.job_id,
            "instructions": (
                "Copy every anchor_id into content-quality-self-review.json. Every resolution "
                "is intentionally unresolved: read the exact prior value and its Evidence, then "
                "choose preserved with truthful new_paths or removed with a supported reason."
            ),
            "prior_anchor_resolutions": [
                {
                    "anchor_id": anchor.anchor_id,
                    "prior_path": anchor.prior_path,
                    "disposition": None,
                    "new_paths": [],
                    "removal_reason": None,
                    "note": "UNRESOLVED: inspect the exact prior value and Evidence before use.",
                }
                for anchor in job.prior_semantic_anchors
            ],
        }
        (job_directory / "input" / "prior-anchor-resolutions.json").write_text(
            json.dumps(anchor_template, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        (job_directory / "output").mkdir(parents=True, exist_ok=True)

    summary = ManualReviewRunSummary(
        run_id=run_id,
        source_snapshot_id=baseline.source_snapshot_id,
        source_revision=baseline.source_revision,
        requested_project_ids=[project_id],
        selected_project_count=len(jobs),
        skipped_analyzed_project_ids=[project_id] if already_current else [],
        analysis_job_count=len(jobs),
        parsed_snapshot_path=parsed_snapshot_path.as_posix(),
        triggered_via=triggered_via,
    )
    _write_contract(summary_path, summary)
    state_path = run_directory / "run-state.json"
    run_state = DailyRunState.model_validate_json(state_path.read_text(encoding="utf-8"))
    run_state.transition(
        DailyPhase.PREPARED,
        (
            f"Queued {len(jobs)} content quality refresh Analysis for {project_id}; "
            f"prompt={PROJECT_INSIGHT_PROMPT_VERSION}."
        ),
    )
    run_state.job_counts["pending"] = len(jobs)
    _write_contract(state_path, run_state)
    return summary_path


def _check_daily_reprepare_is_unstarted(run_directory: Path) -> None:
    jobs_root = run_directory / "jobs"
    if not jobs_root.is_dir():
        return
    for path in jobs_root.rglob("*"):
        if not path.is_file():
            continue
        relative = path.relative_to(jobs_root)
        if (
            len(relative.parts) != 3
            or relative.parts[0] != "pending"
            or path.name != "analysis-job.json"
        ):
            raise ValueError("cannot re-prepare a run with research output or Attempt state")


def _stage_frozen_source(
    directory: Path, destination: Path, manifest: SourceManifest
) -> UpstreamSnapshot:
    path = validate_current_source_directory(directory)
    source = UpstreamSnapshot.model_validate_json(path.read_bytes())
    if (
        source.repository != manifest.repository
        or source.branch != manifest.branch
        or source.snapshot_id != f"source-{source.revision[:16]}"
        or directory.name != source.snapshot_id
        or [(s.source_id, s.source_path, s.audience, s.archived) for s in source.files]
        != [(s.id, s.path, s.audience, s.archived) for s in manifest.sources]
    ):
        raise ValueError("frozen source differs from configured manifest")
    staged = destination / source.snapshot_id
    if staged.exists():
        existing = validate_current_source_directory(staged)
        if existing.read_bytes() != path.read_bytes():
            raise ValueError("conflicting frozen source in run")
    else:
        with tempfile.TemporaryDirectory(dir=destination) as tmp:
            root = Path(tmp) / "snapshot"
            for relative in ["snapshot.json", *(s.storage_path for s in source.files)]:
                target = root / relative
                if not target.resolve().is_relative_to(root.resolve()):
                    raise ValueError("unsafe frozen source path")
                target.parent.mkdir(parents=True, exist_ok=True)
                target.hardlink_to(directory / relative)
            validate_current_source_directory(root, expected_snapshot_id=source.snapshot_id)
            root.rename(staged)
    return source


def prepare_daily_run(
    *,
    runs_root: Path,
    run_id: str,
    frozen_source: Path | None = None,
    source_manifest_path: Path,
    taxonomy_version: str,
    identity_policy_path: Path = Path("config/identity/project-decisions.json"),
    baseline_path: Path | None = None,
    link_health_policy_path: Path | None = None,
    link_health_baseline_path: Path | None = None,
    link_probe: LinkProbe = probe_project_url,
    repository_url: str | None = None,
    local_repository: Path | None = None,
    triggered_via: str = "pipeline_cli",
    analysis_root: Path = Path("data/analysis-artifacts"),
    quality_policy_path: Path = Path("config/quality/defaults.json"),
) -> Path:
    existing_state_path = runs_root / run_id / "run-state.json"
    if existing_state_path.is_file():
        existing_state = DailyRunState.model_validate_json(
            existing_state_path.read_text(encoding="utf-8")
        )
        if existing_state.phase is DailyPhase.COMPLETED:
            raise ValueError(f"daily run {run_id!r} is already completed; use a new run_id")

    run_directory = create_daily_run_workspace(runs_root, run_id)
    _check_daily_reprepare_is_unstarted(run_directory)
    source_manifest = load_source_manifest(source_manifest_path)
    snapshots = run_directory / "input" / "source-snapshots"
    if frozen_source is not None:
        if local_repository or repository_url:
            raise ValueError("choose one upstream input")
        source_snapshot = _stage_frozen_source(frozen_source, snapshots, source_manifest)
    else:
        source_snapshot = capture_upstream_snapshot(
            manifest=source_manifest,
            snapshots_root=snapshots,
            repository_url=repository_url,
            local_repository=local_repository,
        )
    raw_snapshot = parse_upstream_snapshot(
        snapshot=source_snapshot,
        snapshots_root=run_directory / "input" / "source-snapshots",
    )
    identity_policy = load_project_identity_policy(identity_policy_path)
    identity_review = build_identity_review_report(
        raw_snapshot=raw_snapshot,
        policy=identity_policy,
    )
    parsed_snapshot = apply_project_identity_policy(raw_snapshot, identity_policy)
    parsed_snapshot_path = run_directory / "parsed" / "source-snapshot.json"
    _write_contract(parsed_snapshot_path, parsed_snapshot)
    identity_review_path = run_directory / "quality" / "identity" / "review.json"
    _write_contract(identity_review_path, identity_review)

    baseline_snapshot = _load_baseline(
        baseline_path,
        identity_policy_path=identity_policy_path,
    )
    change_set = detect_project_changes(
        current=parsed_snapshot,
        baseline=baseline_snapshot,
    )
    link_check_count = 0
    confirmed_unreachable_count = 0
    newly_confirmed_unreachable_count = 0
    if link_health_policy_path is not None:
        link_health_policy = load_link_health_policy(link_health_policy_path)
        if link_health_policy.enabled:
            link_health_snapshot = build_link_health_snapshot(
                parsed_snapshot=parsed_snapshot,
                previous_snapshot=load_link_health_snapshot(link_health_baseline_path),
                policy=link_health_policy,
                probe=link_probe,
            )
            link_health_path = run_directory / "quality" / "link-health" / "snapshot.json"
            _write_contract(link_health_path, link_health_snapshot)
            change_set.changes.extend(
                link_health_project_changes(
                    snapshot=link_health_snapshot,
                    parsed_snapshot=parsed_snapshot,
                )
            )
            change_set.changes.sort(key=lambda change: (change.project_id, change.kind.value))
            link_check_count = link_health_snapshot.summary.checked_this_run_count
            confirmed_unreachable_count = link_health_snapshot.summary.confirmed_unreachable_count
            newly_confirmed_unreachable_count = sum(
                event.kind == "confirmed_unreachable" for event in link_health_snapshot.events
            )
    change_set_path = run_directory / "change-events" / "change-set.json"
    _write_contract(change_set_path, change_set)

    candidate_jobs = create_analysis_jobs(
        run_id=run_id,
        run_directory=run_directory,
        taxonomy_version=taxonomy_version,
        change_set=change_set,
        parsed_snapshot=parsed_snapshot,
        triggered_via=triggered_via,
    )
    analyzed_project_ids = current_analysis_project_ids(
        parsed_snapshot,
        analysis_root=analysis_root,
        quality_policy_path=quality_policy_path,
    )
    queued_project_ids = active_queued_project_ids(
        runs_root,
        current_run_id=run_id,
    )
    classified = current_classifications(runs_root.parent, parsed_snapshot, taxonomy_version)
    jobs = [
        job
        for job in candidate_jobs
        if job.project_id not in analyzed_project_ids
        and job.project_id not in queued_project_ids
        and job.project_id not in classified
    ]
    skipped_analyzed_project_count = sum(
        job.project_id in analyzed_project_ids for job in candidate_jobs
    )
    skipped_queued_project_count = sum(
        job.project_id not in analyzed_project_ids and job.project_id in queued_project_ids
        for job in candidate_jobs
    )
    # Reconcile the complete candidate queue after an identity repair. Keep the
    # unstarted prior manifests for audit; no outputs or Attempt state may move.
    pending_directory = run_directory / "jobs" / "pending"
    if any(pending_directory.iterdir()):
        archive = Path(tempfile.mkdtemp(prefix="reprepared-pending-", dir=run_directory / "logs"))
        shutil.move(str(pending_directory), str(archive / "pending"))
        pending_directory.mkdir()
    for job in jobs:
        job_directory = pending_directory / job.job_id
        _write_contract(job_directory / "analysis-job.json", job)
        (job_directory / "output").mkdir(parents=True, exist_ok=True)

    quality_path = run_directory / "quality" / "parse-issues.json"
    quality_path.write_text(
        json.dumps(
            [issue.model_dump(mode="json") for issue in parsed_snapshot.issues],
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    current_error_keys = _source_parse_error_keys(parsed_snapshot)
    baseline_error_keys = (
        _source_parse_error_keys(baseline_snapshot) if baseline_snapshot is not None else None
    )
    summary = PreparedRunSummary(
        run_id=run_id,
        source_snapshot_id=source_snapshot.snapshot_id,
        source_revision=source_snapshot.revision,
        detected_project_entry_count=parsed_snapshot.detected_project_entry_count,
        record_count=len(parsed_snapshot.records),
        unique_project_count=len({record.project_id for record in parsed_snapshot.records}),
        parse_coverage=(
            len(parsed_snapshot.records) / parsed_snapshot.detected_project_entry_count
            if parsed_snapshot.detected_project_entry_count
            else 1
        ),
        issue_count=len(parsed_snapshot.issues),
        error_count=len(current_error_keys),
        baseline_error_count=(
            len(baseline_error_keys) if baseline_error_keys is not None else None
        ),
        new_error_count=(
            len(current_error_keys - baseline_error_keys)
            if baseline_error_keys is not None
            else None
        ),
        resolved_error_count=(
            len(baseline_error_keys - current_error_keys)
            if baseline_error_keys is not None
            else None
        ),
        change_count=len(change_set.changes),
        analysis_job_count=len(jobs),
        skipped_analyzed_project_count=skipped_analyzed_project_count,
        skipped_queued_project_count=skipped_queued_project_count,
        triggered_via=triggered_via,
        link_check_count=link_check_count,
        confirmed_unreachable_count=confirmed_unreachable_count,
        newly_confirmed_unreachable_count=newly_confirmed_unreachable_count,
        active_identity_decision_count=(
            identity_review.summary.active_merge_decision_count
            + identity_review.summary.active_keep_separate_decision_count
            + identity_review.summary.active_source_identity_decision_count
        ),
        unresolved_identity_candidate_count=(identity_review.summary.unresolved_candidate_count),
        source_identity_conflict_count=(identity_review.summary.source_identity_conflict_count),
        unresolved_source_identity_conflict_count=(
            identity_review.summary.unresolved_source_identity_conflict_count
        ),
        unmatched_source_identity_decision_count=(
            identity_review.summary.unmatched_source_identity_decision_count
        ),
        parsed_snapshot_path=parsed_snapshot_path.as_posix(),
        change_set_path=change_set_path.as_posix(),
    )
    summary_path = run_directory / "prepared-summary.json"
    _write_contract(summary_path, summary)

    state_path = run_directory / "run-state.json"
    run_state = DailyRunState.model_validate_json(state_path.read_text(encoding="utf-8"))
    if run_state.phase is DailyPhase.CREATED:
        run_state.transition(
            DailyPhase.PREPARED,
            (
                f"Captured {summary.record_count} source records, "
                f"{summary.issue_count} parse issues, and "
                f"{summary.analysis_job_count} analysis jobs."
            ),
        )
    run_state.job_counts["pending"] = len(jobs)
    _write_contract(state_path, run_state)
    return summary_path

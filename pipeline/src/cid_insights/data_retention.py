from __future__ import annotations

import hashlib
import json
import shutil
from collections import defaultdict
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

from cid_insights.analysis_catalog import (
    iter_analysis_paths,
    load_latest_eligible_analysis_directories,
    migrate_project_analysis_directories,
)
from cid_insights.analytical_snapshot import validate_analytical_snapshot
from cid_insights.contracts.files import load_analysis_bundle
from cid_insights.contracts.source import ParsedSourceSnapshot
from cid_insights.current_snapshot import migrate_current_snapshot, read_current_snapshot
from cid_insights.macro_insights import (
    current_macro_directories,
    macro_scope_key,
    migrate_macro_directories,
)
from cid_insights.quality import load_quality_policy
from cid_insights.serving import validate_serving_bundle
from cid_insights.source_storage import (
    promote_current_source_directory,
    validate_current_source_directory,
)


def _path_size(path: Path) -> int:
    if path.is_file():
        return path.stat().st_size
    if path.is_dir():
        return sum(candidate.stat().st_size for candidate in path.rglob("*") if candidate.is_file())
    return 0


def _load_json(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"expected a JSON object: {path}")
    return value


def _current_directory(root: Path) -> tuple[str, Path]:
    data_version, manifest = read_current_snapshot(root)
    directory = manifest.parent
    if not manifest.is_file():
        raise FileNotFoundError(f"current data directory is missing: {directory}")
    return data_version, directory


def _pending_campaign_closure(repository_root: Path) -> tuple[set[Path], set[Path], set[str]]:
    campaigns_root = repository_root / "data/owner/desktop-worker-campaigns"
    supervisors_root = repository_root / "data/owner/insight-refresh-supervisors"
    protected_runs: set[Path] = set()
    protected_analyses: set[Path] = set()
    protected_campaign_ids: set[str] = set()
    if not campaigns_root.is_dir():
        return protected_runs, protected_analyses, protected_campaign_ids

    progress_path = repository_root / "data/owner/task-progress.json"
    progress = _load_json(progress_path) if progress_path.is_file() else {}
    tasks = progress.get("tasks", {})
    superseded_campaign_ids = {
        campaign_id
        for task_key, task in tasks.items()
        if task_key.startswith("control.content_quality_refresh:")
        and isinstance(task, dict)
        and task.get("status") == "superseded"
        for campaign_id in [task_key.split(":", 1)[1]]
    }

    for campaign_path in sorted(campaigns_root.glob("*.json")):
        campaign = _load_json(campaign_path)
        campaign_id = campaign_path.stem
        if campaign_id in superseded_campaign_ids:
            continue
        supervisor_path = supervisors_root / campaign_path.name
        supervisor = _load_json(supervisor_path) if supervisor_path.is_file() else {}
        active_supervisor = supervisor.get("status") in {
            "launching",
            "running",
            "stopping",
        }
        pending_audit = (
            campaign.get("semantic_audit_required", False)
            and campaign.get("semantic_audit_status", "pending") == "pending"
        )
        if not active_supervisor and not pending_audit:
            continue
        protected_campaign_ids.add(campaign_id)
        for assignment in campaign.get("assignments", []):
            run_id = assignment.get("run_id")
            project_id = assignment.get("project_id")
            if not isinstance(run_id, str) or not isinstance(project_id, str):
                raise ValueError(f"invalid protected Campaign assignment: {campaign_path}")
            run_directory = repository_root / "data/runs" / run_id
            if not run_directory.is_dir():
                raise FileNotFoundError(f"protected Campaign Run is missing: {run_directory}")
            protected_runs.add(run_directory.resolve())
            validated = sorted(
                (run_directory / "validated" / project_id).glob("analysis-*/project-analysis.json")
            )
            if len(validated) != 1:
                raise ValueError(
                    f"protected Campaign must have one validated candidate: {run_directory}"
                )
            bundle = load_analysis_bundle(validated[0].parent)
            formal = (
                repository_root
                / "data/analysis-artifacts"
                / project_id
                / bundle.analysis.analysis_id
            )
            if not formal.exists():
                formal = formal.parent / "current"
            if load_analysis_bundle(formal).analysis.analysis_id != bundle.analysis.analysis_id:
                raise ValueError(f"Protected analysis does not match candidate: {formal}")
            protected_analyses.add(formal.resolve())
    return protected_runs, protected_analyses, protected_campaign_ids


def _latest_macro_directories(root: Path) -> set[Path]:
    return {path.resolve() for path in current_macro_directories(root).values()}


def _completed_run(path: Path) -> bool:
    state_path = path / "run-state.json"
    if not state_path.is_file():
        return False
    state = _load_json(state_path)
    return (
        state.get("run_id") == path.name
        and state.get("phase") == "completed"
        and not any(
            entry.is_dir()
            for name in ("jobs/pending", "jobs/failed", "review-queue")
            for entry in (path / name).glob("*")
        )
    )


def _completed_macro_workspaces(root: Path, tasks: dict, retained: set[Path]) -> set[Path]:
    completed = set()
    current = {}

    def scope(item: dict) -> str:
        return macro_scope_key(
            item["report_type"],
            date.fromisoformat(item["period_start"]),
            date.fromisoformat(item["period_end"]),
            item.get("topic"),
        )

    for path in retained:
        report = _load_json(path / "macro-insight.json")
        pack = path / "research-pack.json"
        if not pack.is_file():
            continue
        manifest = _load_json(path / "macro-insight-job.json")
        digest = hashlib.sha256(pack.read_bytes()).hexdigest()
        if manifest["macro_job_id"] != report["macro_job_id"] or not any(
            doc["document_type"] == "analytics" and doc["sha256"] == digest
            for doc in manifest["input_documents"]
        ):
            raise ValueError(f"Current report has an inconsistent research pack: {path}")
        current[scope(report)] = report
    for job_path in root.glob("*/macro-insight-job.json"):
        directory = job_path.parent
        task = tasks.get(f"control.macro_insight:{directory.name}", {})
        job = _load_json(job_path)
        report = current.get(scope(job))
        if (
            report is not None
            and (
                report["macro_job_id"] == directory.name or report["period_end"] > job["period_end"]
            )
            and task.get("status") == "complete"
            and task.get("phase") == "macrofinalize"
            and task.get("checkpoint", {}).get("last_outcome") == "success"
            and job.get("macro_job_id") == directory.name
        ):
            completed.add(directory)
    return completed


def _check_candidate(path: Path) -> None:
    # Resolving a junction before checking its location could select a live object instead.
    if path.resolve() != path.absolute() or path.is_symlink() or path.is_junction():
        raise ValueError(f"refusing to compact a redirected directory: {path}")


def _add_deletion(
    deletions: dict[str, list[Path]],
    category: str,
    candidates: list[Path] | set[Path],
) -> None:
    for path in candidates:
        _check_candidate(path)
    deletions[category].extend(sorted(set(candidates), key=lambda path: path.as_posix()))


def build_data_retention_plan(
    *,
    repository_root: Path,
    quality_policy_path: Path,
) -> dict[str, Any]:
    repository_root = repository_root.resolve()
    current_root = repository_root / "data/current"
    normalized_path = current_root / "source-snapshot.json"
    normalized = ParsedSourceSnapshot.model_validate_json(
        normalized_path.read_text(encoding="utf-8")
    )
    source_project_ids = {record.project_id for record in normalized.records}
    quality_policy = load_quality_policy(quality_policy_path)
    analysis_root = repository_root / "data/analysis-artifacts"
    current_analyses = load_latest_eligible_analysis_directories(
        analysis_root,
        quality_policy,
    )
    if not source_project_ids.issubset(current_analyses):
        missing = sorted(source_project_ids - set(current_analyses))
        raise ValueError(f"current Analysis missing from current Source: {missing[:5]}")

    protected_runs, protected_analyses, protected_campaign_ids = _pending_campaign_closure(
        repository_root
    )
    current_analysis_directories = {
        directory.resolve() for _bundle, directory in current_analyses.values()
    }
    # A removed listing is not evidence that the only analysis may be destroyed.
    retained_analyses = current_analysis_directories | protected_analyses

    serving_root = repository_root / "data/serving"
    serving_version, serving_directory = _current_directory(serving_root)
    if validate_serving_bundle(serving_directory / "manifest.json").data_version != serving_version:
        raise ValueError("Serving manifest differs from current pointer")
    analytical_root = repository_root / "data/analytical"
    analytical_version, analytical_directory = _current_directory(analytical_root)
    analytical_manifest = validate_analytical_snapshot(analytical_directory / "manifest.json")
    if analytical_manifest.data_version != analytical_version:
        raise ValueError("Analytical manifest differs from current pointer")
    if serving_version != analytical_version:
        raise ValueError("current Serving and Analytical data versions differ")

    public_root = repository_root / "apps/web/public/data"
    public_version, public_directory = _current_directory(public_root)
    if public_version != serving_version:
        raise ValueError("current browser projection differs from current Serving")

    deletions: dict[str, list[Path]] = defaultdict(list)
    all_analysis_directories = {
        path.parent
        for path in iter_analysis_paths(analysis_root)
        if path.parent.parent.name in current_analyses and path.parent.name != "current"
    }
    _add_deletion(
        deletions,
        "superseded_project_analyses",
        all_analysis_directories - retained_analyses,
    )

    runs_root = repository_root / "data/runs"
    all_runs = {path for path in runs_root.iterdir() if path.is_dir()}
    protected_runs.update(path for path in all_runs if not _completed_run(path))
    _add_deletion(deletions, "completed_runs", all_runs - protected_runs)

    _add_deletion(
        deletions,
        "superseded_serving_bundles",
        {
            path
            for path in serving_root.iterdir()
            if path.is_dir() and path.name.startswith("data-") and path != serving_directory
        },
    )
    _add_deletion(
        deletions,
        "superseded_analytical_snapshots",
        {
            path
            for path in analytical_root.iterdir()
            if path.is_dir() and path.name.startswith("data-") and path != analytical_directory
        },
    )
    _add_deletion(
        deletions,
        "superseded_browser_projections",
        {
            path
            for path in public_root.iterdir()
            if path.is_dir() and path.name.startswith("data-") and path != public_directory
        },
    )

    macro_root = repository_root / "data/macro-insights"
    retained_macro = _latest_macro_directories(macro_root)
    all_macro = {
        path.parent
        for path in macro_root.glob("macro-report-*/macro-insight.json")
        if _load_json(path).get("validation_status") == "validated"
    }
    _add_deletion(deletions, "superseded_macro_reports", all_macro - retained_macro)
    macro_runs_root = repository_root / "data/macro-runs"
    progress_path = repository_root / "data/owner/task-progress.json"
    tasks = _load_json(progress_path).get("tasks", {}) if progress_path.exists() else {}
    if macro_runs_root.is_dir():
        _add_deletion(
            deletions,
            "completed_macro_workspaces",
            _completed_macro_workspaces(macro_runs_root, tasks, retained_macro),
        )

    # Owner ledgers and recovery material are not redundant copies of formal results.

    current_source_directory = current_root / "source"
    source_migration_from: Path | None = None
    if current_source_directory.is_dir():
        validate_current_source_directory(
            current_source_directory,
            expected_snapshot_id=normalized.source_snapshot_id,
        )
    else:
        candidates = sorted(
            runs_root.glob(
                f"*/input/source-snapshots/{normalized.source_snapshot_id}/snapshot.json"
            )
        )
        if len(candidates) != 1:
            raise ValueError(
                "current raw Source migration requires exactly one matching Run snapshot"
            )
        source_migration_from = candidates[0].parent.resolve()

    category_summary = {
        category: {
            "count": len(paths),
            "byte_count": sum(_path_size(path) for path in paths),
        }
        for category, paths in sorted(deletions.items())
    }
    retention_identity = hashlib.sha256(
        "\n".join(
            sorted(
                path.relative_to(repository_root).as_posix()
                for path in retained_analyses | protected_runs | retained_macro
            )
        ).encode("utf-8")
    ).hexdigest()
    return {
        "schema_version": "1.0",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source_snapshot_id": normalized.source_snapshot_id,
        "source_revision": normalized.source_revision,
        "project_count": len(source_project_ids),
        "current_analysis_count": len(source_project_ids),
        "unlisted_analysis_ids_preserved": sorted(set(current_analyses) - source_project_ids),
        "protected_candidate_analysis_count": len(protected_analyses),
        "protected_run_count": len(protected_runs),
        "protected_campaign_ids": sorted(protected_campaign_ids),
        "serving_data_version": serving_version,
        "analytical_data_version": analytical_version,
        "browser_data_version": public_version,
        "retained_macro_report_count": len(retained_macro),
        "source_migration_from": (
            source_migration_from.relative_to(repository_root).as_posix()
            if source_migration_from is not None
            else None
        ),
        "retention_identity_sha256": retention_identity,
        "categories": category_summary,
        "total_delete_count": sum(item["count"] for item in category_summary.values()),
        "total_delete_byte_count": sum(item["byte_count"] for item in category_summary.values()),
        "migration_candidates": {
            "projects": sum(d.name != "current" for d in current_analysis_directories),
            "reports": sum(d.name.startswith("macro-report-") for d in retained_macro),
            "serving": serving_directory.name != "current",
            "analytical": analytical_directory.name != "current",
        },
        "_protected_analyses": protected_analyses,
        "_deletions": deletions,
    }


def compact_repository_data(
    *,
    repository_root: Path,
    quality_policy_path: Path,
    apply: bool,
    migrate_only: bool = False,
) -> dict[str, Any]:
    if apply and migrate_only:
        raise ValueError("Migration and deletion must be separate operations")
    repository_root = repository_root.resolve()
    plan = build_data_retention_plan(
        repository_root=repository_root,
        quality_policy_path=quality_policy_path,
    )
    public_plan = {key: value for key, value in plan.items() if not key.startswith("_")}
    if migrate_only:
        if plan["protected_campaign_ids"]:
            raise ValueError("A campaign still references the selected project directories")
        data = repository_root / "data"
        progress_path = data / "owner/task-progress.json"
        tasks = _load_json(progress_path).get("tasks", {}) if progress_path.exists() else {}
        if any(
            task.get("status") == "running"
            and task.get("phase") not in {"datacompact", "inspect", "progress", "status"}
            for task in tasks.values()
        ):
            raise ValueError("Finish active analysis and publication work before migrating")
        migrated = migrate_project_analysis_directories(
            analysis_root=data / "analysis-artifacts",
            quality_policy=load_quality_policy(quality_policy_path),
            protected_directories=plan["_protected_analyses"],
        )
        reports = migrate_macro_directories(data / "macro-insights")
        migrate_current_snapshot(data / "serving", validate_serving_bundle)
        migrate_current_snapshot(data / "analytical", validate_analytical_snapshot)
        return {
            "mode": "migrate_only",
            "projects_renamed": len(migrated),
            "reports_renamed": sorted(reports),
            "data_version": plan["serving_data_version"],
            "deleted_count": 0,
        }
    public_plan["mode"] = "apply" if apply else "dry_run"
    if not apply:
        return public_plan

    migration = plan.get("source_migration_from")
    if migration is not None:
        promote_current_source_directory(
            source_directory=repository_root / migration,
            current_directory=repository_root / "data/current/source",
            expected_snapshot_id=str(plan["source_snapshot_id"]),
        )

    deleted_count = 0
    for paths in plan["_deletions"].values():
        for path in paths:
            _check_candidate(path)
            resolved = path.resolve()
            try:
                resolved.relative_to(repository_root)
            except ValueError as error:
                raise ValueError(f"refusing to delete outside repository: {resolved}") from error
            if resolved == repository_root:
                raise ValueError("refusing to delete the repository root")
            if resolved.is_dir():
                shutil.rmtree(resolved)
                deleted_count += 1
            elif resolved.exists():
                resolved.unlink()
                deleted_count += 1

    validate_current_source_directory(
        repository_root / "data/current/source",
        expected_snapshot_id=str(plan["source_snapshot_id"]),
    )
    follow_up = build_data_retention_plan(
        repository_root=repository_root,
        quality_policy_path=quality_policy_path,
    )
    if follow_up["total_delete_count"]:
        raise ValueError("data compaction completed with unexpected remaining deletions")
    public_plan["deleted_count"] = deleted_count
    public_plan["completed_at"] = datetime.now(timezone.utc).isoformat()
    report_path = repository_root / "data/owner/data-compaction-report.json"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    temporary = report_path.with_name(f".{report_path.name}.tmp")
    temporary.write_text(
        json.dumps(public_plan, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    temporary.replace(report_path)
    return public_plan

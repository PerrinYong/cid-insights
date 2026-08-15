from __future__ import annotations

import hashlib
import json
import shutil
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from cid_insights.analysis_catalog import load_latest_eligible_analysis_directories
from cid_insights.analytical_snapshot import validate_analytical_snapshot
from cid_insights.contracts.files import load_analysis_bundle
from cid_insights.contracts.macro import MacroInsightReport
from cid_insights.contracts.source import ParsedSourceSnapshot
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
    pointer = _load_json(root / "current.json")
    data_version = str(pointer["data_version"])
    directory = root / data_version
    if not directory.is_dir():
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
            load_analysis_bundle(formal)
            protected_analyses.add(formal.resolve())
    return protected_runs, protected_analyses, protected_campaign_ids


def _latest_macro_directories(root: Path) -> set[Path]:
    grouped: dict[tuple[str, str], list[tuple[MacroInsightReport, Path]]] = defaultdict(list)
    if not root.is_dir():
        return set()
    for report_path in root.glob("*/macro-insight.json"):
        raw_report = _load_json(report_path)
        if raw_report.get("validation_status") != "validated":
            continue
        report = MacroInsightReport.model_validate_json(report_path.read_text(encoding="utf-8"))
        grouped[(str(report.report_type), report.topic or "")].append((report, report_path.parent))
    return {
        max(
            candidates,
            key=lambda item: (
                item[0].period_end,
                item[0].generated_at,
                item[0].report_id,
            ),
        )[1].resolve()
        for candidates in grouped.values()
    }


def _add_deletion(
    deletions: dict[str, list[Path]],
    category: str,
    candidates: list[Path] | set[Path],
) -> None:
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
    if set(current_analyses) != source_project_ids:
        missing = sorted(source_project_ids - set(current_analyses))
        extra = sorted(set(current_analyses) - source_project_ids)
        raise ValueError(
            "current Analysis closure differs from the current Source: "
            f"missing={missing[:5]}, extra={extra[:5]}"
        )

    protected_runs, protected_analyses, protected_campaign_ids = _pending_campaign_closure(
        repository_root
    )
    current_analysis_directories = {
        directory.resolve() for _bundle, directory in current_analyses.values()
    }
    retained_analyses = current_analysis_directories | protected_analyses

    serving_root = repository_root / "data/serving"
    serving_version, serving_directory = _current_directory(serving_root)
    validate_serving_bundle(serving_directory / "manifest.json")
    analytical_root = repository_root / "data/analytical"
    analytical_version, analytical_directory = _current_directory(analytical_root)
    validate_analytical_snapshot(analytical_directory / "manifest.json")
    if serving_version != analytical_version:
        raise ValueError("current Serving and Analytical data versions differ")

    public_root = repository_root / "apps/web/public/data"
    public_version, public_directory = _current_directory(public_root)
    if public_version != serving_version:
        raise ValueError("current browser projection differs from current Serving")

    deletions: dict[str, list[Path]] = defaultdict(list)
    all_analysis_directories = {
        path.resolve() for path in analysis_root.glob("project-*/analysis-*") if path.is_dir()
    }
    _add_deletion(
        deletions,
        "superseded_project_analyses",
        all_analysis_directories - retained_analyses,
    )

    runs_root = repository_root / "data/runs"
    all_runs = {path.resolve() for path in runs_root.iterdir() if path.is_dir()}
    _add_deletion(deletions, "completed_or_abandoned_runs", all_runs - protected_runs)
    protected_parsed_snapshots = {
        path / "parsed/source-snapshot.json"
        for path in protected_runs
        if (path / "parsed/source-snapshot.json").is_file()
    }
    _add_deletion(
        deletions,
        "duplicate_protected_run_catalogs",
        protected_parsed_snapshots,
    )

    _add_deletion(
        deletions,
        "superseded_serving_bundles",
        {
            path.resolve()
            for path in serving_root.iterdir()
            if path.is_dir() and path.resolve() != serving_directory.resolve()
        },
    )
    _add_deletion(
        deletions,
        "superseded_analytical_snapshots",
        {
            path.resolve()
            for path in analytical_root.iterdir()
            if path.is_dir() and path.resolve() != analytical_directory.resolve()
        },
    )
    _add_deletion(
        deletions,
        "superseded_browser_projections",
        {
            path.resolve()
            for path in public_root.iterdir()
            if path.is_dir() and path.resolve() != public_directory.resolve()
        },
    )

    macro_root = repository_root / "data/macro-insights"
    retained_macro = _latest_macro_directories(macro_root)
    all_macro = {path.resolve() for path in macro_root.iterdir() if path.is_dir()}
    _add_deletion(deletions, "superseded_macro_reports", all_macro - retained_macro)
    macro_runs_root = repository_root / "data/macro-runs"
    if macro_runs_root.is_dir():
        _add_deletion(
            deletions,
            "completed_macro_workspaces",
            {path.resolve() for path in macro_runs_root.iterdir()},
        )

    campaigns_root = repository_root / "data/owner/desktop-worker-campaigns"
    if campaigns_root.is_dir():
        _add_deletion(
            deletions,
            "superseded_campaign_records",
            {
                path.resolve()
                for path in campaigns_root.glob("*.json")
                if path.stem not in protected_campaign_ids
            },
        )
    supervisors_root = repository_root / "data/owner/insight-refresh-supervisors"
    if supervisors_root.is_dir():
        _add_deletion(
            deletions,
            "superseded_supervisor_records",
            {
                path.resolve()
                for path in supervisors_root.glob("*.json")
                if path.stem not in protected_campaign_ids
            },
        )

    deprecated_analytical = repository_root / "data/analytical-snapshots"
    if deprecated_analytical.exists():
        _add_deletion(deletions, "deprecated_analytical_root", {deprecated_analytical.resolve()})
    owner_temporary_names = {
        "agent-last-message.md",
        "analysis-run-request.md",
        "desktop-workers-manifest.json",
        "desktop-workers-request.md",
        "macro-agent-last-message.md",
        "macro-insight-request.md",
        "project-insight-desktop-request.md",
    }
    owner_root = repository_root / "data/owner"
    _add_deletion(
        deletions,
        "owner_convenience_outputs",
        {owner_root / name for name in owner_temporary_names if (owner_root / name).exists()},
    )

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
        "current_analysis_count": len(current_analysis_directories),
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
        "_deletions": deletions,
    }


def compact_repository_data(
    *,
    repository_root: Path,
    quality_policy_path: Path,
    apply: bool,
) -> dict[str, Any]:
    plan = build_data_retention_plan(
        repository_root=repository_root,
        quality_policy_path=quality_policy_path,
    )
    public_plan = {key: value for key, value in plan.items() if key != "_deletions"}
    public_plan["mode"] = "apply" if apply else "dry_run"
    if not apply:
        return public_plan

    repository_root = repository_root.resolve()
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

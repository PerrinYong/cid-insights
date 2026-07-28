from __future__ import annotations

import json
import shutil
from datetime import datetime, timezone
from pathlib import Path

from cid_insights.contracts.files import load_analysis_bundle
from cid_insights.contracts.source import ParsedSourceSnapshot
from cid_insights.quality import load_quality_policy
from cid_insights.serving import build_serving_bundle, publish_frontend_bundle
from cid_insights.workflows.daily import DailyPhase, DailyRunState


def _write_json(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = path.with_name(f".{path.name}.tmp")
    temporary_path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    temporary_path.replace(path)


def _same_analysis_bundle(source: Path, destination: Path) -> bool:
    return all(
        (source / filename).read_bytes() == (destination / filename).read_bytes()
        for filename in (
            "project-analysis.json",
            "project-brief.md",
            "evidence.json",
            "agent-run.json",
        )
    )


def _promote_validated_analyses(
    *,
    validated_root: Path,
    analysis_root: Path,
) -> int:
    promoted_count = 0
    for analysis_path in sorted(validated_root.glob("project-*/analysis-*/project-analysis.json")):
        source_directory = analysis_path.parent
        bundle = load_analysis_bundle(source_directory)
        destination = analysis_root / bundle.analysis.project_id / bundle.analysis.analysis_id
        if destination.exists():
            if not _same_analysis_bundle(source_directory, destination):
                raise FileExistsError(f"analysis version has conflicting content: {destination}")
            continue

        temporary_destination = destination.with_name(f".{destination.name}.tmp")
        if temporary_destination.exists():
            shutil.rmtree(temporary_destination)
        temporary_destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(source_directory, temporary_destination)
        temporary_destination.replace(destination)
        promoted_count += 1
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


def publish_daily_run(
    *,
    run_directory: Path,
    analysis_root: Path,
    serving_root: Path,
    public_data_root: Path,
    baseline_path: Path,
    taxonomy_version: str,
    quality_policy_path: Path,
) -> Path:
    """Promote one validated run and atomically advance all public pointers."""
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
    quality_policy = load_quality_policy(quality_policy_path)
    promoted_analysis_count = _promote_validated_analyses(
        validated_root=run_directory / "validated",
        analysis_root=analysis_root,
    )
    serving_manifest_path = build_serving_bundle(
        parsed_snapshot_path=parsed_snapshot_path,
        analysis_root=analysis_root,
        serving_root=serving_root,
        taxonomy_version=taxonomy_version,
        quality_policy=quality_policy,
    )
    frontend_manifest_path = publish_frontend_bundle(
        serving_manifest_path=serving_manifest_path,
        public_data_root=public_data_root,
    )
    _promote_source_baseline(
        parsed_snapshot_path=parsed_snapshot_path,
        baseline_path=baseline_path,
    )

    run_state = DailyRunState.model_validate_json(state_path.read_text(encoding="utf-8"))
    run_state.transition(
        DailyPhase.PUBLICATION_READY,
        "Checksummed serving and browser payloads were published atomically.",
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
        "promoted_analysis_count": promoted_analysis_count,
        "serving_manifest_path": serving_manifest_path.as_posix(),
        "frontend_manifest_path": frontend_manifest_path.as_posix(),
        "baseline_path": baseline_path.as_posix(),
    }
    _write_json(summary_path, summary)
    return summary_path

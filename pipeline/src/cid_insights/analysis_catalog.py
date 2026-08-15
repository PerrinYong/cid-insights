from __future__ import annotations

import json
import re
from pathlib import Path

from cid_insights.analysis_provenance import (
    analysis_bundle_meets_publication_policy,
    analysis_run_meets_provenance_policy,
    analysis_schema_meets_minimum,
)
from cid_insights.contracts.analysis import AnalysisBundle, AnalysisJob
from cid_insights.contracts.files import load_analysis_bundle
from cid_insights.contracts.review import QualityPolicy

PILOT_CAMPAIGNS_DIRECTORY = Path("data/owner/desktop-worker-campaigns")
PILOT_RUN_PATTERN = re.compile(r"^analysis-(?P<campaign>.+-pilot-.+)-worker-\d+-item-\d+$")


def _semantic_audit_allows_run_id(
    run_id: str,
    campaign_directory: Path | None = None,
) -> bool:
    match = PILOT_RUN_PATTERN.fullmatch(run_id)
    if match is None:
        return True
    campaign_root = campaign_directory or PILOT_CAMPAIGNS_DIRECTORY
    campaign_path = campaign_root / f"{match.group('campaign')}.json"
    try:
        campaign = json.loads(campaign_path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        # DataCompact removes terminal Campaign ledgers only after it has selected
        # and retained the current formal Analysis closure.  Those immutable
        # formal bundles must remain readable without keeping execution state
        # forever; unaudited Pilot candidates remain in Run workspaces and are
        # never selected into that retained closure.
        return True
    except (json.JSONDecodeError, OSError):
        return False
    audit_required = campaign.get("semantic_audit_required", True)
    return not audit_required or campaign.get("semantic_audit_status") == "passed"


def semantic_audit_allows_bundle(
    bundle: AnalysisBundle,
    campaign_directory: Path | None = None,
) -> bool:
    """Keep unaudited Pilot outputs out of the current formal catalog."""
    if bundle.job is None or bundle.job.analysis_mode != "content_quality_refresh":
        return True
    return _semantic_audit_allows_run_id(bundle.job.run_id, campaign_directory)


def semantic_audit_allows_directory(
    bundle_directory: Path,
    campaign_directory: Path | None = None,
) -> bool:
    """Reject gated Pilot candidates before parsing a potentially invalid Bundle."""
    job_path = bundle_directory / "analysis-job.json"
    if not job_path.is_file():
        return True
    try:
        job = json.loads(job_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return False
    if job.get("analysis_mode") != "content_quality_refresh":
        return True
    run_id = job.get("run_id")
    return isinstance(run_id, str) and _semantic_audit_allows_run_id(
        run_id,
        campaign_directory,
    )


def load_latest_reusable_analysis_directories(
    analysis_root: Path,
    quality_policy: QualityPolicy,
) -> dict[str, tuple[AnalysisBundle, Path]]:
    """Return current-model legacy bundles that can seed a schema upgrade.

    Publication eligibility is intentionally not required: these bundles are the
    inputs that need semantic supplementation before they may become current.
    """
    analyses_by_project: dict[str, list[tuple[AnalysisBundle, Path]]] = {}
    if not analysis_root.exists():
        return {}

    provenance_policy = quality_policy.analysis_provenance
    for analysis_path in analysis_root.glob("project-*/analysis-*/project-analysis.json"):
        bundle_directory = analysis_path.parent
        if not semantic_audit_allows_directory(bundle_directory):
            continue
        bundle = load_analysis_bundle(bundle_directory)
        if not analysis_run_meets_provenance_policy(bundle.run, provenance_policy):
            continue
        if analysis_schema_meets_minimum(
            bundle.analysis.schema_version,
            provenance_policy.minimum_analysis_schema_version,
        ):
            continue
        analyses_by_project.setdefault(bundle.analysis.project_id, []).append(
            (bundle, bundle_directory)
        )

    return {
        project_id: max(
            project_analyses,
            key=lambda item: (
                item[0].analysis.analyzed_at,
                item[0].analysis.analysis_id,
            ),
        )
        for project_id, project_analyses in analyses_by_project.items()
    }


def load_latest_eligible_analysis_directories(
    analysis_root: Path,
    quality_policy: QualityPolicy,
) -> dict[str, tuple[AnalysisBundle, Path]]:
    """Load the latest formally published bundle allowed by model provenance policy."""
    analyses_by_project: dict[str, list[tuple[AnalysisBundle, Path]]] = {}
    if not analysis_root.exists():
        return {}

    for analysis_path in analysis_root.glob("project-*/analysis-*/project-analysis.json"):
        if not semantic_audit_allows_directory(analysis_path.parent):
            continue
        bundle = load_analysis_bundle(analysis_path.parent)
        if not analysis_bundle_meets_publication_policy(
            bundle.run,
            bundle.analysis.schema_version,
            quality_policy.analysis_provenance,
        ):
            continue
        if not semantic_audit_allows_bundle(bundle):
            continue
        analyses_by_project.setdefault(bundle.analysis.project_id, []).append(
            (bundle, analysis_path.parent)
        )

    return {
        project_id: max(
            project_analyses,
            key=lambda item: (
                item[0].analysis.analyzed_at,
                item[0].analysis.analysis_id,
            ),
        )
        for project_id, project_analyses in analyses_by_project.items()
    }


def load_latest_eligible_analysis_directory_for_project(
    analysis_root: Path,
    quality_policy: QualityPolicy,
    project_id: str,
) -> tuple[AnalysisBundle, Path] | None:
    """Load one project's latest eligible bundle without scanning the full corpus."""
    project_root = analysis_root / project_id
    if not project_root.is_dir():
        return None
    candidates: list[tuple[AnalysisBundle, Path]] = []
    for analysis_path in project_root.glob("analysis-*/project-analysis.json"):
        if not semantic_audit_allows_directory(analysis_path.parent):
            continue
        bundle = load_analysis_bundle(analysis_path.parent)
        if bundle.analysis.project_id != project_id:
            continue
        if not analysis_bundle_meets_publication_policy(
            bundle.run,
            bundle.analysis.schema_version,
            quality_policy.analysis_provenance,
        ):
            continue
        if not semantic_audit_allows_bundle(bundle):
            continue
        candidates.append((bundle, analysis_path.parent))
    if not candidates:
        return None
    return max(
        candidates,
        key=lambda item: (
            item[0].analysis.analyzed_at,
            item[0].analysis.analysis_id,
        ),
    )


def load_content_quality_refresh_baseline_directories(
    analysis_root: Path,
    quality_policy: QualityPolicy,
) -> dict[str, tuple[AnalysisBundle, Path]]:
    """Load each project's current eligible bundle as the next refresh baseline.

    Failed, superseded, and unaudited Pilot candidates are excluded by the same
    publication and semantic-audit gates used by the current formal catalog.
    """
    return load_latest_eligible_analysis_directories(analysis_root, quality_policy)


def prune_project_analysis_directories(
    *,
    analysis_root: Path,
    quality_policy: QualityPolicy,
    project_ids: set[str] | None = None,
    protected_directories: set[Path] | None = None,
) -> list[Path]:
    """Remove non-current bundles after validating a complete current selection."""
    import shutil

    current = load_latest_eligible_analysis_directories(analysis_root, quality_policy)
    target_project_ids = project_ids or set(current)
    missing = sorted(target_project_ids - set(current))
    if missing:
        raise ValueError(
            f"cannot prune projects without a current eligible Analysis: {missing[:5]}"
        )
    protected = {path.resolve() for path in (protected_directories or set())}
    deleted: list[Path] = []
    for project_id in sorted(target_project_ids):
        keep = current[project_id][1].resolve()
        project_root = analysis_root / project_id
        for candidate in sorted(project_root.glob("analysis-*")):
            if not candidate.is_dir():
                continue
            resolved = candidate.resolve()
            if resolved == keep or resolved in protected:
                continue
            shutil.rmtree(candidate)
            deleted.append(candidate)
    return deleted


def load_latest_eligible_analysis_bundles(
    analysis_root: Path,
    quality_policy: QualityPolicy,
) -> dict[str, AnalysisBundle]:
    return {
        project_id: bundle
        for project_id, (bundle, _directory) in load_latest_eligible_analysis_directories(
            analysis_root,
            quality_policy,
        ).items()
    }


def completed_analysis_directory_for_job(
    *,
    job: AnalysisJob,
    analysis_root: Path,
    quality_policy: QualityPolicy,
) -> Path | None:
    """Find a completed eligible result for the exact job input.

    A Pilot semantic gate controls current-catalog consumption, not whether the
    immutable job already completed. Keeping those states separate prevents an
    unaudited Pilot from being executed again merely because it is not current.
    """
    project_root = analysis_root / job.project_id
    matches: list[tuple[AnalysisBundle, Path]] = []
    if not project_root.is_dir():
        return None
    for analysis_path in project_root.glob("analysis-*/project-analysis.json"):
        bundle = load_analysis_bundle(analysis_path.parent)
        same_refresh_contract = job.analysis_mode != "content_quality_refresh" or (
            bundle.job is not None
            and bundle.job.analysis_mode == "content_quality_refresh"
            and bundle.run.prompt_version == job.prompt_version
        )
        if (
            bundle.run.source_fingerprint == job.source_fingerprint
            and same_refresh_contract
            and analysis_bundle_meets_publication_policy(
                bundle.run,
                bundle.analysis.schema_version,
                quality_policy.analysis_provenance,
            )
        ):
            matches.append((bundle, analysis_path.parent))
    if not matches:
        return None
    return max(
        matches,
        key=lambda item: (
            item[0].analysis.analyzed_at,
            item[0].analysis.analysis_id,
        ),
    )[1]

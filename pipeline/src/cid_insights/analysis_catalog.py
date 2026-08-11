from __future__ import annotations

from pathlib import Path

from cid_insights.analysis_provenance import (
    analysis_bundle_meets_publication_policy,
    analysis_run_meets_provenance_policy,
    analysis_schema_meets_minimum,
)
from cid_insights.contracts.analysis import AnalysisBundle, AnalysisJob
from cid_insights.contracts.files import load_analysis_bundle
from cid_insights.contracts.review import QualityPolicy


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
        bundle = load_analysis_bundle(analysis_path.parent)
        if not analysis_bundle_meets_publication_policy(
            bundle.run,
            bundle.analysis.schema_version,
            quality_policy.analysis_provenance,
        ):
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


def load_content_quality_refresh_baseline_directories(
    analysis_root: Path,
    quality_policy: QualityPolicy,
) -> dict[str, tuple[AnalysisBundle, Path]]:
    """Load the latest eligible pre-refresh bundle for each project.

    A failed or superseded content refresh must never become the semantic source
    for a later refresh, because it may already have dropped supported concepts.
    Refresh bundles are identified by their required self-review artifact; older
    formal bundles without an embedded Analysis Job remain valid baselines.
    """
    analyses_by_project: dict[str, list[tuple[AnalysisBundle, Path]]] = {}
    if not analysis_root.exists():
        return {}

    for analysis_path in analysis_root.glob("project-*/analysis-*/project-analysis.json"):
        bundle = load_analysis_bundle(analysis_path.parent)
        if bundle.content_quality_self_review is not None:
            continue
        if not analysis_bundle_meets_publication_policy(
            bundle.run,
            bundle.analysis.schema_version,
            quality_policy.analysis_provenance,
        ):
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
    """Find a published eligible result for the exact job input."""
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

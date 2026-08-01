from __future__ import annotations

import re

from cid_insights.contracts.analysis import AgentRun
from cid_insights.contracts.review import AnalysisProvenancePolicy

_GPT_MODEL_FAMILY = re.compile(
    r"(?:^|[-_/])(?:chatgpt|gpt)[-_]?(\d+)(?:\.(\d+))?",
    re.IGNORECASE,
)


def _model_family_version(model: str) -> tuple[int, int] | None:
    match = _GPT_MODEL_FAMILY.search(model.strip())
    if match is None:
        return None
    return int(match.group(1)), int(match.group(2) or 0)


def model_meets_minimum_family(model: str, minimum_model_family: str) -> bool:
    """Return whether a concrete model identifier satisfies the configured family floor."""
    minimum_version = _model_family_version(minimum_model_family)
    actual_version = _model_family_version(model)
    return (
        minimum_version is not None
        and actual_version is not None
        and actual_version >= minimum_version
    )


def analysis_schema_meets_minimum(
    analysis_schema_version: str,
    minimum_analysis_schema_version: str,
) -> bool:
    """Return whether a Project Analysis schema meets the publication floor."""
    try:
        actual = tuple(int(part) for part in analysis_schema_version.split("."))
        minimum = tuple(int(part) for part in minimum_analysis_schema_version.split("."))
    except ValueError:
        return False
    return actual >= minimum


def analysis_run_meets_provenance_policy(
    run: AgentRun,
    policy: AnalysisProvenancePolicy,
) -> bool:
    """Return whether an Agent run is eligible to publish as current insight."""
    return run.agent in policy.eligible_agents and model_meets_minimum_family(
        run.model, policy.minimum_model_family
    )


def analysis_bundle_meets_publication_policy(
    run: AgentRun,
    analysis_schema_version: str,
    policy: AnalysisProvenancePolicy,
) -> bool:
    """Apply the Agent/model and Project Analysis schema publication floors."""
    return analysis_run_meets_provenance_policy(run, policy) and analysis_schema_meets_minimum(
        analysis_schema_version,
        policy.minimum_analysis_schema_version,
    )

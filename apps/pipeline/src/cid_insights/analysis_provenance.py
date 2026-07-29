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


def analysis_run_meets_provenance_policy(
    run: AgentRun,
    policy: AnalysisProvenancePolicy,
) -> bool:
    """Return whether an Agent run is eligible to publish as current insight."""
    minimum_version = _model_family_version(policy.minimum_model_family)
    actual_version = _model_family_version(run.model)
    return (
        run.agent in policy.eligible_agents
        and minimum_version is not None
        and actual_version is not None
        and actual_version >= minimum_version
    )

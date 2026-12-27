from __future__ import annotations

from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class AgentTaskModelPolicy:
    model: str
    reasoning_effort: Literal["medium"]
    service_tier: Literal["standard"]


# New-Job defaults are independent of the eligibility floor for existing results.
# Keep that floor in config/quality/defaults.json so unchanged, validated projects
# are not re-enqueued solely because the execution model has been upgraded.
PROJECT_INSIGHT_MODEL_POLICY = AgentTaskModelPolicy(
    model="gpt-6.3-astra",
    reasoning_effort="medium",
    service_tier="standard",
)

MACRO_INSIGHT_MODEL_POLICY = AgentTaskModelPolicy(
    model="gpt-6.3-astra",
    reasoning_effort="medium",
    service_tier="standard",
)

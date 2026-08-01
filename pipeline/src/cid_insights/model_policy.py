from __future__ import annotations

from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class AgentTaskModelPolicy:
    model: str
    reasoning_effort: Literal["medium"]
    service_tier: Literal["standard"]


PROJECT_INSIGHT_MODEL_POLICY = AgentTaskModelPolicy(
    model="gpt-5.6-terra",
    reasoning_effort="medium",
    service_tier="standard",
)

MACRO_INSIGHT_MODEL_POLICY = AgentTaskModelPolicy(
    model="gpt-5.6-sol",
    reasoning_effort="medium",
    service_tier="standard",
)

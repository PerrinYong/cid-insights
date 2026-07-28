from __future__ import annotations

from datetime import datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, HttpUrl


class ContractModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class EvidenceStrength(str, Enum):
    EXPLICIT = "explicit"
    STRONG = "strong"
    SUPPORTING = "supporting"


class ClaimKind(str, Enum):
    SOURCE_FACT = "source_fact"
    CODE_FACT = "code_fact"
    STRUCTURED_EXTRACTION = "structured_extraction"
    REASONED_INFERENCE = "reasoned_inference"
    EDITORIAL_INTERPRETATION = "editorial_interpretation"


class AIRole(str, Enum):
    NONE = "none"
    ASSISTIVE = "assistive"
    CORE = "core"
    AGENTIC = "agentic"
    UNKNOWN = "unknown"


class ConfidenceValue(ContractModel):
    value: float = Field(ge=0, le=1)
    rationale: str = Field(min_length=1, max_length=300)


class SourceLink(ContractModel):
    label: str = Field(min_length=1, max_length=100)
    url: HttpUrl
    accessed_at: datetime | None = None

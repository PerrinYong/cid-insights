from pydantic import BaseModel, ConfigDict


class ContractModel(BaseModel):
    """Base model for strict external data contracts."""

    model_config = ConfigDict(extra="forbid")

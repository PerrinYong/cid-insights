from __future__ import annotations

from datetime import datetime
from pathlib import PurePosixPath
from typing import Literal

from pydantic import Field, field_validator, model_validator

from cid_insights.contracts.base import ContractModel

AnalyticalLayer = Literal["canonical", "enriched", "metrics"]


class AnalyticalCatalogFile(ContractModel):
    path: str
    sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    byte_count: int = Field(ge=0)

    @field_validator("path")
    @classmethod
    def path_stays_within_snapshot(cls, value: str) -> str:
        path = _validate_relative_path(value)
        if PurePosixPath(path).suffix != ".duckdb":
            raise ValueError("analytical catalog path must point to a DuckDB file")
        return path


class AnalyticalRelation(ContractModel):
    layer: AnalyticalLayer
    relation_name: str = Field(pattern=r"^[a-z][a-z0-9_]*$")
    parquet_path: str
    row_count: int = Field(ge=0)
    sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    byte_count: int = Field(ge=0)

    @field_validator("parquet_path")
    @classmethod
    def path_stays_within_snapshot(cls, value: str) -> str:
        return _validate_relative_path(value)

    @model_validator(mode="after")
    def parquet_path_matches_layer(self) -> AnalyticalRelation:
        path = PurePosixPath(self.parquet_path)
        if path.suffix != ".parquet":
            raise ValueError("analytical relation path must point to a Parquet file")
        if path.parts[0] != self.layer:
            raise ValueError("analytical relation path must start with its declared layer")
        return self


class AnalyticalReconciliation(ContractModel):
    check_id: str = Field(pattern=r"^[a-z][a-z0-9_]*$")
    expected: int | float
    actual: int | float
    passed: bool


class AnalyticalSnapshotManifest(ContractModel):
    schema_version: Literal["1.0"] = "1.0"
    data_version: str
    generated_at: datetime
    duckdb_version: str
    catalog: AnalyticalCatalogFile
    relations: list[AnalyticalRelation] = Field(min_length=1)
    reconciliations: list[AnalyticalReconciliation] = Field(min_length=1)

    @model_validator(mode="after")
    def relation_and_check_identifiers_are_unique(
        self,
    ) -> AnalyticalSnapshotManifest:
        relation_names = [relation.relation_name for relation in self.relations]
        relation_paths = [relation.parquet_path for relation in self.relations]
        check_ids = [check.check_id for check in self.reconciliations]
        if len(relation_names) != len(set(relation_names)):
            raise ValueError("analytical relation names must be unique")
        if len(relation_paths) != len(set(relation_paths)):
            raise ValueError("analytical parquet paths must be unique")
        if len(check_ids) != len(set(check_ids)):
            raise ValueError("analytical reconciliation check IDs must be unique")
        return self


class CurrentAnalyticalSnapshot(ContractModel):
    schema_version: Literal["1.0"] = "1.0"
    data_version: str
    manifest_path: str

    @field_validator("manifest_path")
    @classmethod
    def path_stays_within_snapshot_root(cls, value: str) -> str:
        path = _validate_relative_path(value)
        if PurePosixPath(path).name != "manifest.json":
            raise ValueError("current analytical pointer must reference a manifest.json file")
        return path


def _validate_relative_path(value: str) -> str:
    path = PurePosixPath(value)
    if not value or "\\" in value or path.is_absolute() or ".." in path.parts or "." in path.parts:
        raise ValueError("path must be a normalized relative POSIX path")
    return value

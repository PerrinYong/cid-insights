from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from cid_insights.contracts.research_analytics import (
    DenominatorDefinition,
    InterpretationBoundary,
    MetricDefinition,
    MinimumPrecision,
    NumeratorDefinition,
    PeriodGrain,
)


class DimensionDefinition(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    public_name: str
    multi_value: bool


class RegistryDefaults(BaseModel):
    model_config = ConfigDict(extra="forbid")

    entity_grain: str
    population_rule: str
    time_basis: str
    denominator_policy: str
    unknown_policy: str
    weighting_policy: str
    estimator: str
    uncertainty_method: str
    confidence_level: float = Field(gt=0, lt=1)
    minimum_denominator: int = Field(ge=1)
    maximum_interval_width_pp: float = Field(gt=0, le=100)
    minimum_material_effect_pp: float = Field(ge=0)


class MetricRegistryDocument(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: str
    registry_version: str
    statistical_method_version: str
    reporting_timezone: str
    dimensions: list[DimensionDefinition]
    defaults: RegistryDefaults
    interpretation_boundary: InterpretationBoundary


@dataclass(frozen=True)
class MetricRegistry:
    document: MetricRegistryDocument
    taxonomy_values: dict[str, tuple[str, ...]]

    @property
    def dimension_definitions(self) -> dict[str, DimensionDefinition]:
        return {item.id: item for item in self.document.dimensions}

    def values_for(self, dimension: str, observed_values: set[str]) -> tuple[str, ...]:
        return tuple(sorted(set(self.taxonomy_values.get(dimension, ())) | observed_values))

    def metric_definition(
        self,
        *,
        dimension: str,
        value: str,
        grain: PeriodGrain,
        taxonomy_version: str,
    ) -> MetricDefinition:
        dimension_definition = self.dimension_definitions[dimension]
        defaults = self.document.defaults
        metric_id = f"{grain}.{dimension}.{value}.share"
        return MetricDefinition(
            metric_id=metric_id,
            metric_version=2,
            public_name=f"{dimension_definition.public_name}：{value}",
            public_description=(
                f"{value} 在已通过质量审查、以项目为观察单位的新增收录样本中的占比。"
            ),
            period_grain=grain,
            dimension=dimension,
            dimension_value=value,
            numerator_definition=NumeratorDefinition(
                taxonomy_dimension=dimension,
                taxonomy_value=value,
            ),
            denominator_definition=DenominatorDefinition(),
            multi_value_policy=("multi_label" if dimension_definition.multi_value else "exclusive"),
            taxonomy_version=taxonomy_version,
            estimator="proportion",
            uncertainty_method="wilson",
            confidence_level=defaults.confidence_level,
            minimum_precision=MinimumPrecision(
                minimum_denominator=defaults.minimum_denominator,
                maximum_interval_width_pp=defaults.maximum_interval_width_pp,
            ),
            minimum_material_effect_pp=defaults.minimum_material_effect_pp,
            interpretation_boundary=self.document.interpretation_boundary,
        )


_TAXONOMY_DIMENSION_MAP = {
    "primary_domain": "domain",
    "target_user": "target_user",
    "primary_jtbd": "job_to_be_done",
    "capability": "capability",
    "human_need": "human_need",
    "technical_domain": "technical_domain",
    "technical_layer": "technical_layer",
    "technology": "technology",
    "product_form": "product_form",
    "ai_role": "ai_role",
    "delivery_mode": "delivery_mode",
}


def _default_repository_root() -> Path:
    return Path(__file__).resolve().parents[4]


def load_metric_registry(
    registry_path: Path | None = None,
    *,
    taxonomy_version: str = "2026.2",
) -> MetricRegistry:
    repository_root = _default_repository_root()
    resolved_registry_path = registry_path or repository_root / "config/analytics/metrics.json"
    document = MetricRegistryDocument.model_validate_json(
        resolved_registry_path.read_text(encoding="utf-8")
    )
    taxonomy_path = repository_root / "config/taxonomy" / f"{taxonomy_version}.json"
    taxonomy_document: dict[str, Any] = json.loads(taxonomy_path.read_text(encoding="utf-8"))
    taxonomy_dimensions = taxonomy_document.get("dimensions", {})
    taxonomy_values = {
        dimension: tuple(taxonomy_dimensions.get(taxonomy_dimension, ()))
        for dimension, taxonomy_dimension in _TAXONOMY_DIMENSION_MAP.items()
    }
    return MetricRegistry(document=document, taxonomy_values=taxonomy_values)

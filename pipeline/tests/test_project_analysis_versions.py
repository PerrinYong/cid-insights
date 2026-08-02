from __future__ import annotations

import json
from pathlib import Path

import pytest
from cid_insights.contracts.analysis import ProjectAnalysis
from pydantic import ValidationError

ANALYSIS_FIXTURE = Path("tests/fixtures/analysis-bundle/project-analysis.json")


def _legacy_analysis_payload() -> dict:
    payload = json.loads(ANALYSIS_FIXTURE.read_text(encoding="utf-8"))
    payload["schema_version"] = "2.0"
    for field_name in (
        "business_perspective",
        "commercial_model",
        "technical_implementation",
    ):
        payload["business_and_technology"].pop(field_name, None)
    for field_name in (
        "human_need_tags",
        "technical_domain_tags",
        "technical_layer_tags",
    ):
        payload["taxonomy"].pop(field_name, None)
    return payload


def test_project_analysis_20_remains_readable() -> None:
    analysis = ProjectAnalysis.model_validate(_legacy_analysis_payload())

    assert analysis.schema_version == "2.0"
    assert analysis.business_and_technology.business_perspective is None


def test_project_analysis_21_requires_all_three_perspectives() -> None:
    payload = _legacy_analysis_payload()
    payload["schema_version"] = "2.1"

    with pytest.raises(ValidationError, match="business, commercial"):
        ProjectAnalysis.model_validate(payload)

    payload["business_and_technology"].update(
        {
            "business_perspective": {
                "value_proposition": "帮助目标用户以更低成本完成核心任务。",
                "adoption_drivers": [],
                "retention_mechanisms": [],
                "distribution_channels": [],
                "business_risks": [],
            },
            "commercial_model": {
                "monetization_status": "unknown",
                "revenue_logic": [],
                "pricing_strategy": [],
                "cost_drivers": [],
                "scalability_constraints": [],
            },
            "technical_implementation": {
                "architecture_summary": "公开证据只足以确认产品形态，其他实现保持未知。",
                "system_components": [],
                "data_and_storage": [],
                "ai_implementation": [],
                "deployment_and_infrastructure": [],
                "integrations": [],
                "implementation_constraints": [],
            },
        }
    )

    analysis = ProjectAnalysis.model_validate(payload)

    assert analysis.schema_version == "2.1"
    assert analysis.business_and_technology.commercial_model is not None


def test_project_analysis_22_requires_business_and_technical_scope() -> None:
    payload = json.loads(ANALYSIS_FIXTURE.read_text(encoding="utf-8"))
    payload["business_and_technology"]["business_perspective"]["demand_origins"] = []

    with pytest.raises(ValidationError, match="demand origins"):
        ProjectAnalysis.model_validate(payload)

    payload = json.loads(ANALYSIS_FIXTURE.read_text(encoding="utf-8"))
    payload["taxonomy"]["technical_layer_tags"] = []

    with pytest.raises(ValidationError, match="technical-layer"):
        ProjectAnalysis.model_validate(payload)


def test_project_analysis_22_requires_a_technology_stack_result() -> None:
    payload = json.loads(ANALYSIS_FIXTURE.read_text(encoding="utf-8"))
    payload["taxonomy"]["technology_tags"] = []

    with pytest.raises(ValidationError, match="technology-stack classification"):
        ProjectAnalysis.model_validate(payload)

    payload = json.loads(ANALYSIS_FIXTURE.read_text(encoding="utf-8"))
    payload["business_and_technology"]["technology_facts"] = []
    payload["business_and_technology"]["technology_inferences"] = []
    payload["taxonomy"]["technology_tags"] = ["vue"]

    with pytest.raises(ValidationError, match="classify the technology stack as unknown"):
        ProjectAnalysis.model_validate(payload)

    payload["taxonomy"]["technology_tags"] = ["unknown"]
    assert ProjectAnalysis.model_validate(payload).schema_version == "2.2"

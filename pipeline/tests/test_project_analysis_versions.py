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

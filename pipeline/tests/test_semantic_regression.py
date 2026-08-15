from __future__ import annotations

import json
from pathlib import Path

import pytest
from cid_insights.semantic_regression import inspect_semantic_regressions

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
REGRESSION_PATH = REPOSITORY_ROOT / "config/quality/semantic-regression.json"
ANALYSIS_ROOT = REPOSITORY_ROOT / "data/analysis-artifacts"
QUALITY_POLICY_PATH = REPOSITORY_ROOT / "config/quality/defaults.json"
pytestmark = pytest.mark.skipif(
    not ANALYSIS_ROOT.is_dir(),
    reason="requires the private formal analysis corpus",
)


def test_project_analysis_22_semantic_regressions_are_current() -> None:
    report = inspect_semantic_regressions(
        regression_path=REGRESSION_PATH,
        analysis_root=ANALYSIS_ROOT,
        quality_policy_path=QUALITY_POLICY_PATH,
    )

    assert report["ready"] is True
    assert report["case_count"] >= 8
    assert report["passed_count"] == report["case_count"]
    assert report["failed_count"] == 0
    assert report["human_reviewed_count"] + report["agent_curated_count"] == report["case_count"]


def test_semantic_regression_reports_a_changed_anchor(tmp_path: Path) -> None:
    definition = json.loads(REGRESSION_PATH.read_text(encoding="utf-8"))
    definition["cases"] = [definition["cases"][0]]
    definition["cases"][0]["expected"]["primary_domain"] = "ai_tools"
    changed_definition = tmp_path / "semantic-regression.json"
    changed_definition.write_text(
        json.dumps(definition, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    legacy_policy = json.loads(QUALITY_POLICY_PATH.read_text(encoding="utf-8"))
    legacy_policy["analysis_provenance"]["minimum_analysis_schema_version"] = "2.1"
    legacy_policy_path = tmp_path / "legacy-quality-policy.json"
    legacy_policy_path.write_text(
        json.dumps(legacy_policy, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    report = inspect_semantic_regressions(
        regression_path=changed_definition,
        analysis_root=ANALYSIS_ROOT,
        quality_policy_path=legacy_policy_path,
    )

    assert report["ready"] is False
    assert report["failed_count"] == 1
    assert "primary_domain changed" in report["results"][0]["issues"][0]


def test_semantic_concepts_are_review_prompts_not_string_quality_gates(
    tmp_path: Path,
) -> None:
    definition = json.loads(REGRESSION_PATH.read_text(encoding="utf-8"))
    definition["cases"] = [definition["cases"][0]]
    definition["cases"][0]["expected"]["required_editorial_concepts"] = [
        "这段字面量不需要出现在自然改写中"
    ]
    changed_definition = tmp_path / "semantic-review-prompts.json"
    changed_definition.write_text(
        json.dumps(definition, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    report = inspect_semantic_regressions(
        regression_path=changed_definition,
        analysis_root=ANALYSIS_ROOT,
        quality_policy_path=QUALITY_POLICY_PATH,
    )

    assert report["ready"] is True
    assert report["semantic_review_prompt_count"] >= 1
    assert report["results"][0]["semantic_review_prompts"]["editorial"] == [
        "这段字面量不需要出现在自然改写中"
    ]

from __future__ import annotations

import json
from pathlib import Path

from cid_insights.semantic_regression import inspect_semantic_regressions

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
REGRESSION_PATH = REPOSITORY_ROOT / "config/quality/semantic-regression.json"
ANALYSIS_ROOT = REPOSITORY_ROOT / "data/analysis-artifacts"
QUALITY_POLICY_PATH = REPOSITORY_ROOT / "config/quality/defaults.json"


def test_legacy_semantic_regressions_are_excluded_by_the_current_schema_policy() -> None:
    report = inspect_semantic_regressions(
        regression_path=REGRESSION_PATH,
        analysis_root=ANALYSIS_ROOT,
        quality_policy_path=QUALITY_POLICY_PATH,
    )

    assert report["ready"] is False
    assert report["case_count"] >= 8
    assert report["failed_count"] == report["case_count"]
    assert all(
        result["issues"] == ["no provenance-eligible published analysis exists"]
        for result in report["results"]
    )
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

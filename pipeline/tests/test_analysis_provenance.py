import json
from pathlib import Path

from cid_insights.analysis_provenance import (
    analysis_bundle_meets_publication_policy,
    analysis_run_meets_provenance_policy,
    analysis_schema_meets_minimum,
    model_meets_minimum_family,
)
from cid_insights.contracts.files import load_analysis_bundle
from cid_insights.quality import load_quality_policy

ANALYSIS_BUNDLE_FIXTURE = Path("tests/fixtures/analysis-bundle")
QUALITY_POLICY = Path("config/quality/defaults.json")
DAILY_SCHEDULE = Path("config/schedules/daily.json")


def test_publication_policy_requires_gpt_5_6_or_later() -> None:
    bundle = load_analysis_bundle(ANALYSIS_BUNDLE_FIXTURE)
    run = bundle.run
    provenance_policy = load_quality_policy(QUALITY_POLICY).analysis_provenance

    assert analysis_run_meets_provenance_policy(run, provenance_policy)
    assert analysis_run_meets_provenance_policy(
        run.model_copy(update={"model": "gpt-5.6-sol"}),
        provenance_policy,
    )
    assert analysis_run_meets_provenance_policy(
        run.model_copy(update={"model": "gpt-6.2-sol"}),
        provenance_policy,
    )
    assert analysis_run_meets_provenance_policy(
        run.model_copy(update={"model": "gpt-6.3-astra"}),
        provenance_policy,
    )
    assert analysis_run_meets_provenance_policy(
        run.model_copy(update={"model": "gpt-6"}),
        provenance_policy,
    )
    assert not analysis_run_meets_provenance_policy(
        run.model_copy(update={"model": "gpt-5"}),
        provenance_policy,
    )
    assert not analysis_run_meets_provenance_policy(
        run.model_copy(update={"model": "deepseek-chat"}),
        provenance_policy,
    )
    assert not analysis_run_meets_provenance_policy(
        run.model_copy(update={"model": "unknown"}),
        provenance_policy,
    )
    assert analysis_bundle_meets_publication_policy(
        run,
        bundle.analysis.schema_version,
        provenance_policy,
    )
    assert not analysis_bundle_meets_publication_policy(run, "2.0", provenance_policy)


def test_analysis_schema_version_comparison_is_numeric() -> None:
    assert analysis_schema_meets_minimum("2.1", "2.1")
    assert analysis_schema_meets_minimum("2.10", "2.1")
    assert not analysis_schema_meets_minimum("2.0", "2.1")
    assert not analysis_schema_meets_minimum("unknown", "2.1")


def test_local_automation_matches_daily_schedule_and_model_policy() -> None:
    schedule = json.loads(DAILY_SCHEDULE.read_text(encoding="utf-8"))
    provenance_policy = load_quality_policy(QUALITY_POLICY).analysis_provenance
    local_automation = schedule["local_automation"]
    prepare_phase = next(item for item in schedule["cadence"] if item["phase"] == "prepare")

    assert schedule["version"] == "1.6"
    assert local_automation["automation_id"] == "cid-insights"
    assert local_automation["execution_environment"] == "local"
    assert local_automation["at"] == prepare_phase["at"]
    assert schedule["research_budget_per_cycle"] == 8
    assert schedule["coverage_planning_horizons_days"] == [30, 90, 180, 365]
    assert model_meets_minimum_family(
        local_automation["configured_model"],
        provenance_policy.minimum_model_family,
    )

import json
from pathlib import Path

from cid_insights.analysis_provenance import (
    analysis_run_meets_provenance_policy,
    model_meets_minimum_family,
)
from cid_insights.contracts.files import load_analysis_bundle
from cid_insights.quality import load_quality_policy

ANALYSIS_BUNDLE_FIXTURE = Path("tests/fixtures/analysis-bundle")
QUALITY_POLICY = Path("config/quality/defaults.json")
DAILY_SCHEDULE = Path("config/schedules/daily.json")


def test_publication_policy_requires_gpt_5_6_or_later() -> None:
    run = load_analysis_bundle(ANALYSIS_BUNDLE_FIXTURE).run
    provenance_policy = load_quality_policy(QUALITY_POLICY).analysis_provenance

    assert analysis_run_meets_provenance_policy(run, provenance_policy)
    assert analysis_run_meets_provenance_policy(
        run.model_copy(update={"model": "gpt-5.6-sol"}),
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


def test_local_automation_matches_daily_schedule_and_model_policy() -> None:
    schedule = json.loads(DAILY_SCHEDULE.read_text(encoding="utf-8"))
    provenance_policy = load_quality_policy(QUALITY_POLICY).analysis_provenance
    local_automation = schedule["local_automation"]
    prepare_phase = next(item for item in schedule["cadence"] if item["phase"] == "prepare")

    assert schedule["version"] == "1.3"
    assert local_automation["automation_id"] == "cid-insights"
    assert local_automation["execution_environment"] == "local"
    assert local_automation["at"] == prepare_phase["at"]
    assert schedule["research_budget_per_cycle"] == 5
    assert schedule["coverage_planning_horizons_days"] == [30, 90, 180, 365]
    assert model_meets_minimum_family(
        local_automation["configured_model"],
        provenance_policy.minimum_model_family,
    )

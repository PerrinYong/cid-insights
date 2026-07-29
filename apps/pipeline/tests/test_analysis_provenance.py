from pathlib import Path

from cid_insights.analysis_provenance import analysis_run_meets_provenance_policy
from cid_insights.contracts.files import load_analysis_bundle
from cid_insights.quality import load_quality_policy

ANALYSIS_BUNDLE_FIXTURE = Path("tests/fixtures/analysis-bundle")
QUALITY_POLICY = Path("config/quality/defaults.json")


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

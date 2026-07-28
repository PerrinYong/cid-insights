from pathlib import Path

import pytest
from cid_insights.contracts.analysis import AgentRun, AnalysisBundle, Claim
from cid_insights.contracts.files import load_analysis_bundle
from pydantic import ValidationError

FIXTURE = Path("tests/fixtures/analysis-bundle")


def test_fixture_bundle_is_valid() -> None:
    bundle = load_analysis_bundle(FIXTURE)

    assert bundle.analysis.project_id == "project-demo"
    assert bundle.analysis.quality.evidence_coverage == 1
    assert len(bundle.evidence.evidence) == 2


def test_fact_claim_requires_evidence() -> None:
    with pytest.raises(ValidationError, match="fact claims require"):
        Claim(
            claim_id="claim-missing",
            kind="source_fact",
            statement="A factual statement without evidence.",
            evidence_ids=[],
            confidence=1,
        )


def test_agent_run_rejects_reverse_chronology() -> None:
    valid_run = load_analysis_bundle(FIXTURE).run

    with pytest.raises(ValidationError, match="completed_at must not precede"):
        AgentRun.model_validate(
            {
                **valid_run.model_dump(mode="json"),
                "started_at": "2026-07-28T20:00:00Z",
                "completed_at": "2026-07-28T19:59:59Z",
            }
        )


def test_bundle_requires_analysis_time_inside_run() -> None:
    valid_bundle = load_analysis_bundle(FIXTURE)

    with pytest.raises(ValidationError, match="analyzed_at must fall within"):
        AnalysisBundle.model_validate(
            {
                **valid_bundle.model_dump(mode="json"),
                "analysis": {
                    **valid_bundle.analysis.model_dump(mode="json"),
                    "analyzed_at": "2026-07-28T20:01:00Z",
                },
            }
        )

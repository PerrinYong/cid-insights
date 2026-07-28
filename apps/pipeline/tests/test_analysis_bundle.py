from pathlib import Path

import pytest
from cid_insights.contracts.analysis import Claim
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

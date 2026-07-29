import json
import shutil
from pathlib import Path

import pytest
from cid_insights.contracts.analysis import (
    AgentRun,
    AgentUsage,
    AnalysisBundle,
    Claim,
    ResearchSourceSnapshot,
)
from cid_insights.contracts.files import analysis_bundle_sha256, load_analysis_bundle
from cid_insights.contracts.research import (
    RESEARCH_ATTEMPT_LEDGER_FILENAME,
    ResearchAttempt,
    ResearchAttemptLedger,
    ResearchAttemptOutcome,
)
from pydantic import ValidationError

FIXTURE = Path("tests/fixtures/analysis-bundle")


def test_fixture_bundle_is_valid() -> None:
    bundle = load_analysis_bundle(FIXTURE)

    assert bundle.analysis.project_id == "project-demo"
    assert bundle.analysis.quality.evidence_coverage == 1
    assert len(bundle.evidence.evidence) == 2
    assert bundle.source_snapshots is not None
    assert len(bundle.source_snapshots.snapshots) == 2
    assert analysis_bundle_sha256(FIXTURE) is not None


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


def test_agent_run_1_1_requires_reasoning_effort_without_rewriting_legacy_runs() -> None:
    legacy_run = load_analysis_bundle(FIXTURE).run
    assert legacy_run.schema_version == "1.0"
    assert legacy_run.reasoning_effort is None

    upgraded_run = {
        **legacy_run.model_dump(mode="json"),
        "schema_version": "1.1",
    }
    with pytest.raises(ValidationError, match="requires reasoning_effort"):
        AgentRun.model_validate(upgraded_run)

    validated_run = AgentRun.model_validate(
        {
            **upgraded_run,
            "reasoning_effort": "medium",
        }
    )
    assert validated_run.reasoning_effort == "medium"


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


def test_agent_usage_does_not_invent_unavailable_measurements() -> None:
    with pytest.raises(ValidationError, match="unavailable token measurement"):
        AgentUsage(input_tokens=100)

    with pytest.raises(ValidationError, match="available cost measurement requires"):
        AgentUsage(cost_measurement="estimated")

    with pytest.raises(ValidationError, match="estimated usage requires"):
        AgentUsage(
            token_measurement="estimated",
            total_tokens=1200,
        )

    usage = AgentUsage(
        token_measurement="reported",
        total_tokens=1200,
        cost_measurement="reported",
        cost_usd=0.08,
    )

    assert usage.total_tokens == 1200
    assert usage.cost_usd == 0.08


def test_source_snapshot_path_cannot_escape_analysis_bundle() -> None:
    with pytest.raises(ValidationError):
        ResearchSourceSnapshot(
            snapshot_id="source-escape",
            source_url="https://example.com",
            captured_at="2026-07-29T00:20:00Z",
            content_path="../credentials.txt",
            content_format="plain_text",
            content_sha256="a" * 64,
            byte_count=1,
            truncated=False,
        )


def test_source_snapshot_content_is_covered_by_hash(tmp_path: Path) -> None:
    bundle_directory = tmp_path / "analysis-bundle"
    shutil.copytree(FIXTURE, bundle_directory)
    snapshot_path = bundle_directory / "source-snapshots" / "source-example-repository.txt"
    snapshot_path.write_text("tampered snapshot\n", encoding="utf-8")

    with pytest.raises(ValueError, match="byte_count|content_sha256"):
        load_analysis_bundle(bundle_directory)
    assert analysis_bundle_sha256(bundle_directory) is None


def test_evidence_snapshot_reference_must_resolve(tmp_path: Path) -> None:
    bundle_directory = tmp_path / "analysis-bundle"
    shutil.copytree(FIXTURE, bundle_directory)
    evidence_path = bundle_directory / "evidence.json"
    evidence = json.loads(evidence_path.read_text(encoding="utf-8"))
    evidence["evidence"][0]["source_snapshot_id"] = "source-missing"
    evidence_path.write_text(
        json.dumps(evidence, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    with pytest.raises(ValidationError, match="unresolved source snapshot"):
        load_analysis_bundle(bundle_directory)


def test_successful_research_attempt_ledger_is_validated_and_hashed(
    tmp_path: Path,
) -> None:
    bundle_directory = tmp_path / "analysis-bundle"
    shutil.copytree(FIXTURE, bundle_directory)
    hash_without_attempt_history = analysis_bundle_sha256(bundle_directory)
    agent_run = load_analysis_bundle(bundle_directory).run
    ledger = ResearchAttemptLedger(
        job_id=agent_run.job_id,
        run_id="test-run",
        project_id=agent_run.project_id,
        base_max_attempts=3,
        attempt_timeout_minutes=120,
        attempts=[
            ResearchAttempt(
                attempt_number=1,
                started_at=agent_run.started_at,
                completed_at=agent_run.completed_at,
                outcome=ResearchAttemptOutcome.SUCCESS,
            )
        ],
    )
    ledger_path = bundle_directory / RESEARCH_ATTEMPT_LEDGER_FILENAME
    ledger_path.write_text(ledger.model_dump_json(indent=2) + "\n", encoding="utf-8")

    bundle = load_analysis_bundle(bundle_directory)
    hash_with_attempt_history = analysis_bundle_sha256(bundle_directory)

    assert bundle.research_attempts == ledger
    assert hash_with_attempt_history is not None
    assert hash_with_attempt_history != hash_without_attempt_history

    invalid_ledger = ledger.model_copy(deep=True)
    invalid_ledger.attempts[0].outcome = ResearchAttemptOutcome.FAILED
    invalid_ledger.attempts[0].failure_code = "research_failed"
    invalid_ledger.attempts[0].failure_message = "The research attempt did not complete."
    ledger_path.write_text(
        invalid_ledger.model_dump_json(indent=2) + "\n",
        encoding="utf-8",
    )

    with pytest.raises(ValidationError, match="successful research attempt ledger"):
        load_analysis_bundle(bundle_directory)

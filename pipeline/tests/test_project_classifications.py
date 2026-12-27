import json
from datetime import datetime, timezone
from pathlib import Path

import pytest
from cid_insights.analysis_jobs import analysis_input_fingerprint
from cid_insights.contracts.analysis import AnalysisJob, SourceRecordInput
from cid_insights.project_classifications import ProjectClassification
from cid_insights.workflows.daily import DailyPhase, DailyRunState, create_daily_run_workspace
from cid_insights.workflows.review import process_analysis_outputs
from cid_insights.workflows.run_status import inspect_run_directory


@pytest.fixture
def pending(tmp_path: Path) -> Path:
    run = create_daily_run_workspace(tmp_path / "runs", "example")
    state = DailyRunState(run_id=run.name)
    state.transition(DailyPhase.PREPARED, "Ready")
    (run / "run-state.json").write_text(state.model_dump_json())
    directory = run / "jobs/pending/demo"
    (directory / "output").mkdir(parents=True)
    source = SourceRecordInput(
        name="Demo", description="Mobile tool", developer="Test", source_board="general"
    )
    job = AnalysisJob(
        schema_version="1.4",
        job_id="demo",
        run_id=run.name,
        project_id="project-demo",
        source_record=source,
        source_fingerprint=analysis_input_fingerprint(source),
        reason="project_added",
        research_targets=["upstream_record"],
        taxonomy_version="2026.2",
        output_directory=str(directory / "output"),
        trigger_mode="incremental_change",
        triggered_via="owner_control",
        requested_at=datetime.now(timezone.utc),
        required_model="gpt-6.3-astra",
        required_reasoning_effort="medium",
        required_service_tier="standard",
        analysis_mode="full_research",
    )
    (directory / "analysis-job.json").write_text(job.model_dump_json())
    label = ProjectClassification(
        scope="classification_only",
        project_id=job.project_id,
        project_name=source.name,
        source_fingerprint=job.source_fingerprint,
        taxonomy_version=job.taxonomy_version,
        source_summary="Mobile tool",
        observed_tags={"product_form": ["mobile"]},
        inference="Possible local use",
        inferred_tags={"delivery_mode": ["local_first"]},
        unknown_fields=["pricing"],
    )
    labels = tmp_path / "project-classifications"
    labels.mkdir()
    (labels / "project-demo.json").write_text(label.model_dump_json())
    return directory


def process(run: Path) -> dict:
    return json.loads(
        process_analysis_outputs(
            run_directory=run,
            quality_policy_path=Path("config/quality/defaults.json"),
            taxonomy_path=Path("config/taxonomy/2026.2.json"),
        ).read_bytes()
    )


def test_classification_never_approves_a_bundle(pending: Path) -> None:
    run = pending.parents[2]
    for _ in range(2):
        summary = process(run)
        assert summary["classification_only_count"] == 1
        assert summary["pending_count"] == summary["approved_count"] == 0
        assert not any((run / "validated").iterdir())
        assert (run / "jobs/classified/demo/analysis-job.json").is_file()
        inspection = inspect_run_directory(run)
        assert inspection.actual_job_counts["classification_only"] == 1
        assert inspection.recorded_job_counts["classification_only"] == 1


@pytest.mark.parametrize("file", ["research-attempts.json", "output/draft", "codex-process.json"])
def test_classification_preserves_research(pending: Path, file: str) -> None:
    (pending / file).write_text('{"status":"running"}')
    with pytest.raises(ValueError, match="cannot replace"):
        process(pending.parents[2])
    assert (pending / file).exists()


@pytest.mark.parametrize(
    "field,value",
    [("source_fingerprint", "0" * 64), ("observed_tags", {"product_form": ["invalid"]})],
)
def test_invalid_classification_stays_pending(
    pending: Path, tmp_path: Path, field: str, value: object
) -> None:
    path = tmp_path / "project-classifications/project-demo.json"
    label = json.loads(path.read_bytes())
    label[field] = value
    path.write_text(json.dumps(label))
    with pytest.raises(ValueError, match="source review|Invalid classification"):
        process(pending.parents[2])
    assert pending.exists()

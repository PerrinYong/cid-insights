import json
import shutil
from pathlib import Path

import pytest
from cid_insights.analysis_jobs import analysis_input_fingerprint, source_record_input
from cid_insights.contracts.source import ParsedSourceSnapshot, SourceRecord
from cid_insights.workflows.daily import DailyPhase, DailyRunState
from cid_insights.workflows.publication import publish_daily_run

ANALYSIS_BUNDLE_FIXTURE = Path("tests/fixtures/analysis-bundle")


def _write_json(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def test_publish_run_promotes_validated_data_and_is_restart_safe(
    tmp_path: Path,
) -> None:
    run_directory = tmp_path / "runs" / "run-1"
    parsed_snapshot = ParsedSourceSnapshot(
        source_snapshot_id="source-aaaaaaaaaaaaaaaa",
        source_revision="a" * 40,
        parsed_at="2026-07-29T00:00:00Z",
        detected_project_entry_count=1,
        records=[
            SourceRecord(
                source_record_id="record-deadbeef",
                source_snapshot_id="source-aaaaaaaaaaaaaaaa",
                source_revision="a" * 40,
                source_id="consumer",
                source_path="README.md",
                source_board="general",
                archived_source=False,
                line_start=10,
                line_end=10,
                collected_on="2026-07-29",
                developer_id="developer-deadbeef",
                developer_name="示例开发者",
                developer_links=[],
                project_id="project-deadbeef",
                project_name="示例项目",
                project_url="https://example.com",
                canonical_project_url="https://example.com/",
                project_status="active",
                project_description="示例项目说明",
                more_information_urls=[],
                raw_markdown="* 示例项目",
            )
        ],
    )
    _write_json(
        run_directory / "parsed/source-snapshot.json",
        parsed_snapshot.model_dump(mode="json"),
    )
    state = DailyRunState(run_id="run-1", phase=DailyPhase.AGGREGATING)
    _write_json(run_directory / "run-state.json", state.model_dump(mode="json"))

    validated_directory = (
        run_directory / "validated" / "project-deadbeef" / "analysis-project-deadbeef-20260729"
    )
    shutil.copytree(ANALYSIS_BUNDLE_FIXTURE, validated_directory)
    analysis_path = validated_directory / "project-analysis.json"
    analysis = json.loads(analysis_path.read_text(encoding="utf-8"))
    analysis["project_id"] = "project-deadbeef"
    analysis["analysis_id"] = "analysis-project-deadbeef-20260729"
    _write_json(analysis_path, analysis)
    for filename in ("evidence.json", "agent-run.json"):
        artifact_path = validated_directory / filename
        artifact = json.loads(artifact_path.read_text(encoding="utf-8"))
        artifact["project_id"] = "project-deadbeef"
        if filename == "agent-run.json":
            artifact["source_fingerprint"] = analysis_input_fingerprint(
                source_record_input(parsed_snapshot.records[0])
            )
        _write_json(artifact_path, artifact)

    analysis_root = tmp_path / "analysis-artifacts"
    serving_root = tmp_path / "serving"
    public_data_root = tmp_path / "public-data"
    baseline_path = tmp_path / "current/source-snapshot.json"
    summary_path = publish_daily_run(
        run_directory=run_directory,
        analysis_root=analysis_root,
        serving_root=serving_root,
        public_data_root=public_data_root,
        baseline_path=baseline_path,
        taxonomy_version="2026.1",
        quality_policy_path=Path("config/quality/defaults.json"),
    )

    published_state = DailyRunState.model_validate_json(
        (run_directory / "run-state.json").read_text(encoding="utf-8")
    )
    assert published_state.phase is DailyPhase.COMPLETED
    assert (
        analysis_root
        / "project-deadbeef"
        / "analysis-project-deadbeef-20260729"
        / "project-analysis.json"
    ).is_file()
    assert (
        baseline_path.read_bytes() == (run_directory / "parsed/source-snapshot.json").read_bytes()
    )
    assert (public_data_root / "current.json").is_file()

    repeated_summary_path = publish_daily_run(
        run_directory=run_directory,
        analysis_root=analysis_root,
        serving_root=serving_root,
        public_data_root=public_data_root,
        baseline_path=baseline_path,
        taxonomy_version="2026.1",
        quality_policy_path=Path("config/quality/defaults.json"),
    )
    assert repeated_summary_path == summary_path


def test_publish_run_does_not_advance_an_incomplete_run(tmp_path: Path) -> None:
    run_directory = tmp_path / "runs" / "partial-run"
    state = DailyRunState(run_id="partial-run", phase=DailyPhase.PARTIAL)
    _write_json(run_directory / "run-state.json", state.model_dump(mode="json"))

    with pytest.raises(ValueError, match="resolve pending"):
        publish_daily_run(
            run_directory=run_directory,
            analysis_root=tmp_path / "analysis-artifacts",
            serving_root=tmp_path / "serving",
            public_data_root=tmp_path / "public-data",
            baseline_path=tmp_path / "current/source-snapshot.json",
            taxonomy_version="2026.1",
            quality_policy_path=Path("config/quality/defaults.json"),
        )

    assert not (tmp_path / "current/source-snapshot.json").exists()

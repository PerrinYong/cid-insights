import json
import shutil
from pathlib import Path

import cid_insights.workflows.publication as publication_module
import pytest
from cid_insights.analysis_jobs import analysis_input_fingerprint, source_record_input
from cid_insights.contracts.identity import IdentityReviewReport, IdentityReviewSummary
from cid_insights.contracts.link_health import LinkHealthSnapshot, LinkHealthSummary
from cid_insights.contracts.source import ParsedSourceSnapshot, SourceRecord
from cid_insights.identity_review import project_identity_fingerprint
from cid_insights.workflows.daily import DailyPhase, DailyRunState
from cid_insights.workflows.publication import (
    _promote_validated_analyses,
    publish_daily_run,
)

ANALYSIS_BUNDLE_FIXTURE = Path("tests/fixtures/analysis-bundle")


def _write_json(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def test_analysis_promotion_count_is_stable_when_publication_retries(tmp_path: Path) -> None:
    validated_directory = (
        tmp_path / "validated" / "project-deadbeef" / "analysis-project-deadbeef-20260729"
    )
    shutil.copytree(ANALYSIS_BUNDLE_FIXTURE, validated_directory)
    analysis_root = tmp_path / "analysis-artifacts"

    assert (
        _promote_validated_analyses(
            validated_root=tmp_path / "validated",
            analysis_root=analysis_root,
        )
        == 1
    )
    assert (
        _promote_validated_analyses(
            validated_root=tmp_path / "validated",
            analysis_root=analysis_root,
        )
        == 1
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
    link_health_snapshot = LinkHealthSnapshot(
        snapshot_id="link-health-aaaaaaaaaaaaaaaaaaaa",
        source_snapshot_id=parsed_snapshot.source_snapshot_id,
        source_revision=parsed_snapshot.source_revision,
        policy_version="test",
        project_identity_fingerprint=project_identity_fingerprint(parsed_snapshot),
        generated_at="2026-07-29T01:00:00Z",
        records=[],
        events=[],
        summary=LinkHealthSummary(
            total_project_count=1,
            checked_project_count=0,
            checked_this_run_count=0,
            reachable_project_count=0,
            failing_project_count=0,
            confirmed_unreachable_count=0,
            unsafe_url_count=0,
            check_coverage=0,
        ),
    )
    _write_json(
        run_directory / "quality/link-health/snapshot.json",
        link_health_snapshot.model_dump(mode="json"),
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
    source_snapshots_path = validated_directory / "source-snapshots.json"
    source_snapshots = json.loads(source_snapshots_path.read_text(encoding="utf-8"))
    source_snapshots["project_id"] = "project-deadbeef"
    _write_json(source_snapshots_path, source_snapshots)
    _write_json(
        validated_directory / "review-resolution.json",
        {
            "schema_version": "1.0",
            "job_id": "job-demo",
            "run_id": "run-1",
            "project_id": "project-deadbeef",
            "resolution": "requeue_after_review",
            "reviewer_note": "Corrected an explicit review request.",
            "initial_disposition": "review_required",
            "initial_reasons": ["Agent requested human review."],
            "initial_bundle_sha256": "a" * 64,
            "resolved_bundle_sha256": "b" * 64,
            "content_changed": True,
            "resolved_at": "2026-07-29T00:30:00Z",
        },
    )
    agent_run_path = validated_directory / "agent-run.json"
    agent_run = json.loads(agent_run_path.read_text(encoding="utf-8"))
    review_resolution_path = validated_directory / "review-resolution.json"
    review_resolution = json.loads(review_resolution_path.read_text(encoding="utf-8"))
    review_resolution["job_id"] = agent_run["job_id"]
    _write_json(review_resolution_path, review_resolution)

    analysis_root = tmp_path / "analysis-artifacts"
    serving_root = tmp_path / "serving"
    analytical_root = tmp_path / "analytical"
    public_data_root = tmp_path / "public-data"
    baseline_path = tmp_path / "current/source-snapshot.json"
    link_health_baseline_path = tmp_path / "current/link-health.json"
    summary_path = publish_daily_run(
        run_directory=run_directory,
        analysis_root=analysis_root,
        serving_root=serving_root,
        analytical_root=analytical_root,
        public_data_root=public_data_root,
        baseline_path=baseline_path,
        link_health_baseline_path=link_health_baseline_path,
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
        analysis_root
        / "project-deadbeef"
        / "analysis-project-deadbeef-20260729"
        / "review-resolution.json"
    ).is_file()
    assert (
        analysis_root
        / "project-deadbeef"
        / "analysis-project-deadbeef-20260729"
        / "source-snapshots"
        / "source-example-home.md"
    ).is_file()
    assert (
        baseline_path.read_bytes() == (run_directory / "parsed/source-snapshot.json").read_bytes()
    )
    assert (
        LinkHealthSnapshot.model_validate_json(
            link_health_baseline_path.read_text(encoding="utf-8")
        ).snapshot_id
        == link_health_snapshot.snapshot_id
    )
    assert (public_data_root / "current.json").is_file()
    assert (analytical_root / "current.json").is_file()
    publication_summary = json.loads(summary_path.read_text(encoding="utf-8"))
    analytical_current = json.loads((analytical_root / "current.json").read_text(encoding="utf-8"))
    assert Path(publication_summary["analytical_manifest_path"]) == (
        analytical_root / analytical_current["manifest_path"]
    )

    repeated_summary_path = publish_daily_run(
        run_directory=run_directory,
        analysis_root=analysis_root,
        serving_root=serving_root,
        analytical_root=analytical_root,
        public_data_root=public_data_root,
        baseline_path=baseline_path,
        link_health_baseline_path=link_health_baseline_path,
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


def test_publish_run_does_not_advance_when_analytical_snapshot_fails(
    tmp_path: Path,
    monkeypatch,
) -> None:
    run_directory = tmp_path / "runs" / "analytical-failure"
    parsed_snapshot = ParsedSourceSnapshot(
        source_snapshot_id="source-aaaaaaaaaaaaaaaa",
        source_revision="a" * 40,
        parsed_at="2026-07-29T00:00:00Z",
        detected_project_entry_count=0,
        records=[],
    )
    _write_json(
        run_directory / "parsed/source-snapshot.json",
        parsed_snapshot.model_dump(mode="json"),
    )
    _write_json(
        run_directory / "run-state.json",
        DailyRunState(
            run_id="analytical-failure",
            phase=DailyPhase.AGGREGATING,
        ).model_dump(mode="json"),
    )

    def fail_analytical_snapshot(**_arguments):
        raise ValueError("forced analytical reconciliation failure")

    monkeypatch.setattr(
        publication_module,
        "build_analytical_snapshot",
        fail_analytical_snapshot,
    )
    baseline_path = tmp_path / "current/source-snapshot.json"
    public_data_root = tmp_path / "public-data"

    with pytest.raises(ValueError, match="forced analytical reconciliation"):
        publish_daily_run(
            run_directory=run_directory,
            analysis_root=tmp_path / "analysis-artifacts",
            serving_root=tmp_path / "serving",
            analytical_root=tmp_path / "analytical",
            public_data_root=public_data_root,
            baseline_path=baseline_path,
            taxonomy_version="2026.1",
            quality_policy_path=Path("config/quality/defaults.json"),
        )

    persisted_state = DailyRunState.model_validate_json(
        (run_directory / "run-state.json").read_text(encoding="utf-8")
    )
    assert persisted_state.phase is DailyPhase.AGGREGATING
    assert not baseline_path.exists()
    assert not (public_data_root / "current.json").exists()


def test_publish_run_reuses_compatible_link_health_baseline(
    tmp_path: Path,
) -> None:
    run_directory = tmp_path / "runs" / "backfill-run"
    parsed_snapshot = ParsedSourceSnapshot(
        source_snapshot_id="source-aaaaaaaaaaaaaaaa",
        source_revision="a" * 40,
        parsed_at="2026-07-29T00:00:00Z",
        detected_project_entry_count=0,
        records=[],
    )
    _write_json(
        run_directory / "parsed/source-snapshot.json",
        parsed_snapshot.model_dump(mode="json"),
    )
    _write_json(
        run_directory / "run-state.json",
        DailyRunState(
            run_id="backfill-run",
            phase=DailyPhase.AGGREGATING,
        ).model_dump(mode="json"),
    )
    link_health_baseline_path = tmp_path / "current/link-health.json"
    link_health_snapshot = LinkHealthSnapshot(
        snapshot_id="link-health-aaaaaaaaaaaaaaaaaaaa",
        source_snapshot_id=parsed_snapshot.source_snapshot_id,
        source_revision=parsed_snapshot.source_revision,
        policy_version="test",
        project_identity_fingerprint=project_identity_fingerprint(parsed_snapshot),
        generated_at="2026-07-29T01:00:00Z",
        records=[],
        events=[],
        summary=LinkHealthSummary(
            total_project_count=0,
            checked_project_count=0,
            checked_this_run_count=0,
            reachable_project_count=0,
            failing_project_count=0,
            confirmed_unreachable_count=0,
            unsafe_url_count=0,
            check_coverage=0,
        ),
    )
    _write_json(
        link_health_baseline_path,
        link_health_snapshot.model_dump(mode="json"),
    )
    identity_review_baseline_path = tmp_path / "current/identity-review.json"
    identity_review = IdentityReviewReport(
        source_snapshot_id=parsed_snapshot.source_snapshot_id,
        source_revision=parsed_snapshot.source_revision,
        policy_version="test",
        generated_at="2026-07-29T01:00:00Z",
        summary=IdentityReviewSummary(
            source_record_count=0,
            raw_project_count=0,
            resolved_project_count=0,
            candidate_count=0,
            unresolved_candidate_count=0,
            active_merge_decision_count=0,
            active_keep_separate_decision_count=0,
            source_identity_conflict_count=0,
            resolved_identity_fingerprint=project_identity_fingerprint(parsed_snapshot),
        ),
    )
    _write_json(
        identity_review_baseline_path,
        identity_review.model_dump(mode="json"),
    )

    summary_path = publish_daily_run(
        run_directory=run_directory,
        analysis_root=tmp_path / "analysis-artifacts",
        serving_root=tmp_path / "serving",
        public_data_root=tmp_path / "public-data",
        baseline_path=tmp_path / "current/source-snapshot.json",
        link_health_baseline_path=link_health_baseline_path,
        identity_review_baseline_path=identity_review_baseline_path,
        taxonomy_version="2026.1",
        quality_policy_path=Path("config/quality/defaults.json"),
    )

    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    serving_manifest = json.loads(
        Path(summary["serving_manifest_path"]).read_text(encoding="utf-8")
    )
    data_health_path = Path(summary["serving_manifest_path"]).parent / "data-health.json"
    data_health = json.loads(data_health_path.read_text(encoding="utf-8"))
    assert any(entry["path"] == "data-health.json" for entry in serving_manifest["files"])
    assert data_health["link_health_snapshot_id"] == link_health_snapshot.snapshot_id
    assert summary["identity_review_baseline_path"] == identity_review_baseline_path.as_posix()

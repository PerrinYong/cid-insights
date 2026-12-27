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
    publish_approved_maintenance_analyses,
    publish_daily_run,
)

ANALYSIS_BUNDLE_FIXTURE = Path("tests/fixtures/analysis-bundle")


def _write_json(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def _write_quality_baselines(
    *,
    root: Path,
    parsed_snapshot: ParsedSourceSnapshot,
) -> tuple[Path, Path]:
    project_count = len({record.project_id for record in parsed_snapshot.records})
    link_health_path = root / "link-health.json"
    _write_json(
        link_health_path,
        LinkHealthSnapshot(
            snapshot_id="link-health-aaaaaaaaaaaaaaaaaaaa",
            source_snapshot_id=parsed_snapshot.source_snapshot_id,
            source_revision=parsed_snapshot.source_revision,
            policy_version="test",
            project_identity_fingerprint=project_identity_fingerprint(parsed_snapshot),
            generated_at="2026-07-29T01:00:00Z",
            records=[],
            events=[],
            summary=LinkHealthSummary(
                total_project_count=project_count,
                checked_project_count=0,
                checked_this_run_count=0,
                reachable_project_count=0,
                failing_project_count=0,
                confirmed_unreachable_count=0,
                unsafe_url_count=0,
                check_coverage=0,
            ),
        ).model_dump(mode="json"),
    )
    identity_review_path = root / "identity-review.json"
    _write_json(
        identity_review_path,
        IdentityReviewReport(
            source_snapshot_id=parsed_snapshot.source_snapshot_id,
            source_revision=parsed_snapshot.source_revision,
            policy_version="test",
            generated_at="2026-07-29T01:00:00Z",
            summary=IdentityReviewSummary(
                source_record_count=len(parsed_snapshot.records),
                raw_project_count=project_count,
                resolved_project_count=project_count,
                candidate_count=0,
                unresolved_candidate_count=0,
                active_merge_decision_count=0,
                active_keep_separate_decision_count=0,
                source_identity_conflict_count=0,
                resolved_identity_fingerprint=project_identity_fingerprint(parsed_snapshot),
            ),
        ).model_dump(mode="json"),
    )
    return link_health_path, identity_review_path


def test_analysis_promotion_count_is_stable_when_publication_retries(
    tmp_path: Path, monkeypatch
) -> None:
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
    project = analysis_root / "project-demo"
    assert list(project.iterdir()) == [project / "current"]
    monkeypatch.setattr(shutil, "copytree", lambda *_args, **_kwargs: pytest.fail("recopied"))
    assert (
        _promote_validated_analyses(
            validated_root=tmp_path / "validated",
            analysis_root=analysis_root,
        )
        == 1
    )
    (validated_directory / "project-brief.md").write_text("Changed brief", encoding="utf-8")
    with pytest.raises(FileExistsError, match="conflicting content"):
        _promote_validated_analyses(
            validated_root=tmp_path / "validated",
            analysis_root=analysis_root,
        )


def test_promotion_replaces_current_without_reading_unrelated_projects(tmp_path: Path) -> None:
    root = tmp_path / "analysis-artifacts"
    project = root / "project-demo"
    shutil.copytree(ANALYSIS_BUNDLE_FIXTURE, project / "current")
    _write_json(root / "project-unrelated/current/project-analysis.json", {})
    validated = tmp_path / "validated/project-demo/analysis-updated"
    shutil.copytree(ANALYSIS_BUNDLE_FIXTURE, validated)
    path = validated / "project-analysis.json"
    analysis = json.loads(path.read_text(encoding="utf-8"))
    analysis["analysis_id"] = "analysis-updated"
    _write_json(path, analysis)

    assert (
        _promote_validated_analyses(validated_root=tmp_path / "validated", analysis_root=root) == 1
    )
    assert list(project.iterdir()) == [project / "current"]
    assert (project / "current/project-analysis.json").read_bytes() == path.read_bytes()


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
    formal = analysis_root / "project-deadbeef/current"
    assert (formal / "project-analysis.json").is_file()
    assert (formal / "review-resolution.json").is_file()
    assert (formal / "source-snapshots/source-example-home.md").is_file()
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


def test_daily_publication_rejects_maintenance_runs(tmp_path: Path) -> None:
    run_directory = tmp_path / "runs" / "maintenance-run"
    _write_json(
        run_directory / "run-state.json",
        DailyRunState(
            run_id="maintenance-run",
            phase=DailyPhase.AGGREGATING,
        ).model_dump(mode="json"),
    )
    _write_json(run_directory / "manual-review-summary.json", {"schema_version": "1.0"})
    baseline_path = tmp_path / "current/source-snapshot.json"

    with pytest.raises(ValueError, match="daily publication cannot publish"):
        publish_daily_run(
            run_directory=run_directory,
            analysis_root=tmp_path / "analysis-artifacts",
            serving_root=tmp_path / "serving",
            public_data_root=tmp_path / "public-data",
            baseline_path=baseline_path,
            taxonomy_version="2026.1",
            quality_policy_path=Path("config/quality/defaults.json"),
        )

    assert not baseline_path.exists()


def test_partial_maintenance_publication_preserves_pending_work_and_is_idempotent(
    tmp_path: Path,
) -> None:
    run_directory = tmp_path / "runs" / "maintenance-run"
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
    _write_json(
        run_directory / "run-state.json",
        DailyRunState(
            run_id="maintenance-run",
            phase=DailyPhase.PARTIAL,
        ).model_dump(mode="json"),
    )
    _write_json(run_directory / "manual-review-summary.json", {"schema_version": "1.0"})
    (run_directory / "jobs/completed/job-approved").mkdir(parents=True)
    (run_directory / "jobs/pending/job-pending").mkdir(parents=True)

    validated_directory = (
        run_directory / "validated/project-deadbeef/analysis-project-deadbeef-20260729"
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

    analysis_root = tmp_path / "analysis-artifacts"
    serving_root = tmp_path / "serving"
    analytical_root = tmp_path / "analytical"
    public_data_root = tmp_path / "public-data"
    source_baseline_path = tmp_path / "current/source-snapshot.json"
    baseline_snapshot = parsed_snapshot.model_copy(
        update={
            "source_snapshot_id": "source-bbbbbbbbbbbbbbbb",
            "source_revision": "b" * 40,
            "records": [
                parsed_snapshot.records[0].model_copy(
                    update={
                        "source_snapshot_id": "source-bbbbbbbbbbbbbbbb",
                        "source_revision": "b" * 40,
                    }
                )
            ],
        }
    )
    _write_json(
        source_baseline_path,
        baseline_snapshot.model_dump(mode="json"),
    )
    link_health_baseline_path, identity_review_baseline_path = _write_quality_baselines(
        root=tmp_path / "current",
        parsed_snapshot=baseline_snapshot,
    )
    original_baseline = source_baseline_path.read_bytes()

    summary_path = publish_approved_maintenance_analyses(
        run_directory=run_directory,
        baseline_path=source_baseline_path,
        analysis_root=analysis_root,
        serving_root=serving_root,
        analytical_root=analytical_root,
        public_data_root=public_data_root,
        link_health_baseline_path=link_health_baseline_path,
        identity_review_baseline_path=identity_review_baseline_path,
        taxonomy_version="2026.1",
        quality_policy_path=Path("config/quality/defaults.json"),
    )

    partial_state = DailyRunState.model_validate_json(
        (run_directory / "run-state.json").read_text(encoding="utf-8")
    )
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    first_current = json.loads((public_data_root / "current.json").read_text(encoding="utf-8"))
    assert partial_state.phase is DailyPhase.PARTIAL
    assert (run_directory / "jobs/pending/job-pending").is_dir()
    assert summary["approved_analysis_count"] == 1
    assert summary["pending_analysis_count"] == 1
    assert summary["source_baseline_advanced"] is False
    assert source_baseline_path.read_bytes() == original_baseline
    serving_overview = json.loads(
        (Path(summary["serving_manifest_path"]).parent / "overview.json").read_text(
            encoding="utf-8"
        )
    )
    assert serving_overview["meta"]["source_revision"] == baseline_snapshot.source_revision

    repeated_summary_path = publish_approved_maintenance_analyses(
        run_directory=run_directory,
        baseline_path=source_baseline_path,
        analysis_root=analysis_root,
        serving_root=serving_root,
        analytical_root=analytical_root,
        public_data_root=public_data_root,
        link_health_baseline_path=link_health_baseline_path,
        identity_review_baseline_path=identity_review_baseline_path,
        taxonomy_version="2026.1",
        quality_policy_path=Path("config/quality/defaults.json"),
    )
    repeated_current = json.loads((public_data_root / "current.json").read_text(encoding="utf-8"))
    assert repeated_summary_path == summary_path
    assert repeated_current["data_version"] == first_current["data_version"]

    shutil.rmtree(run_directory / "jobs/pending/job-pending")
    _write_json(
        run_directory / "run-state.json",
        DailyRunState(
            run_id="maintenance-run",
            phase=DailyPhase.AGGREGATING,
        ).model_dump(mode="json"),
    )
    completed_summary_path = publish_approved_maintenance_analyses(
        run_directory=run_directory,
        baseline_path=source_baseline_path,
        analysis_root=analysis_root,
        serving_root=serving_root,
        analytical_root=analytical_root,
        public_data_root=public_data_root,
        link_health_baseline_path=link_health_baseline_path,
        identity_review_baseline_path=identity_review_baseline_path,
        taxonomy_version="2026.1",
        quality_policy_path=Path("config/quality/defaults.json"),
    )
    completed_summary = json.loads(completed_summary_path.read_text(encoding="utf-8"))
    completed_state = DailyRunState.model_validate_json(
        (run_directory / "run-state.json").read_text(encoding="utf-8")
    )
    completed_overview = json.loads(
        (Path(completed_summary["serving_manifest_path"]).parent / "overview.json").read_text(
            encoding="utf-8"
        )
    )
    assert completed_summary_path.name == "maintenance-publication-summary.json"
    assert completed_summary["pending_analysis_count"] == 0
    assert completed_summary["source_baseline_advanced"] is False
    assert completed_summary["run_completed"] is True
    assert completed_state.phase is DailyPhase.COMPLETED
    assert source_baseline_path.read_bytes() == original_baseline
    assert completed_overview["meta"]["source_revision"] == baseline_snapshot.source_revision


def _prepare_maintenance_quality_guard_test(
    *,
    tmp_path: Path,
) -> tuple[Path, Path, ParsedSourceSnapshot]:
    run_directory = tmp_path / "runs" / "maintenance-quality-guard"
    _write_json(
        run_directory / "run-state.json",
        DailyRunState(
            run_id="maintenance-quality-guard",
            phase=DailyPhase.AGGREGATING,
        ).model_dump(mode="json"),
    )
    _write_json(run_directory / "backfill-summary.json", {"schema_version": "1.0"})
    (run_directory / "jobs/completed/job-approved").mkdir(parents=True)
    shutil.copytree(
        ANALYSIS_BUNDLE_FIXTURE,
        run_directory / "validated" / "project-deadbeef" / "analysis-project-deadbeef-20260729",
    )
    parsed_snapshot = ParsedSourceSnapshot(
        source_snapshot_id="source-aaaaaaaaaaaaaaaa",
        source_revision="a" * 40,
        parsed_at="2026-07-29T00:00:00Z",
        detected_project_entry_count=0,
        records=[],
    )
    baseline_path = tmp_path / "current/source-snapshot.json"
    _write_json(baseline_path, parsed_snapshot.model_dump(mode="json"))
    return run_directory, baseline_path, parsed_snapshot


def test_maintenance_publication_rejects_missing_link_health_baseline(
    tmp_path: Path,
) -> None:
    run_directory, baseline_path, _parsed_snapshot = _prepare_maintenance_quality_guard_test(
        tmp_path=tmp_path
    )
    analysis_root = tmp_path / "analysis-artifacts"
    public_data_root = tmp_path / "public-data"

    with pytest.raises(ValueError, match="requires a link health snapshot"):
        publish_approved_maintenance_analyses(
            run_directory=run_directory,
            baseline_path=baseline_path,
            analysis_root=analysis_root,
            serving_root=tmp_path / "serving",
            public_data_root=public_data_root,
            link_health_baseline_path=tmp_path / "current/missing-link-health.json",
            identity_review_baseline_path=tmp_path / "current/missing-identity-review.json",
            taxonomy_version="2026.1",
            quality_policy_path=Path("config/quality/defaults.json"),
        )

    assert not analysis_root.exists()
    assert not (public_data_root / "current.json").exists()


def test_maintenance_publication_rejects_missing_identity_review_baseline(
    tmp_path: Path,
) -> None:
    run_directory, baseline_path, parsed_snapshot = _prepare_maintenance_quality_guard_test(
        tmp_path=tmp_path
    )
    link_health_path, identity_review_path = _write_quality_baselines(
        root=tmp_path / "current",
        parsed_snapshot=parsed_snapshot,
    )
    identity_review_path.unlink()
    analysis_root = tmp_path / "analysis-artifacts"
    public_data_root = tmp_path / "public-data"

    with pytest.raises(ValueError, match="requires an identity review"):
        publish_approved_maintenance_analyses(
            run_directory=run_directory,
            baseline_path=baseline_path,
            analysis_root=analysis_root,
            serving_root=tmp_path / "serving",
            public_data_root=public_data_root,
            link_health_baseline_path=link_health_path,
            identity_review_baseline_path=identity_review_path,
            taxonomy_version="2026.1",
            quality_policy_path=Path("config/quality/defaults.json"),
        )

    assert not analysis_root.exists()
    assert not (public_data_root / "current.json").exists()


def test_partial_maintenance_publication_requires_every_approved_bundle(
    tmp_path: Path,
) -> None:
    run_directory = tmp_path / "runs" / "maintenance-run"
    _write_json(
        run_directory / "run-state.json",
        DailyRunState(
            run_id="maintenance-run",
            phase=DailyPhase.PARTIAL,
        ).model_dump(mode="json"),
    )
    _write_json(run_directory / "backfill-summary.json", {"schema_version": "1.0"})
    (run_directory / "jobs/completed/job-approved").mkdir(parents=True)
    (run_directory / "jobs/pending/job-pending").mkdir(parents=True)

    with pytest.raises(ValueError, match="approved maintenance jobs and validated analyses"):
        publish_approved_maintenance_analyses(
            run_directory=run_directory,
            baseline_path=tmp_path / "current/source-snapshot.json",
            analysis_root=tmp_path / "analysis-artifacts",
            serving_root=tmp_path / "serving",
            public_data_root=tmp_path / "public-data",
            taxonomy_version="2026.1",
            quality_policy_path=Path("config/quality/defaults.json"),
        )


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

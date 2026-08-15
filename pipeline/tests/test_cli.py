import json
import shutil
import sys
from pathlib import Path

import cid_insights.cli as cli_module
import pytest
from cid_insights.cli import main
from cid_insights.contracts.analysis import AnalysisJob, SourceRecordInput
from cid_insights.workflows.daily import DailyPhase, DailyRunState, create_daily_run_workspace

ANALYSIS_BUNDLE_FIXTURE = Path("tests/fixtures/analysis-bundle")


def test_prepare_and_publish_commands_route_identity_paths_to_correct_workflows(
    monkeypatch,
    capsys,
    tmp_path: Path,
) -> None:
    prepare_arguments = {}
    publish_arguments = {}

    def fake_prepare(**arguments):
        prepare_arguments.update(arguments)
        return tmp_path / "prepared-summary.json"

    def fake_publish(**arguments):
        publish_arguments.update(arguments)
        return tmp_path / "publication-summary.json"

    monkeypatch.setattr(cli_module, "prepare_daily_run", fake_prepare)
    monkeypatch.setattr(cli_module, "publish_daily_run", fake_publish)
    identity_policy_path = tmp_path / "project-decisions.json"
    identity_review_path = tmp_path / "identity-review.json"
    analytical_root = tmp_path / "analytical"

    monkeypatch.setattr(
        sys,
        "argv",
        [
            "cid-insights",
            "prepare-run",
            "--run-id",
            "test-run",
            "--identity-decisions",
            str(identity_policy_path),
            "--skip-link-health",
        ],
    )
    main()
    capsys.readouterr()

    monkeypatch.setattr(
        sys,
        "argv",
        [
            "cid-insights",
            "publish-run",
            "--run-directory",
            str(tmp_path / "run"),
            "--identity-review-baseline",
            str(identity_review_path),
            "--analytical-root",
            str(analytical_root),
        ],
    )
    main()

    assert prepare_arguments["identity_policy_path"] == identity_policy_path
    assert "identity_review_baseline_path" not in prepare_arguments
    assert publish_arguments["identity_review_baseline_path"] == identity_review_path
    assert publish_arguments["analytical_root"] == analytical_root


def test_prepare_review_command_routes_selected_projects(
    monkeypatch,
    capsys,
    tmp_path: Path,
) -> None:
    captured_arguments = {}

    def fake_prepare_review(**arguments):
        captured_arguments.update(arguments)
        return tmp_path / "manual-review-summary.json"

    monkeypatch.setattr(cli_module, "prepare_manual_review_run", fake_prepare_review)
    baseline_path = tmp_path / "source-snapshot.json"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "cid-insights",
            "prepare-review",
            "--run-id",
            "quality-repair",
            "--baseline",
            str(baseline_path),
            "--project-id",
            "project-a",
            "--project-id",
            "project-b",
        ],
    )

    main()

    assert captured_arguments == {
        "runs_root": Path("data/runs"),
        "run_id": "quality-repair",
        "baseline_path": baseline_path,
        "taxonomy_version": "2026.2",
        "project_ids": ["project-a", "project-b"],
        "analysis_root": Path("data/analysis-artifacts"),
        "quality_policy_path": Path("config/quality/defaults.json"),
        "triggered_via": "pipeline_cli",
    }
    assert Path(capsys.readouterr().out.strip()) == (tmp_path / "manual-review-summary.json")


def test_validate_bundle_command_keeps_public_output(monkeypatch, capsys) -> None:
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "cid-insights",
            "validate-bundle",
            "--directory",
            str(ANALYSIS_BUNDLE_FIXTURE),
        ],
    )

    main()

    assert capsys.readouterr().out == "valid bundle: project-demo\n"


def test_build_analytical_command_routes_versioned_paths(
    monkeypatch,
    capsys,
    tmp_path: Path,
) -> None:
    captured_arguments = {}

    def fake_build(**arguments):
        captured_arguments.update(arguments)
        return tmp_path / "analytical/data-test/manifest.json"

    monkeypatch.setattr(cli_module, "build_analytical_snapshot", fake_build)
    serving_manifest = tmp_path / "serving/data-test/manifest.json"
    output_root = tmp_path / "analytical"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "cid-insights",
            "build-analytical",
            "--serving-manifest",
            str(serving_manifest),
            "--output",
            str(output_root),
        ],
    )

    main()

    assert captured_arguments == {
        "serving_manifest_path": serving_manifest,
        "output_root": output_root,
    }
    assert Path(capsys.readouterr().out.strip()) == (
        tmp_path / "analytical/data-test/manifest.json"
    )


def test_render_readme_summary_command_routes_paths_and_check_mode(
    monkeypatch,
    capsys,
    tmp_path: Path,
) -> None:
    captured_arguments = {}

    def fake_synchronize(**arguments):
        captured_arguments.update(arguments)
        return "unchanged"

    monkeypatch.setattr(cli_module, "synchronize_readme_summary", fake_synchronize)
    public_data_root = tmp_path / "public-data"
    readme_path = tmp_path / "README.md"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "cid-insights",
            "render-readme-summary",
            "--public-data-root",
            str(public_data_root),
            "--readme",
            str(readme_path),
            "--check",
        ],
    )

    main()

    assert captured_arguments == {
        "public_data_root": public_data_root,
        "readme_path": readme_path,
        "check": True,
    }
    assert capsys.readouterr().out == f"verified README summary: {readme_path}\n"


def test_render_owner_status_command_routes_paths_and_check_mode(
    monkeypatch,
    capsys,
    tmp_path: Path,
) -> None:
    captured_arguments = {}

    def fake_synchronize(**arguments):
        captured_arguments.update(arguments)
        return "unchanged"

    monkeypatch.setattr(cli_module, "synchronize_owner_status", fake_synchronize)
    public_data_root = tmp_path / "public-data"
    document_path = tmp_path / "current-state.md"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "cid-insights",
            "render-owner-status",
            "--public-data-root",
            str(public_data_root),
            "--document",
            str(document_path),
            "--check",
        ],
    )

    main()

    assert captured_arguments == {
        "public_data_root": public_data_root,
        "document_path": document_path,
        "check": True,
    }
    assert capsys.readouterr().out == (f"verified Owner status summary: {document_path}\n")


def test_validate_bundle_command_rejects_content_drift(
    monkeypatch,
    capsys,
    tmp_path: Path,
) -> None:
    bundle_directory = tmp_path / "analysis-bundle"
    shutil.copytree(ANALYSIS_BUNDLE_FIXTURE, bundle_directory)
    brief_path = bundle_directory / "project-brief.md"
    brief_path.write_text(
        brief_path.read_text(encoding="utf-8").replace(
            "结构化项目研究工作流",
            "一次性自由文本回答",
            1,
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "cid-insights",
            "validate-bundle",
            "--directory",
            str(bundle_directory),
        ],
    )

    with pytest.raises(SystemExit) as exit_error:
        main()

    assert exit_error.value.code == 1
    assert "one-sentence summary differs" in capsys.readouterr().err


def test_validate_bundle_command_enforces_analysis_job_snapshot_requirement(
    monkeypatch,
    capsys,
    tmp_path: Path,
) -> None:
    bundle_directory = tmp_path / "legacy-analysis-bundle"
    shutil.copytree(ANALYSIS_BUNDLE_FIXTURE, bundle_directory)
    evidence_path = bundle_directory / "evidence.json"
    evidence = json.loads(evidence_path.read_text(encoding="utf-8"))
    evidence["schema_version"] = "1.0"
    for evidence_item in evidence["evidence"]:
        evidence_item.pop("source_snapshot_id")
    evidence_path.write_text(
        json.dumps(evidence, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    (bundle_directory / "source-snapshots.json").unlink()
    shutil.rmtree(bundle_directory / "source-snapshots")
    job = AnalysisJob(
        job_id="20260729-project-demo",
        run_id="test-run",
        project_id="project-demo",
        source_fingerprint="a" * 64,
        reason="historical_backfill",
        source_record=SourceRecordInput(
            name="示例项目",
            description="用于测试的合成项目",
            developer="示例开发者",
            project_url="https://example.com",
            source_board="general",
        ),
        research_targets=["upstream_record"],
        evidence_snapshot_requirement="required",
        taxonomy_version="2026.1",
        output_directory=bundle_directory.as_posix(),
    )
    job_path = tmp_path / "analysis-job.json"
    job_path.write_text(job.model_dump_json(indent=2) + "\n", encoding="utf-8")
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "cid-insights",
            "validate-bundle",
            "--directory",
            str(bundle_directory),
            "--job",
            str(job_path),
        ],
    )

    with pytest.raises(SystemExit) as exit_error:
        main()

    assert exit_error.value.code == 1
    assert "requires Evidence 1.1 and source snapshots" in capsys.readouterr().err


def test_validate_bundle_command_rejects_uncontrolled_taxonomy_before_finalize(
    monkeypatch,
    capsys,
    tmp_path: Path,
) -> None:
    bundle_directory = tmp_path / "analysis-bundle"
    shutil.copytree(ANALYSIS_BUNDLE_FIXTURE, bundle_directory)
    analysis_path = bundle_directory / "project-analysis.json"
    analysis = json.loads(analysis_path.read_text(encoding="utf-8"))
    analysis["taxonomy"]["primary_jtbd"] = "invented_task"
    analysis_path.write_text(
        json.dumps(analysis, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    job = AnalysisJob(
        job_id="20260729-project-demo",
        run_id="test-run",
        project_id="project-demo",
        source_fingerprint="a" * 64,
        reason="historical_backfill",
        source_record=SourceRecordInput(
            name="示例项目",
            description="用于测试的合成项目",
            developer="示例开发者",
            project_url="https://example.com",
            source_board="general",
        ),
        research_targets=["upstream_record"],
        required_schema="project-analysis-2.2",
        evidence_snapshot_requirement="optional",
        taxonomy_version="2026.2",
        output_directory=bundle_directory.as_posix(),
    )
    job_path = tmp_path / "analysis-job.json"
    job_path.write_text(job.model_dump_json(indent=2) + "\n", encoding="utf-8")
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "cid-insights",
            "validate-bundle",
            "--directory",
            str(bundle_directory),
            "--job",
            str(job_path),
        ],
    )

    with pytest.raises(SystemExit) as exit_error:
        main()

    assert exit_error.value.code == 1
    assert "Uncontrolled Job To Be Done: invented_task" in capsys.readouterr().err


def test_validate_bundle_command_rejects_review_only_uncontrolled_technology(
    monkeypatch,
    capsys,
    tmp_path: Path,
) -> None:
    bundle_directory = tmp_path / "analysis-bundle"
    shutil.copytree(ANALYSIS_BUNDLE_FIXTURE, bundle_directory)
    analysis_path = bundle_directory / "project-analysis.json"
    analysis = json.loads(analysis_path.read_text(encoding="utf-8"))
    analysis["taxonomy"]["technology_tags"] = ["csharp"]
    analysis_path.write_text(
        json.dumps(analysis, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    job = AnalysisJob(
        job_id="20260729-project-demo",
        run_id="test-run",
        project_id="project-demo",
        source_fingerprint="a" * 64,
        reason="historical_backfill",
        source_record=SourceRecordInput(
            name="示例项目",
            description="用于测试的合成项目",
            developer="示例开发者",
            project_url="https://example.com",
            source_board="general",
        ),
        research_targets=["upstream_record"],
        required_schema="project-analysis-2.2",
        evidence_snapshot_requirement="optional",
        taxonomy_version="2026.2",
        output_directory=bundle_directory.as_posix(),
    )
    job_path = tmp_path / "analysis-job.json"
    job_path.write_text(job.model_dump_json(indent=2) + "\n", encoding="utf-8")
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "cid-insights",
            "validate-bundle",
            "--directory",
            str(bundle_directory),
            "--job",
            str(job_path),
        ],
    )

    with pytest.raises(SystemExit) as exit_error:
        main()

    assert exit_error.value.code == 1
    assert "Uncontrolled technology values: csharp" in capsys.readouterr().err


def test_export_schemas_command_keeps_public_filenames(
    monkeypatch,
    capsys,
    tmp_path: Path,
) -> None:
    output_directory = tmp_path / "schemas"
    monkeypatch.setattr(
        sys,
        "argv",
        ["cid-insights", "export-schemas", "--output", str(output_directory)],
    )

    main()

    expected_filenames = {
        "agent-run.schema.json",
        "macro-agent-run.schema.json",
        "macro-evidence-map.schema.json",
        "macro-insight-job.schema.json",
        "macro-insight-report.schema.json",
        "analysis-job.schema.json",
        "analysis-execution.schema.json",
        "content-quality-self-review.schema.json",
        "evidence.schema.json",
        "project-analysis.schema.json",
        "source-manifest.schema.json",
        "upstream-snapshot.schema.json",
        "parsed-source-snapshot.schema.json",
        "change-set.schema.json",
        "project-identity-policy.schema.json",
        "identity-review.schema.json",
        "link-health-policy.schema.json",
        "link-health-snapshot.schema.json",
        "review-decision.schema.json",
        "review-resolution.schema.json",
        "overview.schema.json",
        "presentation.schema.json",
        "presentation-coverage.schema.json",
        "presentation-coverage-summary.schema.json",
        "analytics.schema.json",
        "research-analytics.schema.json",
        "analysis-health.schema.json",
        "data-health.schema.json",
        "version-history.schema.json",
        "project-index.schema.json",
        "project-detail.schema.json",
        "reports.schema.json",
        "research-attempts.schema.json",
        "research-source-snapshots.schema.json",
        "serving-manifest.schema.json",
        "analytical-snapshot-manifest.schema.json",
    }
    assert {path.name for path in output_directory.iterdir()} == expected_filenames
    output_lines = capsys.readouterr().out.splitlines()
    assert len(output_lines) == len(expected_filenames)


def test_inspect_runs_command_outputs_machine_readable_recovery_status(
    monkeypatch,
    capsys,
    tmp_path: Path,
) -> None:
    runs_root = tmp_path / "runs"
    run_directory = create_daily_run_workspace(runs_root, "2026-07-29")
    (run_directory / "prepared-summary.json").write_text("{}\n", encoding="utf-8")
    state = DailyRunState(run_id="2026-07-29", phase=DailyPhase.AGGREGATING)
    (run_directory / "run-state.json").write_text(
        state.model_dump_json(indent=2) + "\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "cid-insights",
            "inspect-runs",
            "--root",
            str(runs_root),
            "--active-only",
        ],
    )

    main()

    report = json.loads(capsys.readouterr().out)
    assert report["selected_active_run_id"] == "2026-07-29"
    assert report["runs"][0]["recommended_action"] == "publish"


def test_inspect_coverage_command_routes_only_supported_paths(
    monkeypatch,
    capsys,
    tmp_path: Path,
) -> None:
    captured_arguments = {}

    class CoverageReport:
        def model_dump_json(self, *, indent: int) -> str:
            assert indent == 2
            return '{"coverage_complete": false}'

    def fake_inspect(**arguments):
        captured_arguments.update(arguments)
        return CoverageReport()

    monkeypatch.setattr(cli_module, "inspect_analysis_coverage", fake_inspect)
    baseline_path = tmp_path / "source-snapshot.json"
    analysis_root = tmp_path / "analysis-artifacts"
    runs_root = tmp_path / "runs"
    quality_policy_path = tmp_path / "quality.json"
    schedule_path = tmp_path / "schedule.json"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "cid-insights",
            "inspect-coverage",
            "--baseline",
            str(baseline_path),
            "--analysis-root",
            str(analysis_root),
            "--runs-root",
            str(runs_root),
            "--quality-policy",
            str(quality_policy_path),
            "--schedule",
            str(schedule_path),
        ],
    )

    main()

    assert captured_arguments == {
        "baseline_path": baseline_path,
        "analysis_root": analysis_root,
        "runs_root": runs_root,
        "quality_policy_path": quality_policy_path,
        "schedule_path": schedule_path,
    }
    assert capsys.readouterr().out == '{"coverage_complete": false}\n'


def test_render_review_workspace_command_routes_local_paths(
    monkeypatch,
    capsys,
    tmp_path: Path,
) -> None:
    captured_arguments = {}

    def fake_write(**arguments):
        captured_arguments.update(arguments)
        return arguments["output_path"]

    monkeypatch.setattr(cli_module, "write_owner_review_workspace", fake_write)
    runs_root = tmp_path / "runs"
    output_path = tmp_path / "owner" / "review-workspace.html"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "cid-insights",
            "render-review-workspace",
            "--runs-root",
            str(runs_root),
            "--output",
            str(output_path),
        ],
    )

    main()

    assert captured_arguments == {
        "runs_root": runs_root,
        "output_path": output_path,
    }
    assert Path(capsys.readouterr().out.strip()) == output_path

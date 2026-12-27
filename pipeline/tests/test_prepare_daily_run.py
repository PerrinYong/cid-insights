import json
import shutil
import subprocess
from datetime import date
from pathlib import Path

import cid_insights.workflows.daily as daily_workflow
import pytest
from cid_insights.analysis_jobs import analysis_input_fingerprint, source_record_input
from cid_insights.contracts.analysis import AgentRun, AnalysisJob
from cid_insights.contracts.files import required_analysis_bundle_filenames
from cid_insights.contracts.link_health import LinkHealthPolicy, LinkProbeResult
from cid_insights.contracts.source import PreparedRunSummary, SourceRecord
from cid_insights.workflows.daily import (
    BackfillRunSummary,
    DailyPhase,
    DailyRunState,
    ManualReviewRunSummary,
    bootstrap_source_baseline,
    prepare_backfill_run,
    prepare_content_quality_refresh_run,
    prepare_daily_run,
    prepare_manual_review_run,
)

FIXTURE_ROOT = Path("tests/fixtures/upstream-sample")
ANALYSIS_BUNDLE_FIXTURE = Path("tests/fixtures/analysis-bundle")
QUALITY_POLICY_PATH = Path(__file__).resolve().parents[2] / "config" / "quality" / "defaults.json"


@pytest.mark.parametrize(
    "relative_path",
    [
        "pending/job/output/project-analysis.json",
        "pending/job/research-attempts.json",
        "validated/job/analysis-job.json",
        "failed/job/analysis-job.json",
    ],
)
def test_reprepare_refuses_started_or_processed_jobs(tmp_path: Path, relative_path: str) -> None:
    target = tmp_path / "jobs" / relative_path
    target.parent.mkdir(parents=True)
    target.write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="cannot re-prepare"):
        daily_workflow._check_daily_reprepare_is_unstarted(tmp_path)
    assert target.read_text(encoding="utf-8") == "{}"


def test_reprepare_allows_only_unstarted_pending_jobs(tmp_path: Path) -> None:
    target = tmp_path / "jobs/pending/job/analysis-job.json"
    target.parent.mkdir(parents=True)
    target.write_text("{}", encoding="utf-8")
    (target.parent / "output").mkdir()
    daily_workflow._check_daily_reprepare_is_unstarted(tmp_path)


def _write_analysis_run(
    analysis_root: Path,
    record: SourceRecord,
    *,
    model: str = "gpt-5.6",
    source_fingerprint: str | None = None,
    analysis_schema_version: str = "2.2",
) -> None:
    run_directory = analysis_root / record.project_id / "analysis-existing"
    shutil.copytree(ANALYSIS_BUNDLE_FIXTURE, run_directory)
    for filename in (
        "project-analysis.json",
        "evidence.json",
        "source-snapshots.json",
        "agent-run.json",
    ):
        path = run_directory / filename
        path.write_text(
            path.read_text(encoding="utf-8").replace(
                "project-demo",
                record.project_id,
            ),
            encoding="utf-8",
        )
    run_path = run_directory / "agent-run.json"
    run = AgentRun.model_validate_json(run_path.read_text(encoding="utf-8"))
    run.model = model
    run.analysis_schema_version = analysis_schema_version
    run.source_fingerprint = source_fingerprint or analysis_input_fingerprint(
        source_record_input(record)
    )
    run_path.write_text(
        run.model_dump_json(indent=2) + "\n",
        encoding="utf-8",
    )
    analysis_path = run_directory / "project-analysis.json"
    analysis_payload = json.loads(analysis_path.read_text(encoding="utf-8"))
    analysis_payload["schema_version"] = analysis_schema_version
    analysis_path.write_text(
        json.dumps(analysis_payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def _git(repository: Path, *arguments: str) -> None:
    subprocess.run(
        ["git", "-C", str(repository), *arguments],
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )


def _create_source_repository(tmp_path: Path) -> tuple[Path, Path]:
    repository = tmp_path / "upstream"
    shutil.copytree(FIXTURE_ROOT, repository)
    _git(repository, "init", "-b", "master")
    _git(repository, "config", "user.email", "tests@example.com")
    _git(repository, "config", "user.name", "CID Insights Tests")
    _git(repository, "add", ".")
    _git(repository, "commit", "-m", "fixture")

    manifest_path = tmp_path / "sources.json"
    manifest_path.write_text(
        json.dumps(
            {
                "schema_version": "1.0",
                "repository": "fixture/upstream",
                "branch": "master",
                "sources": [
                    {
                        "id": "consumer",
                        "path": "README.md",
                        "audience": "general",
                        "archived": False,
                    },
                    {
                        "id": "programmer",
                        "path": "pages/README-Programmer-Edition.md",
                        "audience": "developer",
                        "archived": False,
                    },
                    {
                        "id": "game",
                        "path": "pages/README-Game.md",
                        "audience": "game",
                        "archived": False,
                    },
                    {
                        "id": "archive_2018_2020",
                        "path": "pages/README-2018-2020.md",
                        "audience": "general",
                        "archived": True,
                    },
                ],
            }
        ),
        encoding="utf-8",
    )
    return repository, manifest_path


def _prepare(
    *,
    runs_root: Path,
    run_id: str,
    repository: Path,
    manifest_path: Path,
    baseline_path: Path | None = None,
) -> PreparedRunSummary:
    summary_path = prepare_daily_run(
        runs_root=runs_root,
        analysis_root=runs_root.parent / "analysis-artifacts",
        run_id=run_id,
        source_manifest_path=manifest_path,
        taxonomy_version="2026.1",
        baseline_path=baseline_path,
        local_repository=repository,
    )
    return PreparedRunSummary.model_validate_json(summary_path.read_text(encoding="utf-8"))


def test_frozen_upstream_reuses_checked_files_without_network(tmp_path: Path) -> None:
    repository, manifest = _create_source_repository(tmp_path)
    runs = tmp_path / "runs"
    first = _prepare(runs_root=runs, run_id="first", repository=repository, manifest_path=manifest)
    frozen = next((runs / "first/input/source-snapshots").iterdir())
    arguments = dict(
        runs_root=tmp_path / "fresh",
        run_id="frozen",
        source_manifest_path=manifest,
        taxonomy_version="2026.1",
        frozen_source=frozen,
        analysis_root=tmp_path / "analysis-artifacts",
    )
    result = prepare_daily_run(**arguments)
    assert (
        PreparedRunSummary.model_validate_json(result.read_bytes()).source_revision
        == first.source_revision
    )
    target = result.parent / "input/source-snapshots" / frozen.name
    assert (target / "files/README.md").samefile(frozen / "files/README.md")
    (frozen / "files/README.md").write_text("modified", encoding="utf-8")
    with pytest.raises(ValueError, match="byte count|checksum"):
        prepare_daily_run(**arguments)


def test_reprepare_archives_unstarted_queue_before_replacing_it(tmp_path: Path) -> None:
    repository, manifest_path = _create_source_repository(tmp_path)
    runs_root = tmp_path / "runs"
    arguments = dict(
        runs_root=runs_root, run_id="repair", repository=repository, manifest_path=manifest_path
    )
    first = _prepare(**arguments)
    pending = runs_root / "repair/jobs/pending"
    obsolete = pending / "obsolete/analysis-job.json"
    obsolete.parent.mkdir()
    obsolete.write_text("{}", encoding="utf-8")
    second = _prepare(**arguments)
    assert second.analysis_job_count == first.analysis_job_count
    assert len(list(pending.iterdir())) == second.analysis_job_count
    assert not obsolete.exists()
    archived = list(
        (runs_root / "repair/logs").glob("reprepared-pending-*/pending/obsolete/analysis-job.json")
    )
    assert len(archived) == 1
    assert archived[0].read_text(encoding="utf-8") == "{}"


def test_prepare_run_is_incremental_and_creates_only_changed_project_jobs(
    tmp_path: Path,
) -> None:
    repository, manifest_path = _create_source_repository(tmp_path)
    runs_root = tmp_path / "runs"

    initial = _prepare(
        runs_root=runs_root,
        run_id="initial",
        repository=repository,
        manifest_path=manifest_path,
    )
    initial_baseline = runs_root / "initial" / "parsed" / "source-snapshot.json"

    assert initial.detected_project_entry_count == 8
    assert initial.record_count == 6
    assert initial.analysis_job_count == 6
    assert initial.baseline_error_count is None
    assert initial.new_error_count is None
    assert initial.resolved_error_count is None
    first_job_path = next((runs_root / "initial" / "jobs" / "pending").glob("*/analysis-job.json"))
    first_job = json.loads(first_job_path.read_text(encoding="utf-8"))
    assert first_job["output_directory"].startswith((runs_root / "initial").as_posix())
    assert first_job["schema_version"] == "1.4"
    assert first_job["analysis_mode"] == "full_research"
    assert first_job["required_model"] == "gpt-6.3-astra"
    assert first_job["required_reasoning_effort"] == "medium"
    assert first_job["required_service_tier"] == "standard"
    assert first_job["trigger_mode"] == "incremental_change"
    assert first_job["triggered_via"] == "pipeline_cli"
    assert first_job["requested_at"]
    assert first_job["required_schema"] == "project-analysis-2.2"
    assert first_job["prompt_version"] == "project-research-2.18"
    assert first_job["evidence_snapshot_requirement"] == "required"

    repeated = _prepare(
        runs_root=runs_root,
        run_id="repeated",
        repository=repository,
        manifest_path=manifest_path,
        baseline_path=initial_baseline,
    )

    assert repeated.change_count == 0
    assert repeated.analysis_job_count == 0
    assert repeated.baseline_error_count == 1
    assert repeated.error_count == 1
    assert repeated.new_error_count == 0
    assert repeated.resolved_error_count == 0

    for run_id in ("initial", "repeated"):
        state_path = runs_root / run_id / "run-state.json"
        state = DailyRunState.model_validate_json(state_path.read_text(encoding="utf-8"))
        state.phase = DailyPhase.COMPLETED
        state_path.write_text(state.model_dump_json(indent=2) + "\n", encoding="utf-8")

    readme_path = repository / "README.md"
    readme_path.write_text(
        readme_path.read_text(encoding="utf-8").replace(
            "本地文件处理工具",
            "本地批量文件处理工具",
        ),
        encoding="utf-8",
    )
    _git(repository, "add", "README.md")
    _git(repository, "commit", "-m", "material description update")

    changed = _prepare(
        runs_root=runs_root,
        run_id="changed",
        repository=repository,
        manifest_path=manifest_path,
        baseline_path=initial_baseline,
    )
    change_set = json.loads(
        (runs_root / "changed" / "change-events" / "change-set.json").read_text(encoding="utf-8")
    )

    assert changed.analysis_job_count == 1
    assert {change["kind"] for change in change_set["changes"]} == {"material_description_changed"}


def test_content_quality_refresh_stages_current_analysis_as_read_only_input(
    tmp_path: Path,
) -> None:
    repository, manifest_path = _create_source_repository(tmp_path)
    runs_root = tmp_path / "runs"
    initial = _prepare(
        runs_root=runs_root,
        run_id="initial-refresh-source",
        repository=repository,
        manifest_path=manifest_path,
    )
    baseline_path = Path(initial.parsed_snapshot_path)
    baseline = json.loads(baseline_path.read_text(encoding="utf-8"))
    record = SourceRecord.model_validate(baseline["records"][0])
    initial_state_path = runs_root / "initial-refresh-source" / "run-state.json"
    initial_state = DailyRunState.model_validate_json(
        initial_state_path.read_text(encoding="utf-8")
    )
    initial_state.phase = DailyPhase.COMPLETED
    initial_state_path.write_text(initial_state.model_dump_json(indent=2) + "\n", encoding="utf-8")
    analysis_root = tmp_path / "analysis-artifacts"
    _write_analysis_run(analysis_root, record)

    summary_path = prepare_content_quality_refresh_run(
        runs_root=runs_root,
        run_id="content-refresh-one",
        baseline_path=baseline_path,
        taxonomy_version="2026.2",
        project_id=record.project_id,
        analysis_root=analysis_root,
        quality_policy_path=QUALITY_POLICY_PATH,
        triggered_via="owner_control",
    )

    summary = ManualReviewRunSummary.model_validate_json(summary_path.read_text(encoding="utf-8"))
    job_path = next(
        (runs_root / "content-refresh-one" / "jobs" / "pending").glob("*/analysis-job.json")
    )
    job = json.loads(job_path.read_text(encoding="utf-8"))
    job_contract = AnalysisJob.model_validate(job)
    prior_root = job_path.parent / "input" / "prior-analysis"
    anchor_template = json.loads(
        (job_path.parent / "input" / "prior-anchor-resolutions.json").read_text(encoding="utf-8")
    )

    assert summary.analysis_job_count == 1
    assert job["schema_version"] == "1.8"
    assert job["prior_semantic_anchors"]
    assert any(
        anchor["prior_path"].startswith("product_model.core_capabilities")
        for anchor in job["prior_semantic_anchors"]
    )
    assert [item["anchor_id"] for item in anchor_template["prior_anchor_resolutions"]] == [
        item["anchor_id"] for item in job["prior_semantic_anchors"]
    ]
    assert all(item["disposition"] is None for item in anchor_template["prior_anchor_resolutions"])
    assert all(item["new_paths"] == [] for item in anchor_template["prior_anchor_resolutions"])
    assert all(
        item["note"].startswith("UNRESOLVED:")
        for item in anchor_template["prior_anchor_resolutions"]
    )
    assert job["reason"] == "content_quality_refresh"
    assert job["trigger_mode"] == "content_quality_refresh"
    assert job["analysis_mode"] == "content_quality_refresh"
    assert job["schema_version"] == "1.8"
    assert job["required_content_quality_policy"] == "content-quality-refresh-1.7"
    assert job["prompt_version"] == "project-research-2.18"
    assert job["required_analysis_id"].startswith(f"analysis-{job['project_id']}-")
    assert job["prior_analysis"]["schema_version"] == "2.2"
    assert "content-quality-self-review.json" in required_analysis_bundle_filenames(job_contract)
    assert (prior_root / "project-analysis.json").is_file()
    assert (job_path.parent / "output" / "project-analysis.json").is_file()


def test_content_quality_refresh_uses_campaign_frozen_baseline_without_corpus_scan(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repository, manifest_path = _create_source_repository(tmp_path)
    runs_root = tmp_path / "runs"
    initial = _prepare(
        runs_root=runs_root,
        run_id="initial-fast-refresh-source",
        repository=repository,
        manifest_path=manifest_path,
    )
    baseline_path = Path(initial.parsed_snapshot_path)
    baseline = json.loads(baseline_path.read_text(encoding="utf-8"))
    record = SourceRecord.model_validate(baseline["records"][0])
    initial_state_path = runs_root / "initial-fast-refresh-source" / "run-state.json"
    initial_state = DailyRunState.model_validate_json(
        initial_state_path.read_text(encoding="utf-8")
    )
    initial_state.phase = DailyPhase.COMPLETED
    initial_state_path.write_text(
        initial_state.model_dump_json(indent=2) + "\n",
        encoding="utf-8",
    )
    analysis_root = tmp_path / "analysis-artifacts"
    _write_analysis_run(analysis_root, record)
    frozen_baseline = analysis_root / record.project_id / "analysis-existing"

    def reject_full_scan(*_args: object, **_kwargs: object) -> object:
        raise AssertionError("campaign fast path must not scan the full corpus")

    monkeypatch.setattr(
        daily_workflow,
        "load_latest_eligible_analysis_directories",
        reject_full_scan,
    )
    monkeypatch.setattr(
        daily_workflow,
        "load_content_quality_refresh_baseline_directories",
        reject_full_scan,
    )

    summary_path = prepare_content_quality_refresh_run(
        runs_root=runs_root,
        run_id="content-refresh-fast",
        baseline_path=baseline_path,
        taxonomy_version="2026.2",
        project_id=record.project_id,
        analysis_root=analysis_root,
        quality_policy_path=QUALITY_POLICY_PATH,
        triggered_via="owner_control",
        refresh_baseline_directory=frozen_baseline,
    )

    summary = ManualReviewRunSummary.model_validate_json(summary_path.read_text(encoding="utf-8"))
    assert summary.analysis_job_count == 1
    job_path = next(
        (runs_root / "content-refresh-fast" / "jobs" / "pending").glob("*/analysis-job.json")
    )
    job = AnalysisJob.model_validate_json(job_path.read_text(encoding="utf-8"))
    assert job.prior_analysis is not None
    baseline_analysis_id = json.loads(
        (frozen_baseline / "project-analysis.json").read_text(encoding="utf-8")
    )["analysis_id"]
    assert job.prior_analysis.analysis_id == baseline_analysis_id


def test_content_quality_refresh_requeues_current_prompt_bundle_that_fails_current_checks(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repository, manifest_path = _create_source_repository(tmp_path)
    runs_root = tmp_path / "runs"
    initial = _prepare(
        runs_root=runs_root,
        run_id="initial-invalid-current-source",
        repository=repository,
        manifest_path=manifest_path,
    )
    baseline_path = Path(initial.parsed_snapshot_path)
    baseline = json.loads(baseline_path.read_text(encoding="utf-8"))
    record = SourceRecord.model_validate(baseline["records"][0])
    initial_state_path = runs_root / "initial-invalid-current-source" / "run-state.json"
    initial_state = DailyRunState.model_validate_json(
        initial_state_path.read_text(encoding="utf-8")
    )
    initial_state.phase = DailyPhase.COMPLETED
    initial_state_path.write_text(
        initial_state.model_dump_json(indent=2) + "\n",
        encoding="utf-8",
    )
    analysis_root = tmp_path / "analysis-artifacts"
    _write_analysis_run(analysis_root, record)
    frozen_baseline = analysis_root / record.project_id / "analysis-existing"
    run_path = frozen_baseline / "agent-run.json"
    run = AgentRun.model_validate_json(run_path.read_text(encoding="utf-8"))
    run.prompt_version = "project-research-2.18"
    run_path.write_text(run.model_dump_json(indent=2) + "\n", encoding="utf-8")

    original_review = daily_workflow.review_analysis_bundle

    def assert_current_contract(**kwargs):
        assert kwargs["enforce_current_refresh_contract"] is True
        return original_review(**kwargs)

    monkeypatch.setattr(daily_workflow, "review_analysis_bundle", assert_current_contract)

    summary_path = prepare_content_quality_refresh_run(
        runs_root=runs_root,
        run_id="content-refresh-invalid-current",
        baseline_path=baseline_path,
        taxonomy_version="2026.2",
        project_id=record.project_id,
        analysis_root=analysis_root,
        quality_policy_path=QUALITY_POLICY_PATH,
        triggered_via="owner_control",
        refresh_baseline_directory=frozen_baseline,
    )

    summary = ManualReviewRunSummary.model_validate_json(summary_path.read_text(encoding="utf-8"))
    assert summary.analysis_job_count == 1
    assert summary.skipped_analyzed_project_ids == []


def test_prepare_run_rejects_completed_run_id_before_writing(tmp_path: Path) -> None:
    repository, manifest_path = _create_source_repository(tmp_path)
    runs_root = tmp_path / "runs"
    run_directory = runs_root / "completed"
    run_directory.mkdir(parents=True)
    state = DailyRunState(
        run_id="completed",
        phase=DailyPhase.COMPLETED,
    )
    state_path = run_directory / "run-state.json"
    state_path.write_text(state.model_dump_json(indent=2) + "\n", encoding="utf-8")
    summary_path = run_directory / "prepared-summary.json"
    summary_path.write_text('{"preserve": true}\n', encoding="utf-8")

    files_before = {
        path.relative_to(run_directory): path.read_bytes()
        for path in run_directory.rglob("*")
        if path.is_file()
    }

    with pytest.raises(ValueError, match="already completed; use a new run_id"):
        prepare_daily_run(
            runs_root=runs_root,
            analysis_root=tmp_path / "analysis-artifacts",
            run_id="completed",
            source_manifest_path=manifest_path,
            taxonomy_version="2026.1",
            local_repository=repository,
        )

    files_after = {
        path.relative_to(run_directory): path.read_bytes()
        for path in run_directory.rglob("*")
        if path.is_file()
    }
    assert files_after == files_before


def test_daily_change_queue_skips_active_and_already_analyzed_projects(
    tmp_path: Path,
) -> None:
    repository, manifest_path = _create_source_repository(tmp_path)
    runs_root = tmp_path / "runs"
    baseline_path = tmp_path / "current/source-snapshot.json"
    bootstrap_source_baseline(
        baseline_path=baseline_path,
        source_manifest_path=manifest_path,
        local_repository=repository,
    )
    readme_path = repository / "README.md"
    readme_path.write_text(
        readme_path.read_text(encoding="utf-8").replace(
            "本地文件处理工具",
            "本地批量文件处理工具",
        ),
        encoding="utf-8",
    )
    _git(repository, "add", "README.md")
    _git(repository, "commit", "-m", "changed project")

    probe_summary_path = prepare_daily_run(
        runs_root=runs_root,
        run_id="probe",
        source_manifest_path=manifest_path,
        taxonomy_version="2026.1",
        baseline_path=baseline_path,
        local_repository=repository,
        analysis_root=tmp_path / "analysis-artifacts",
        quality_policy_path=QUALITY_POLICY_PATH,
    )
    probe_summary = PreparedRunSummary.model_validate_json(
        probe_summary_path.read_text(encoding="utf-8")
    )
    assert probe_summary.analysis_job_count == 1

    queued_summary_path = prepare_daily_run(
        runs_root=runs_root,
        run_id="queued-skip",
        source_manifest_path=manifest_path,
        taxonomy_version="2026.1",
        baseline_path=baseline_path,
        local_repository=repository,
        analysis_root=tmp_path / "analysis-artifacts",
        quality_policy_path=QUALITY_POLICY_PATH,
    )
    queued_summary = PreparedRunSummary.model_validate_json(
        queued_summary_path.read_text(encoding="utf-8")
    )
    assert queued_summary.analysis_job_count == 0
    assert queued_summary.skipped_queued_project_count == 1

    probe_state_path = runs_root / "probe/run-state.json"
    probe_state = DailyRunState.model_validate_json(probe_state_path.read_text(encoding="utf-8"))
    probe_state.phase = DailyPhase.COMPLETED
    probe_state_path.write_text(
        probe_state.model_dump_json(indent=2) + "\n",
        encoding="utf-8",
    )
    queued_state_path = runs_root / "queued-skip/run-state.json"
    queued_state = DailyRunState.model_validate_json(queued_state_path.read_text(encoding="utf-8"))
    queued_state.phase = DailyPhase.COMPLETED
    queued_state_path.write_text(
        queued_state.model_dump_json(indent=2) + "\n",
        encoding="utf-8",
    )
    changed_snapshot = json.loads(
        (runs_root / "probe/parsed/source-snapshot.json").read_text(encoding="utf-8")
    )
    changed_record = next(
        SourceRecord.model_validate(record)
        for record in changed_snapshot["records"]
        if record["project_description"].startswith("本地批量文件处理工具")
    )
    analysis_root = tmp_path / "analysis-artifacts"
    _write_analysis_run(analysis_root, changed_record)

    analyzed_summary_path = prepare_daily_run(
        runs_root=runs_root,
        run_id="analyzed-skip",
        source_manifest_path=manifest_path,
        taxonomy_version="2026.1",
        baseline_path=baseline_path,
        local_repository=repository,
        analysis_root=analysis_root,
        quality_policy_path=QUALITY_POLICY_PATH,
    )
    analyzed_summary = PreparedRunSummary.model_validate_json(
        analyzed_summary_path.read_text(encoding="utf-8")
    )
    assert analyzed_summary.analysis_job_count == 0
    assert analyzed_summary.skipped_analyzed_project_count == 1


def test_prepare_run_reports_new_and_resolved_parse_errors_against_baseline(
    tmp_path: Path,
) -> None:
    repository, manifest_path = _create_source_repository(tmp_path)
    runs_root = tmp_path / "runs"
    initial = _prepare(
        runs_root=runs_root,
        run_id="baseline",
        repository=repository,
        manifest_path=manifest_path,
    )
    baseline_path = runs_root / "baseline" / "parsed" / "source-snapshot.json"
    assert initial.error_count == 1

    programmer_path = repository / "pages" / "README-Programmer-Edition.md"
    programmer_path.write_text(
        "\n" + programmer_path.read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    _git(repository, "add", "pages/README-Programmer-Edition.md")
    _git(repository, "commit", "-m", "shift source line numbers")

    line_shifted = _prepare(
        runs_root=runs_root,
        run_id="line-shifted",
        repository=repository,
        manifest_path=manifest_path,
        baseline_path=baseline_path,
    )

    assert line_shifted.error_count == 1
    assert line_shifted.new_error_count == 0
    assert line_shifted.resolved_error_count == 0

    readme_path = repository / "README.md"
    readme_path.write_text(
        readme_path.read_text(encoding="utf-8")
        + "\n* :white_check_mark: another-invalid-project.example：新的非法条目\n",
        encoding="utf-8",
    )
    _git(repository, "add", "README.md")
    _git(repository, "commit", "-m", "add invalid project entry")

    new_error = _prepare(
        runs_root=runs_root,
        run_id="new-error",
        repository=repository,
        manifest_path=manifest_path,
        baseline_path=baseline_path,
    )

    assert new_error.baseline_error_count == 1
    assert new_error.error_count == 2
    assert new_error.new_error_count == 1
    assert new_error.resolved_error_count == 0

    programmer_path.write_text(
        programmer_path.read_text(encoding="utf-8").replace(
            "unlinked-project.example",
            "[Recovered Project](https://recovered.example.org)",
        ),
        encoding="utf-8",
    )
    readme_path.write_text(
        readme_path.read_text(encoding="utf-8").replace(
            "\n* :white_check_mark: another-invalid-project.example：新的非法条目\n",
            "\n",
        ),
        encoding="utf-8",
    )
    _git(repository, "add", "README.md", "pages/README-Programmer-Edition.md")
    _git(repository, "commit", "-m", "resolve invalid project entries")

    resolved_error = _prepare(
        runs_root=runs_root,
        run_id="resolved-error",
        repository=repository,
        manifest_path=manifest_path,
        baseline_path=baseline_path,
    )

    assert resolved_error.baseline_error_count == 1
    assert resolved_error.error_count == 0
    assert resolved_error.new_error_count == 0
    assert resolved_error.resolved_error_count == 1


def test_prepare_run_performs_bounded_link_checks_without_creating_false_changes(
    tmp_path: Path,
) -> None:
    repository, manifest_path = _create_source_repository(tmp_path)
    baseline_path = tmp_path / "current" / "source-snapshot.json"
    bootstrap_source_baseline(
        baseline_path=baseline_path,
        source_manifest_path=manifest_path,
        local_repository=repository,
    )
    policy_path = tmp_path / "link-health.json"
    policy_path.write_text(
        json.dumps(
            {
                "version": "test",
                "maximum_checks_per_run": 2,
                "concurrency": 1,
                "timeout_seconds": 1,
                "confirmation_failures": 2,
                "healthy_recheck_hours": 168,
                "confirmed_recheck_hours": 24,
            }
        ),
        encoding="utf-8",
    )

    def healthy_probe(_url: str, _policy: LinkHealthPolicy) -> LinkProbeResult:
        return LinkProbeResult(
            status="healthy",
            status_code=200,
            response_time_ms=5,
        )

    summary_path = prepare_daily_run(
        runs_root=tmp_path / "runs",
        analysis_root=tmp_path / "analysis-artifacts",
        run_id="link-health",
        source_manifest_path=manifest_path,
        taxonomy_version="2026.1",
        baseline_path=baseline_path,
        link_health_policy_path=policy_path,
        link_health_baseline_path=tmp_path / "current" / "link-health.json",
        link_probe=healthy_probe,
        local_repository=repository,
    )
    summary = PreparedRunSummary.model_validate_json(summary_path.read_text(encoding="utf-8"))

    assert summary.link_check_count == 2
    assert summary.confirmed_unreachable_count == 0
    assert summary.newly_confirmed_unreachable_count == 0
    assert summary.change_count == 0
    assert summary.analysis_job_count == 0
    assert (
        tmp_path / "runs" / "link-health" / "quality" / "link-health" / "snapshot.json"
    ).is_file()


def test_prepare_run_distinguishes_new_link_confirmations_from_total(
    tmp_path: Path,
) -> None:
    repository, manifest_path = _create_source_repository(tmp_path)
    baseline_path = tmp_path / "current" / "source-snapshot.json"
    link_health_baseline_path = tmp_path / "current" / "link-health.json"
    bootstrap_source_baseline(
        baseline_path=baseline_path,
        source_manifest_path=manifest_path,
        local_repository=repository,
    )
    policy_path = tmp_path / "link-health-policy.json"
    policy_path.write_text(
        json.dumps(
            {
                "version": "confirmation-test",
                "maximum_checks_per_run": 10,
                "concurrency": 1,
                "timeout_seconds": 1,
                "maximum_attempts_per_check": 1,
                "confirmation_failures": 2,
                "maximum_new_confirmations_per_run": 10,
                "healthy_recheck_hours": 1,
                "confirmed_recheck_hours": 1,
            }
        ),
        encoding="utf-8",
    )

    def failing_probe(_url: str, _policy: LinkHealthPolicy) -> LinkProbeResult:
        return LinkProbeResult(
            status="unreachable",
            status_code=404,
            response_time_ms=5,
            error_kind="http_error",
            error_message="not found",
        )

    def prepare_with_link_health(run_id: str) -> PreparedRunSummary:
        summary_path = prepare_daily_run(
            runs_root=tmp_path / "runs",
            analysis_root=tmp_path / "analysis-artifacts",
            run_id=run_id,
            source_manifest_path=manifest_path,
            taxonomy_version="2026.1",
            baseline_path=baseline_path,
            link_health_policy_path=policy_path,
            link_health_baseline_path=link_health_baseline_path,
            link_probe=failing_probe,
            local_repository=repository,
        )
        return PreparedRunSummary.model_validate_json(summary_path.read_text(encoding="utf-8"))

    def backdate_link_health_snapshot(run_id: str) -> None:
        snapshot_path = tmp_path / "runs" / run_id / "quality" / "link-health" / "snapshot.json"
        snapshot = json.loads(snapshot_path.read_text(encoding="utf-8"))
        for record in snapshot["records"]:
            record["checked_at"] = "2026-07-27T00:00:00Z"
        link_health_baseline_path.parent.mkdir(parents=True, exist_ok=True)
        link_health_baseline_path.write_text(
            json.dumps(snapshot, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    first = prepare_with_link_health("first-failure")
    assert first.confirmed_unreachable_count == 0
    assert first.newly_confirmed_unreachable_count == 0
    checked_project_count = first.link_check_count
    assert checked_project_count > 1
    backdate_link_health_snapshot("first-failure")

    second = prepare_with_link_health("new-confirmation")
    assert second.confirmed_unreachable_count == checked_project_count
    assert second.newly_confirmed_unreachable_count == checked_project_count
    backdate_link_health_snapshot("new-confirmation")

    third = prepare_with_link_health("existing-confirmation")
    assert third.confirmed_unreachable_count == checked_project_count
    assert third.newly_confirmed_unreachable_count == 0


def test_bootstrap_baseline_is_idempotent_and_requires_force_to_replace(
    tmp_path: Path,
) -> None:
    repository, manifest_path = _create_source_repository(tmp_path)
    baseline_path = tmp_path / "current" / "source-snapshot.json"

    assert (
        bootstrap_source_baseline(
            baseline_path=baseline_path,
            source_manifest_path=manifest_path,
            local_repository=repository,
        )
        == baseline_path
    )
    initial = json.loads(baseline_path.read_text(encoding="utf-8"))

    readme_path = repository / "README.md"
    readme_path.write_text(
        readme_path.read_text(encoding="utf-8").replace(
            "本地文件处理工具",
            "本地批量文件处理工具",
        ),
        encoding="utf-8",
    )
    _git(repository, "add", "README.md")
    _git(repository, "commit", "-m", "change after baseline")

    bootstrap_source_baseline(
        baseline_path=baseline_path,
        source_manifest_path=manifest_path,
        local_repository=repository,
    )
    assert json.loads(baseline_path.read_text(encoding="utf-8")) == initial

    bootstrap_source_baseline(
        baseline_path=baseline_path,
        source_manifest_path=manifest_path,
        local_repository=repository,
        force=True,
    )
    replacement = json.loads(baseline_path.read_text(encoding="utf-8"))
    assert replacement["source_revision"] != initial["source_revision"]


def test_backfill_queue_is_bounded_and_skips_analyzed_or_already_queued_projects(
    tmp_path: Path,
) -> None:
    repository, manifest_path = _create_source_repository(tmp_path)
    baseline_path = tmp_path / "current" / "source-snapshot.json"
    bootstrap_source_baseline(
        baseline_path=baseline_path,
        source_manifest_path=manifest_path,
        local_repository=repository,
    )
    baseline = json.loads(baseline_path.read_text(encoding="utf-8"))
    analyzed_record = SourceRecord.model_validate(baseline["records"][0])
    analyzed_project_id = analyzed_record.project_id
    analysis_root = tmp_path / "analysis-artifacts"
    _write_analysis_run(analysis_root, analyzed_record)
    runs_root = tmp_path / "runs"

    first_summary_path = prepare_backfill_run(
        runs_root=runs_root,
        run_id="backfill-1",
        baseline_path=baseline_path,
        analysis_root=analysis_root,
        quality_policy_path=QUALITY_POLICY_PATH,
        taxonomy_version="2026.1",
        limit=2,
    )
    first_summary = BackfillRunSummary.model_validate_json(
        first_summary_path.read_text(encoding="utf-8")
    )
    first_project_ids = {
        json.loads(job_path.read_text(encoding="utf-8"))["project_id"]
        for job_path in (runs_root / "backfill-1" / "jobs" / "pending").glob("*/analysis-job.json")
    }

    second_summary_path = prepare_backfill_run(
        runs_root=runs_root,
        run_id="backfill-2",
        baseline_path=baseline_path,
        analysis_root=analysis_root,
        quality_policy_path=QUALITY_POLICY_PATH,
        taxonomy_version="2026.1",
        limit=2,
    )
    second_summary = BackfillRunSummary.model_validate_json(
        second_summary_path.read_text(encoding="utf-8")
    )
    second_project_ids = {
        json.loads(job_path.read_text(encoding="utf-8"))["project_id"]
        for job_path in (runs_root / "backfill-2" / "jobs" / "pending").glob("*/analysis-job.json")
    }

    assert first_summary.analysis_job_count == 2
    assert first_summary.requested_limit == 2
    assert first_summary.selection_strategy == "recent_first"
    assert first_summary.candidate_project_count == 5
    assert first_summary.total_unanalyzed_count == 5
    assert first_summary.skipped_outside_window_count == 0
    assert analyzed_project_id not in first_project_ids
    assert second_summary.analysis_job_count == 2
    assert first_project_ids.isdisjoint(second_project_ids)
    assert second_summary.skipped_queued_count == 2


def test_backfill_reselects_formal_analysis_below_the_model_policy(
    tmp_path: Path,
) -> None:
    repository, manifest_path = _create_source_repository(tmp_path)
    baseline_path = tmp_path / "current" / "source-snapshot.json"
    bootstrap_source_baseline(
        baseline_path=baseline_path,
        source_manifest_path=manifest_path,
        local_repository=repository,
    )
    baseline = json.loads(baseline_path.read_text(encoding="utf-8"))
    ineligible_record = SourceRecord.model_validate(baseline["records"][0])
    ineligible_project_id = ineligible_record.project_id
    analysis_root = tmp_path / "analysis-artifacts"
    _write_analysis_run(analysis_root, ineligible_record, model="gpt-5")

    prepare_backfill_run(
        runs_root=tmp_path / "runs",
        run_id="replace-old-model",
        baseline_path=baseline_path,
        analysis_root=analysis_root,
        quality_policy_path=QUALITY_POLICY_PATH,
        taxonomy_version="2026.1",
        limit=10,
        selection_strategy="stable_sample",
    )
    selected_project_ids = {
        json.loads(job_path.read_text(encoding="utf-8"))["project_id"]
        for job_path in (tmp_path / "runs" / "replace-old-model" / "jobs" / "pending").glob(
            "*/analysis-job.json"
        )
    }

    assert ineligible_project_id in selected_project_ids


def test_backfill_prioritizes_and_seeds_legacy_perspective_upgrades(
    tmp_path: Path,
) -> None:
    repository, manifest_path = _create_source_repository(tmp_path)
    baseline_path = tmp_path / "current" / "source-snapshot.json"
    bootstrap_source_baseline(
        baseline_path=baseline_path,
        source_manifest_path=manifest_path,
        local_repository=repository,
    )
    baseline = json.loads(baseline_path.read_text(encoding="utf-8"))
    records = list(map(SourceRecord.model_validate, baseline["records"]))
    legacy_record = records[-1]
    analysis_root = tmp_path / "analysis-artifacts"
    _write_analysis_run(
        analysis_root,
        legacy_record,
        analysis_schema_version="2.1",
    )

    summary_path = prepare_backfill_run(
        runs_root=tmp_path / "runs",
        run_id="upgrade-perspectives",
        baseline_path=baseline_path,
        analysis_root=analysis_root,
        quality_policy_path=QUALITY_POLICY_PATH,
        taxonomy_version="2026.2",
        limit=1,
        selection_strategy="stable_sample",
    )
    summary = BackfillRunSummary.model_validate_json(summary_path.read_text(encoding="utf-8"))
    job_path = next(
        (tmp_path / "runs/upgrade-perspectives/jobs/pending").glob("*/analysis-job.json")
    )
    job = json.loads(job_path.read_text(encoding="utf-8"))
    job_directory = job_path.parent

    assert summary.perspective_upgrade_job_count == 1
    assert summary.full_research_job_count == 0
    assert job["project_id"] == legacy_record.project_id
    assert job["reason"] == "perspective_upgrade"
    assert job["analysis_mode"] == "perspective_upgrade"
    assert job["prior_analysis"]["schema_version"] == "2.1"
    assert (job_directory / "input/prior-analysis/project-analysis.json").is_file()
    assert (job_directory / "output/project-analysis.json").is_file()
    assert (job_directory / "output/evidence.json").is_file()
    assert not (job_directory / "output/agent-run.json").exists()


def test_backfill_reselects_formal_analysis_with_stale_source_input(
    tmp_path: Path,
) -> None:
    repository, manifest_path = _create_source_repository(tmp_path)
    baseline_path = tmp_path / "current" / "source-snapshot.json"
    bootstrap_source_baseline(
        baseline_path=baseline_path,
        source_manifest_path=manifest_path,
        local_repository=repository,
    )
    baseline = json.loads(baseline_path.read_text(encoding="utf-8"))
    stale_record = SourceRecord.model_validate(baseline["records"][0])
    analysis_root = tmp_path / "analysis-artifacts"
    _write_analysis_run(
        analysis_root,
        stale_record,
        source_fingerprint="f" * 64,
    )

    prepare_backfill_run(
        runs_root=tmp_path / "runs",
        run_id="replace-stale-analysis",
        baseline_path=baseline_path,
        analysis_root=analysis_root,
        quality_policy_path=QUALITY_POLICY_PATH,
        taxonomy_version="2026.1",
        limit=10,
        selection_strategy="stable_sample",
    )
    selected_project_ids = {
        json.loads(job_path.read_text(encoding="utf-8"))["project_id"]
        for job_path in (tmp_path / "runs" / "replace-stale-analysis" / "jobs" / "pending").glob(
            "*/analysis-job.json"
        )
    }

    assert stale_record.project_id in selected_project_ids


def test_manual_review_queue_targets_existing_projects_and_is_idempotent(
    tmp_path: Path,
) -> None:
    repository, manifest_path = _create_source_repository(tmp_path)
    baseline_path = tmp_path / "current" / "source-snapshot.json"
    bootstrap_source_baseline(
        baseline_path=baseline_path,
        source_manifest_path=manifest_path,
        local_repository=repository,
    )
    baseline = json.loads(baseline_path.read_text(encoding="utf-8"))
    requested_project_ids = sorted({record["project_id"] for record in baseline["records"]})[:2]
    runs_root = tmp_path / "runs"

    summary_path = prepare_manual_review_run(
        runs_root=runs_root,
        run_id="manual-review",
        baseline_path=baseline_path,
        taxonomy_version="2026.1",
        project_ids=[requested_project_ids[1], *requested_project_ids],
        analysis_root=tmp_path / "analysis-artifacts",
        quality_policy_path=QUALITY_POLICY_PATH,
    )
    repeated_summary_path = prepare_manual_review_run(
        runs_root=runs_root,
        run_id="manual-review",
        baseline_path=baseline_path,
        taxonomy_version="2026.1",
        project_ids=requested_project_ids,
        analysis_root=tmp_path / "analysis-artifacts",
        quality_policy_path=QUALITY_POLICY_PATH,
    )
    summary = ManualReviewRunSummary.model_validate_json(summary_path.read_text(encoding="utf-8"))
    jobs = [
        json.loads(job_path.read_text(encoding="utf-8"))
        for job_path in (runs_root / "manual-review" / "jobs/pending").glob("*/analysis-job.json")
    ]

    assert repeated_summary_path == summary_path
    assert summary.requested_project_ids == requested_project_ids
    assert summary.selected_project_count == 2
    assert summary.analysis_job_count == 2
    assert {job["project_id"] for job in jobs} == set(requested_project_ids)
    assert {job["reason"] for job in jobs} == {"manual_review"}
    assert {job["trigger_mode"] for job in jobs} == {"specified_projects"}
    assert all(job["evidence_snapshot_requirement"] == "required" for job in jobs)

    with pytest.raises(ValueError, match="different projects"):
        prepare_manual_review_run(
            runs_root=runs_root,
            run_id="manual-review",
            baseline_path=baseline_path,
            taxonomy_version="2026.1",
            project_ids=[requested_project_ids[0]],
            analysis_root=tmp_path / "analysis-artifacts",
            quality_policy_path=QUALITY_POLICY_PATH,
        )


def test_selected_project_queue_skips_current_formal_analysis(
    tmp_path: Path,
) -> None:
    repository, manifest_path = _create_source_repository(tmp_path)
    baseline_path = tmp_path / "current" / "source-snapshot.json"
    bootstrap_source_baseline(
        baseline_path=baseline_path,
        source_manifest_path=manifest_path,
        local_repository=repository,
    )
    baseline = json.loads(baseline_path.read_text(encoding="utf-8"))
    records = {
        record.project_id: record
        for record in map(SourceRecord.model_validate, baseline["records"])
    }
    requested_project_ids = sorted(records)[:2]
    analysis_root = tmp_path / "analysis-artifacts"
    _write_analysis_run(analysis_root, records[requested_project_ids[0]])

    summary_path = prepare_manual_review_run(
        runs_root=tmp_path / "runs",
        run_id="specified-projects",
        baseline_path=baseline_path,
        taxonomy_version="2026.1",
        project_ids=requested_project_ids,
        analysis_root=analysis_root,
        quality_policy_path=QUALITY_POLICY_PATH,
        triggered_via="owner_control",
    )
    summary = ManualReviewRunSummary.model_validate_json(summary_path.read_text(encoding="utf-8"))
    jobs = [
        json.loads(path.read_text(encoding="utf-8"))
        for path in (tmp_path / "runs/specified-projects/jobs/pending").glob("*/analysis-job.json")
    ]

    assert summary.skipped_analyzed_project_ids == [requested_project_ids[0]]
    assert summary.selected_project_count == 1
    assert summary.analysis_job_count == 1
    assert {job["project_id"] for job in jobs} == {requested_project_ids[1]}
    assert {job["triggered_via"] for job in jobs} == {"owner_control"}


def test_backfill_queue_can_target_a_collection_date_window(tmp_path: Path) -> None:
    repository, manifest_path = _create_source_repository(tmp_path)
    baseline_path = tmp_path / "current" / "source-snapshot.json"
    bootstrap_source_baseline(
        baseline_path=baseline_path,
        source_manifest_path=manifest_path,
        local_repository=repository,
    )

    summary_path = prepare_backfill_run(
        runs_root=tmp_path / "runs",
        run_id="historical-window",
        baseline_path=baseline_path,
        analysis_root=tmp_path / "analysis-artifacts",
        quality_policy_path=QUALITY_POLICY_PATH,
        taxonomy_version="2026.1",
        limit=5,
        collected_from=date(2020, 1, 1),
        collected_through=date(2020, 12, 31),
        selection_strategy="stable_sample",
    )
    summary = BackfillRunSummary.model_validate_json(summary_path.read_text(encoding="utf-8"))
    job_paths = list(
        (tmp_path / "runs" / "historical-window" / "jobs" / "pending").glob("*/analysis-job.json")
    )

    assert summary.collected_from == date(2020, 1, 1)
    assert summary.collected_through == date(2020, 12, 31)
    assert summary.selection_strategy == "stable_sample"
    assert summary.candidate_project_count == 1
    assert summary.selected_project_count == 1
    assert summary.selected_developer_count == 1
    assert summary.remaining_unanalyzed_count == 0
    assert summary.total_unanalyzed_count == 6
    assert summary.skipped_outside_window_count == 5
    assert len(job_paths) == 1
    selected_job = json.loads(job_paths[0].read_text(encoding="utf-8"))
    assert selected_job["source_record"]["name"] == "Archive Example"


def test_backfill_window_uses_the_project_first_collection_date(tmp_path: Path) -> None:
    repository, manifest_path = _create_source_repository(tmp_path)
    baseline_path = tmp_path / "current" / "source-snapshot.json"
    bootstrap_source_baseline(
        baseline_path=baseline_path,
        source_manifest_path=manifest_path,
        local_repository=repository,
    )
    baseline = json.loads(baseline_path.read_text(encoding="utf-8"))
    archive_record = next(
        record for record in baseline["records"] if record["project_name"] == "Archive Example"
    )
    earlier_record = {
        **archive_record,
        "source_record_id": "record-aaaaaaaaaaaaaaaa",
        "collected_on": "2019-12-31",
        "line_start": archive_record["line_start"] + 100,
        "line_end": archive_record["line_end"] + 100,
    }
    baseline["records"].append(earlier_record)
    baseline_path.write_text(
        json.dumps(baseline, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    summary_path = prepare_backfill_run(
        runs_root=tmp_path / "runs",
        run_id="first-collection-window",
        baseline_path=baseline_path,
        analysis_root=tmp_path / "analysis-artifacts",
        quality_policy_path=QUALITY_POLICY_PATH,
        taxonomy_version="2026.1",
        limit=5,
        collected_from=date(2020, 1, 1),
        collected_through=date(2020, 12, 31),
        selection_strategy="stable_sample",
    )
    summary = BackfillRunSummary.model_validate_json(summary_path.read_text(encoding="utf-8"))

    assert summary.candidate_project_count == 0
    assert summary.selected_project_count == 0
    assert summary.analysis_job_count == 0
    assert not list(
        (tmp_path / "runs" / "first-collection-window" / "jobs" / "pending").glob(
            "*/analysis-job.json"
        )
    )


def test_backfill_rejects_an_invalid_or_changed_selection_window(tmp_path: Path) -> None:
    repository, manifest_path = _create_source_repository(tmp_path)
    baseline_path = tmp_path / "current" / "source-snapshot.json"
    bootstrap_source_baseline(
        baseline_path=baseline_path,
        source_manifest_path=manifest_path,
        local_repository=repository,
    )
    arguments = {
        "runs_root": tmp_path / "runs",
        "run_id": "bounded-window",
        "baseline_path": baseline_path,
        "analysis_root": tmp_path / "analysis-artifacts",
        "quality_policy_path": QUALITY_POLICY_PATH,
        "taxonomy_version": "2026.1",
        "limit": 2,
    }

    with pytest.raises(ValueError, match="must not be later"):
        prepare_backfill_run(
            **arguments,
            collected_from=date(2026, 7, 29),
            collected_through=date(2026, 7, 1),
        )

    prepare_backfill_run(
        **arguments,
        collected_from=date(2026, 7, 1),
        collected_through=date(2026, 7, 31),
    )
    with pytest.raises(ValueError, match="different selection request"):
        prepare_backfill_run(
            **arguments,
            collected_from=date(2020, 1, 1),
            collected_through=date(2020, 12, 31),
        )

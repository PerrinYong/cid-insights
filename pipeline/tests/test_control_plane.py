import importlib.util
import json
from pathlib import Path

CONTROL_PLANE_PATH = Path(__file__).resolve().parents[2] / "scripts/cid_insights.py"
CONTROL_PLANE_SPEC = importlib.util.spec_from_file_location(
    "cid_insights_control_plane",
    CONTROL_PLANE_PATH,
)
assert CONTROL_PLANE_SPEC is not None and CONTROL_PLANE_SPEC.loader is not None
cid_insights = importlib.util.module_from_spec(CONTROL_PLANE_SPEC)
CONTROL_PLANE_SPEC.loader.exec_module(cid_insights)


def test_research_handoff_uses_one_absolute_root_and_relative_project_paths() -> None:
    handoff = cid_insights.render_research_handoff(
        run_id="analysis-selected-test",
        research_limit=2,
        execution_surface="chatgpt_desktop_session",
    )

    assert cid_insights.REPOSITORY_ROOT.as_posix() in handoff
    assert "data/runs/analysis-selected-test/jobs/pending/" in handoff
    assert "prompts/project-insight.md" in handoff
    assert "chatgpt_desktop_session" in handoff
    assert "{{" not in handoff


def test_desktop_workers_request_contains_isolated_run_assignments() -> None:
    request = cid_insights.render_desktop_workers_request(
        run_id_prefix="goal-wave-001",
        assignments=[
            {
                "worker_id": "worker-01",
                "project_id": "project-a",
                "run_id": "backfill-goal-wave-001-worker-01",
                "job_id": "job-a",
                "request_path": ("data/runs/backfill-goal-wave-001-worker-01/agent-request.md"),
                "session_action": "reuse",
                "thread_id": "thread-a",
                "host_id": "local",
            },
            {
                "worker_id": "worker-02",
                "project_id": "project-b",
                "run_id": "backfill-goal-wave-001-worker-02",
                "job_id": "job-b",
                "request_path": ("data/runs/backfill-goal-wave-001-worker-02/agent-request.md"),
                "session_action": "create_and_register",
                "thread_id": "待创建",
                "host_id": "local",
            },
        ],
    )

    assert "Desktop 自带的独立子 Session" in request
    assert "project-a" in request and "project-b" in request
    assert "backfill-goal-wave-001-worker-01" in request
    assert "thread-a" in request
    assert "优先复用" in request
    assert "gpt-5.6-terra" in request
    assert "{{" not in request


def test_content_refresh_workers_receive_the_specialized_prompt() -> None:
    request = cid_insights.render_desktop_workers_request(
        run_id_prefix="content-refresh-pilot",
        campaign_type="content_quality_refresh",
        assignments=[
            {
                "worker_id": "worker-01",
                "project_id": "project-a",
                "run_id": "analysis-content-refresh-pilot-worker-01-item-0001",
                "job_id": "job-a",
                "request_path": (
                    "data/runs/analysis-content-refresh-pilot-worker-01-item-0001/agent-request.md"
                ),
                "session_action": "reuse",
                "thread_id": "thread-a",
                "host_id": "local",
            }
        ],
    )

    assert "Campaign 类型为 `content_quality_refresh`" in request
    assert "prompts/project-insight-content-refresh-worker.md" in request
    assert "{{" not in request


def test_main_session_prompts_are_discoverable_and_current(capsys) -> None:
    catalog = cid_insights.load_control_steps()
    referenced_prompts: set[str] = set()
    for step in catalog["steps"]:
        if step.get("session_prompt"):
            referenced_prompts.add(step["session_prompt"])
        referenced_prompts.update(step.get("session_prompts", []))

    assert referenced_prompts == {
        "prompts/maintenance-cycle.md",
        "prompts/macro-insight-goal.md",
        "prompts/online-publication.md",
        "prompts/project-insight-content-refresh-goal.md",
        "prompts/project-insight-goal.md",
        "prompts/trend-insight-goal.md",
        "prompts/web-deployment.md",
    }
    for prompt_path in referenced_prompts:
        content = (cid_insights.REPOSITORY_ROOT / prompt_path).read_text(encoding="utf-8")
        assert "旧结果双视角升级" not in content
        assert "先完成旧" not in content

    cid_insights.phase_steps("desktopworkers", json_output=False)
    output = capsys.readouterr().out
    assert "Main Session Prompt: prompts/project-insight-goal.md" in output


def test_control_parser_accepts_desktop_worker_count() -> None:
    arguments = cid_insights.create_argument_parser().parse_args(
        ["desktopworkers", "--run-id", "goal-wave-001", "--worker-count", "20"]
    )

    assert arguments.phase == "desktopworkers"
    assert arguments.worker_count == 20


def test_control_parser_accepts_full_content_refresh_campaign() -> None:
    arguments = cid_insights.create_argument_parser().parse_args(
        [
            "insightrefresh",
            "--run-id",
            "content-refresh-all",
            "--worker-count",
            "20",
            "--limit",
            "2788",
        ]
    )

    assert arguments.phase == "insightrefresh"
    assert arguments.worker_count == 20
    assert arguments.limit == 2788


def test_desktop_worker_pool_persists_and_loads_stable_sessions(
    tmp_path: Path, monkeypatch
) -> None:
    pool_path = tmp_path / "desktop-worker-pool.json"
    monkeypatch.setattr(cid_insights, "DESKTOP_WORKER_POOL_PATH", pool_path)

    cid_insights.phase_desktop_worker_pool(["worker-02=thread-b", "worker-01=thread-a"])

    bindings = cid_insights.load_desktop_worker_pool(pool_path)
    payload = json.loads(pool_path.read_text(encoding="utf-8"))
    assert bindings["worker-01"]["thread_id"] == "thread-a"
    assert bindings["worker-02"]["thread_id"] == "thread-b"
    assert [worker["worker_id"] for worker in payload["workers"]] == [
        "worker-01",
        "worker-02",
    ]


def test_control_parser_accepts_desktop_worker_session_binding() -> None:
    arguments = cid_insights.create_argument_parser().parse_args(
        ["desktopworkerpool", "--worker-session", "worker-01=thread-a"]
    )

    assert arguments.phase == "desktopworkerpool"
    assert arguments.worker_session == ["worker-01=thread-a"]


def test_backfill_allows_twenty_project_locked_parallel_runs(monkeypatch) -> None:
    active_runs = [
        {
            "run_id": f"backfill-worker-{index}",
            "run_kind": "backfill",
            "recommended_action": "research",
        }
        for index in range(1, 20)
    ]
    pipeline_calls: list[tuple[str, ...]] = []
    monkeypatch.setattr(cid_insights, "require_baseline", lambda _message: None)
    monkeypatch.setattr(
        cid_insights,
        "inspect_runs",
        lambda: {
            "selected_active_run_id": None,
            "selected_maintenance_run_id": active_runs[0]["run_id"],
            "runs": active_runs,
        },
    )
    monkeypatch.setattr(
        cid_insights,
        "inspect_coverage",
        lambda: {
            "coverage_complete": False,
            "remaining_unqueued_project_count": 20,
        },
    )
    monkeypatch.setattr(
        cid_insights,
        "run_pipeline",
        lambda *arguments: pipeline_calls.append(arguments),
    )

    cid_insights.phase_backfill("backfill-worker-20", 1, "trend_balanced")

    assert pipeline_calls[0][:3] == (
        "prepare-backfill",
        "--run-id",
        "backfill-worker-20",
    )


def test_backfill_rejects_a_twenty_first_parallel_run(monkeypatch) -> None:
    active_runs = [
        {
            "run_id": f"backfill-worker-{index}",
            "run_kind": "backfill",
            "recommended_action": "research",
        }
        for index in range(1, 21)
    ]
    monkeypatch.setattr(cid_insights, "require_baseline", lambda _message: None)
    monkeypatch.setattr(
        cid_insights,
        "inspect_runs",
        lambda: {
            "selected_active_run_id": None,
            "selected_maintenance_run_id": active_runs[0]["run_id"],
            "runs": active_runs,
        },
    )

    try:
        cid_insights.phase_backfill("backfill-worker-21", 1, "trend_balanced")
    except cid_insights.ControlPlaneError as error:
        assert "At most 20 active backfill runs" in str(error)
    else:
        raise AssertionError("a twenty-first active backfill run must be rejected")


def test_codex_launch_environment_exposes_workspace_input_and_output_paths(
    monkeypatch,
) -> None:
    monkeypatch.setenv("PYTHONPATH", "existing-python-path")
    handoff_path = cid_insights.REPOSITORY_ROOT / "data/owner/analysis-run-request.md"

    environment = cid_insights.research_launch_environment(
        run_id="backfill-test",
        research_limit=3,
        execution_surface="codex_cli",
        handoff_path=handoff_path,
    )

    assert Path(environment["CID_INSIGHTS_WORKSPACE_ROOT"]) == cid_insights.REPOSITORY_ROOT
    assert Path(environment["CID_INSIGHTS_RUN_DIRECTORY"]).is_absolute()
    assert Path(environment["CID_INSIGHTS_PENDING_JOBS_DIRECTORY"]).is_absolute()
    assert Path(environment["CID_INSIGHTS_RESEARCH_PROMPT"]).is_absolute()
    assert Path(environment["CID_INSIGHTS_ORCHESTRATION_PROMPT"]).is_absolute()
    assert Path(environment["CID_INSIGHTS_HANDOFF_PATH"]).is_absolute()
    assert environment["CID_INSIGHTS_RUN_ID"] == "backfill-test"
    assert environment["CID_INSIGHTS_RESEARCH_LIMIT"] == "3"
    assert environment["CID_INSIGHTS_EXECUTION_SURFACE"] == "codex_cli"
    assert environment["CID_INSIGHTS_AGENT_MODEL"] == "gpt-5.6-terra"
    assert environment["CID_INSIGHTS_REASONING_EFFORT"] == "medium"
    assert environment["CID_INSIGHTS_SERVICE_TIER"] == "standard"
    assert Path(environment["UV_CACHE_DIR"]).is_relative_to(cid_insights.REPOSITORY_ROOT)
    assert environment["PYTHONPATH"].endswith("existing-python-path")


def test_codex_project_research_uses_terra_medium_standard(monkeypatch, tmp_path) -> None:
    captured_arguments: list[str] = []
    handoff_path = tmp_path / "agent-request.md"
    handoff_path.write_text("Execute the bounded research task.", encoding="utf-8")
    summary_path = tmp_path / "agent-last-message.md"
    latest_summary_path = tmp_path / "latest-agent-last-message.md"

    def fake_run(arguments, **kwargs):
        captured_arguments.extend(arguments)
        summary_path.write_text("complete", encoding="utf-8")

    monkeypatch.setattr(cid_insights.shutil, "which", lambda command: command)
    monkeypatch.setattr(cid_insights.subprocess, "run", fake_run)
    monkeypatch.setattr(cid_insights, "AGENT_SUMMARY_PATH", latest_summary_path)

    cid_insights.run_codex_research(
        handoff_path,
        environment={},
        agent_summary_path=summary_path,
    )

    assert captured_arguments[captured_arguments.index("--model") + 1] == "gpt-5.6-terra"
    assert 'model_reasoning_effort="medium"' in captured_arguments
    assert 'service_tier="standard"' in captured_arguments


def test_agent_entry_and_summary_paths_are_isolated_by_run() -> None:
    first_request = cid_insights.research_handoff_path("analysis-first")
    second_request = cid_insights.research_handoff_path("analysis-second")
    first_summary = cid_insights.research_summary_path("analysis-first")
    macro_request = cid_insights.macro_handoff_path("macro-first")

    assert first_request != second_request
    assert first_request.parent.name == "analysis-first"
    assert first_summary.parent == first_request.parent
    assert macro_request.parent.name == "macro-first"
    assert macro_request.name == "agent-request.md"


def test_launch_environment_uses_run_scoped_agent_paths(monkeypatch) -> None:
    monkeypatch.delenv("PYTHONPATH", raising=False)
    request_path = cid_insights.research_handoff_path("analysis-parallel")
    summary_path = cid_insights.research_summary_path("analysis-parallel")

    environment = cid_insights.research_launch_environment(
        run_id="analysis-parallel",
        research_limit=1,
        execution_surface="chatgpt_desktop_session",
        handoff_path=request_path,
        agent_summary_path=summary_path,
    )

    assert Path(environment["CID_INSIGHTS_HANDOFF_PATH"]) == request_path
    assert Path(environment["CID_INSIGHTS_AGENT_SUMMARY_PATH"]) == summary_path


def test_research_handoff_is_written_to_run_and_latest_alias(monkeypatch, tmp_path) -> None:
    run_id = "analysis-parallel"
    pending_job = tmp_path / "data/runs" / run_id / "jobs/pending" / "job-1"
    pending_job.mkdir(parents=True)
    latest_alias = tmp_path / "data/owner/analysis-run-request.md"
    monkeypatch.setattr(cid_insights, "REPOSITORY_ROOT", tmp_path)
    monkeypatch.setattr(cid_insights, "RESEARCH_HANDOFF_PATH", latest_alias)

    cid_insights.phase_research(run_id, limit=1, execute_agent=False)

    scoped_request = tmp_path / "data/runs" / run_id / "agent-request.md"
    assert scoped_request.read_text(encoding="utf-8") == latest_alias.read_text(encoding="utf-8")
    assert run_id in scoped_request.read_text(encoding="utf-8")


def test_macro_handoff_is_written_to_job_and_latest_alias(monkeypatch, tmp_path) -> None:
    macro_job_id = "macro-parallel"
    job_directory = tmp_path / "data/macro-runs" / macro_job_id
    job_directory.mkdir(parents=True)
    (job_directory / "macro-insight-job.json").write_text(
        json.dumps({"output_directory": f"data/macro-runs/{macro_job_id}/output"}),
        encoding="utf-8",
    )
    latest_alias = tmp_path / "data/owner/macro-insight-request.md"
    monkeypatch.setattr(cid_insights, "REPOSITORY_ROOT", tmp_path)
    monkeypatch.setattr(cid_insights, "MACRO_HANDOFF_PATH", latest_alias)

    cid_insights.phase_macro_research(macro_job_id, execute_agent=False)

    scoped_request = job_directory / "agent-request.md"
    assert scoped_request.read_text(encoding="utf-8") == latest_alias.read_text(encoding="utf-8")
    assert macro_job_id in scoped_request.read_text(encoding="utf-8")


def test_empty_analysis_run_is_closed_without_rebuilding_public_assets(monkeypatch) -> None:
    pipeline_calls: list[tuple[str, ...]] = []
    monkeypatch.setattr(
        cid_insights,
        "run_pipeline",
        lambda *arguments: pipeline_calls.append(arguments),
    )

    cid_insights.complete_empty_analysis_run("analysis-duplicate-only")

    run_directory = "data/runs/analysis-duplicate-only"
    assert pipeline_calls == [
        ("process-run", "--run-directory", run_directory),
    ]


def test_progress_snapshot_combines_pipeline_stages_without_checking_production(
    monkeypatch,
    tmp_path,
) -> None:
    source_path = tmp_path / "data/current/source-snapshot.json"
    source_path.parent.mkdir(parents=True)
    source_path.write_text(
        json.dumps(
            {
                "source_snapshot_id": "source-test",
                "source_revision": "revision-test",
                "parsed_at": "2026-08-01T00:00:00Z",
                "detected_project_entry_count": 3,
                "unparsed_project_entry_count": 1,
                "records": [{"project_id": "one"}, {"project_id": "two"}],
            }
        ),
        encoding="utf-8",
    )
    pointer_path = tmp_path / "data/serving/current.json"
    pointer_path.parent.mkdir(parents=True)
    pointer_path.write_text(
        json.dumps(
            {
                "data_version": "data-test",
                "manifest_path": "data-test/manifest.json",
            }
        ),
        encoding="utf-8",
    )
    manifest_path = pointer_path.parent / "data-test/manifest.json"
    manifest_path.parent.mkdir(parents=True)
    manifest_path.write_text(json.dumps({"files": [{"path": "overview.json"}]}), encoding="utf-8")

    macro_job_path = tmp_path / "data/macro-runs/macro-job/macro-insight-job.json"
    macro_job_path.parent.mkdir(parents=True)
    macro_job_path.write_text(json.dumps({"macro_job_id": "macro-job"}), encoding="utf-8")
    report_path = tmp_path / "data/macro-insights/macro-report/macro-insight.json"
    report_path.parent.mkdir(parents=True)
    report_path.write_text(
        json.dumps(
            {
                "report_id": "macro-report",
                "report_type": "weekly",
                "period_start": "2026-07-27",
                "period_end": "2026-08-02",
                "data_version": "data-test",
                "generated_at": "2026-08-02T00:00:00Z",
                "validation_status": "validated",
            }
        ),
        encoding="utf-8",
    )

    coverage = {
        "project_count": 2,
        "eligible_analyzed_project_count": 1,
        "remaining_project_count": 1,
        "remaining_unqueued_project_count": 1,
        "active_queued_project_count": 0,
        "ineligible_formal_project_count": 0,
        "stale_formal_project_count": 0,
        "analysis_coverage": 0.5,
        "coverage_complete": False,
        "research_budget_per_cycle": 8,
        "minimum_full_budget_cycle_count": 1,
        "estimated_total_research_hours_remaining": 0.1,
        "minimum_model_family": "gpt-5.6",
        "quality_policy_version": "1.2",
    }
    runs = {
        "run_count": 1,
        "active_run_count": 0,
        "completed_run_count": 1,
        "attention_run_count": 0,
        "operator_attention_required": False,
        "safe_to_start_daily_run": True,
        "runs": [],
    }
    monkeypatch.setattr(cid_insights, "REPOSITORY_ROOT", tmp_path)
    monkeypatch.setattr(cid_insights, "inspect_coverage", lambda: coverage)
    monkeypatch.setattr(cid_insights, "read_pipeline_json", lambda *arguments: runs)

    snapshot = cid_insights.build_progress_snapshot(
        completed_step="Compile",
        run_id="run-test",
        outcome="success",
        progress_note="Compiled current data.",
    )

    assert snapshot["source_normalization"]["normalized_record_count"] == 2
    assert snapshot["project_insight"]["eligible_analyzed_project_count"] == 1
    assert snapshot["analytics_and_serving"]["data_version"] == "data-test"
    assert snapshot["macro_insight"]["validated_report_count"] == 1
    assert snapshot["macro_insight"]["pending_validation_count"] == 0
    assert snapshot["online_delivery"]["database"] == "not_checked"
    assert snapshot["last_execution"]["step"] == "Compile"


def test_macro_progress_separates_pending_validation_from_legacy_reports(
    monkeypatch,
    tmp_path,
) -> None:
    pending_path = tmp_path / "data/macro-runs/macro-job/output/macro-insight.json"
    pending_path.parent.mkdir(parents=True)
    pending_path.write_text(
        json.dumps(
            {
                "report_id": "macro-report-pending",
                "report_type": "weekly",
                "generated_at": "2026-08-10T00:00:00Z",
                "validation_status": "pending_validation",
            }
        ),
        encoding="utf-8",
    )
    legacy_path = tmp_path / "data/macro-insights/macro-report-legacy/macro-insight.json"
    legacy_path.parent.mkdir(parents=True)
    legacy_path.write_text(
        json.dumps(
            {
                "report_id": "macro-report-legacy",
                "report_type": "weekly",
                "generated_at": "2026-08-01T00:00:00Z",
                "review_status": "needs_review",
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(cid_insights, "REPOSITORY_ROOT", tmp_path)

    progress = cid_insights.collect_macro_progress()

    assert progress["pending_validation_count"] == 1
    assert progress["legacy_unvalidated_report_count"] == 1
    assert progress["validated_report_count"] == 0

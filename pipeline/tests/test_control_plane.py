import hashlib
import importlib.util
import json
import os
import shutil
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace

import pytest

CONTROL_PLANE_PATH = Path(__file__).resolve().parents[2] / "scripts/cid_insights.py"
CONTROL_PLANE_SPEC = importlib.util.spec_from_file_location(
    "cid_insights_control_plane",
    CONTROL_PLANE_PATH,
)
assert CONTROL_PLANE_SPEC is not None and CONTROL_PLANE_SPEC.loader is not None
cid_insights = importlib.util.module_from_spec(CONTROL_PLANE_SPEC)
CONTROL_PLANE_SPEC.loader.exec_module(cid_insights)


@pytest.fixture(autouse=True)
def isolate_task_progress_registry(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(cid_insights, "TASK_PROGRESS_PATH", tmp_path / "task-progress.json")
    monkeypatch.setattr(cid_insights, "TASK_PROGRESS_LOCK_PATH", tmp_path / "task-progress.lock")


def test_publication_transport_requires_its_own_opt_in(monkeypatch):
    calls = []

    def channel(environment):
        calls.append("ssh")
        return nullcontext()

    monkeypatch.setitem(
        sys.modules, "deployment", SimpleNamespace(private_submission_channel=channel)
    )
    monkeypatch.setattr(cid_insights, "production_target_environment", lambda _: nullcontext())
    monkeypatch.setattr(cid_insights, "phase_publish_online_once", lambda: calls.append("publish"))
    monkeypatch.setenv("CID_SUBMIT_CURRENT_VIA_SSH", "1")
    monkeypatch.delenv("CID_PUBLISH_ONLINE_VIA_SSH", raising=False)
    cid_insights.phase_publish_online("cn")
    monkeypatch.setenv("CID_PUBLISH_ONLINE_VIA_SSH", "1")
    cid_insights.phase_publish_online("cn")
    assert calls == ["publish", "ssh", "publish"]


def test_atomic_write_retries_transient_windows_destination_lock(
    tmp_path: Path, monkeypatch
) -> None:
    destination = tmp_path / "state.json"
    replace_calls: list[tuple[Path, Path]] = []
    original_replace = cid_insights.os.replace

    def transiently_locked(source: Path, target: Path) -> None:
        replace_calls.append((Path(source), Path(target)))
        if len(replace_calls) < 3:
            error = PermissionError("destination is briefly locked")
            error.winerror = 5
            raise error
        original_replace(source, target)

    monkeypatch.setattr(cid_insights.os, "replace", transiently_locked)
    monkeypatch.setattr(cid_insights.time, "sleep", lambda _seconds: None)

    cid_insights.atomic_write_text(destination, '{"status":"running"}\n')

    assert destination.read_text(encoding="utf-8") == '{"status":"running"}\n'
    assert len(replace_calls) == 3
    assert len({source for source, _target in replace_calls}) == 1
    assert not list(tmp_path.glob("*.tmp"))


def test_atomic_write_does_not_retry_non_transient_error(tmp_path: Path, monkeypatch) -> None:
    destination = tmp_path / "state.json"
    replace_calls = 0

    def fail_replace(_source: Path, _target: Path) -> None:
        nonlocal replace_calls
        replace_calls += 1
        raise OSError("disk failure")

    monkeypatch.setattr(cid_insights.os, "replace", fail_replace)
    monkeypatch.setattr(
        cid_insights.time,
        "sleep",
        lambda _seconds: pytest.fail("non-transient errors must not be retried"),
    )

    with pytest.raises(OSError, match="disk failure"):
        cid_insights.atomic_write_text(destination, "payload")

    assert replace_calls == 1
    assert not list(tmp_path.glob("*.tmp"))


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
    assert "gpt-6.3-astra" in handoff
    assert "medium" in handoff
    assert "standard" in handoff
    assert "project-research-2.18" in handoff
    assert "{{" not in handoff


def test_exact_run_inspection_does_not_depend_on_bounded_dashboard(
    tmp_path: Path, monkeypatch
) -> None:
    run_directory = tmp_path / "data/runs/analysis-oldest-active"
    run_directory.mkdir(parents=True)
    monkeypatch.setattr(cid_insights, "REPOSITORY_ROOT", tmp_path)
    monkeypatch.setattr(
        cid_insights,
        "inspect_run_directory",
        lambda path: SimpleNamespace(
            is_terminal=False,
            model_dump=lambda **_: {
                "run_id": path.name,
                "recommended_action": "research",
            },
        ),
    )

    assert cid_insights.inspect_active_run("analysis-oldest-active") == {
        "run_id": "analysis-oldest-active",
        "recommended_action": "research",
    }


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
    assert "gpt-6.3-astra" in request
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


def test_content_refresh_campaign_schema_11_loads_frozen_execution_contract(
    tmp_path: Path, monkeypatch
) -> None:
    campaign_directory = tmp_path / "campaigns"
    campaign_directory.mkdir()
    monkeypatch.setattr(cid_insights, "DESKTOP_CAMPAIGNS_DIRECTORY", campaign_directory)
    campaign_path = campaign_directory / "refresh.json"
    campaign_path.write_text(
        json.dumps(
            {
                "schema_version": "1.1",
                "campaign_type": "content_quality_refresh",
                "assignments": [],
                "refresh_targets": [],
                "execution_contract_sha256": "a" * 64,
            }
        ),
        encoding="utf-8",
    )

    campaign = cid_insights.load_desktop_campaign("refresh")

    assert campaign["execution_contract_sha256"] == "a" * 64


def test_unstarted_campaign_can_refreeze_after_launcher_fix(tmp_path: Path, monkeypatch) -> None:
    run_id = "analysis-unstarted"
    (tmp_path / "data/runs" / run_id / "jobs/pending/job-1").mkdir(parents=True)
    campaign = {
        "run_id_prefix": "pilot",
        "execution_contract_sha256": "a" * 64,
        "assignments": [{"run_id": run_id}],
    }
    saved: list[dict[str, object]] = []
    monkeypatch.setattr(cid_insights, "REPOSITORY_ROOT", tmp_path)
    monkeypatch.setattr(
        cid_insights,
        "content_refresh_execution_contract_manifest",
        lambda: {"scripts/cid_insights.py": "c" * 64},
    )
    monkeypatch.setattr(
        cid_insights,
        "content_refresh_execution_contract_fingerprint",
        lambda _manifest=None: "b" * 64,
    )
    monkeypatch.setattr(cid_insights, "save_desktop_campaign", lambda value: saved.append(value))

    cid_insights.refreeze_unstarted_content_refresh_contract(campaign)

    assert campaign["execution_contract_sha256"] == "b" * 64
    assert campaign["execution_contract_manifest"] == {"scripts/cid_insights.py": "c" * 64}
    assert saved == [campaign]


def test_supersede_stopped_refresh_releases_only_unfinished_runs(
    tmp_path: Path, monkeypatch
) -> None:
    campaign = {
        "run_id_prefix": "pilot",
        "campaign_type": "content_quality_refresh",
        "assignments": [
            {
                "run_id": "analysis-pilot-worker-01",
                "project_id": "project-01",
            },
            {
                "run_id": "analysis-pilot-worker-02",
                "project_id": "project-02",
            },
        ],
    }
    for run_id, phase in (
        ("analysis-pilot-worker-01", "partial"),
        ("analysis-pilot-worker-02", "completed"),
    ):
        run_directory = tmp_path / "data/runs" / run_id
        run_directory.mkdir(parents=True)
        (run_directory / "run-state.json").write_text(
            json.dumps({"phase": phase}), encoding="utf-8"
        )
    supervisor_state = tmp_path / "supervisor.json"
    supervisor_state.write_text(json.dumps({"status": "stopped", "pid": 999999}), encoding="utf-8")
    saved: list[dict[str, object]] = []
    monkeypatch.setattr(cid_insights, "REPOSITORY_ROOT", tmp_path)
    monkeypatch.setattr(cid_insights, "load_desktop_campaign", lambda _: campaign)
    monkeypatch.setattr(
        cid_insights,
        "insight_refresh_supervisor_state_path",
        lambda _: supervisor_state,
    )
    monkeypatch.setattr(cid_insights, "save_desktop_campaign", lambda value: saved.append(value))

    cid_insights.supersede_stopped_insight_refresh_campaign("pilot")

    marker = json.loads(
        (tmp_path / "data/runs/analysis-pilot-worker-01/campaign-supersession.json").read_text(
            encoding="utf-8"
        )
    )
    assert marker["reason"] == "execution_contract_superseded"
    assert not (tmp_path / "data/runs/analysis-pilot-worker-02/campaign-supersession.json").exists()
    assert saved == [campaign]
    assert campaign["semantic_audit_required"] is True


def test_supersede_recovers_stale_stopping_state_when_supervisor_pid_is_dead(
    tmp_path: Path, monkeypatch
) -> None:
    campaign = {
        "run_id_prefix": "pilot",
        "campaign_type": "content_quality_refresh",
        "assignments": [
            {
                "run_id": "analysis-pilot-worker-01",
                "project_id": "project-01",
            }
        ],
    }
    run_directory = tmp_path / "data/runs/analysis-pilot-worker-01"
    run_directory.mkdir(parents=True)
    (run_directory / "run-state.json").write_text(
        json.dumps({"phase": "partial"}), encoding="utf-8"
    )
    supervisor_state = tmp_path / "supervisor.json"
    supervisor_state.write_text(json.dumps({"status": "stopping", "pid": 999999}), encoding="utf-8")
    supervisor_updates: list[dict[str, object]] = []
    monkeypatch.setattr(cid_insights, "REPOSITORY_ROOT", tmp_path)
    monkeypatch.setattr(cid_insights, "load_desktop_campaign", lambda _: campaign)
    monkeypatch.setattr(
        cid_insights,
        "insight_refresh_supervisor_state_path",
        lambda _: supervisor_state,
    )
    monkeypatch.setattr(cid_insights, "process_is_running", lambda _: False)
    monkeypatch.setattr(
        cid_insights,
        "save_insight_refresh_supervisor_state",
        lambda run_id, **values: supervisor_updates.append({"run_id": run_id, **values}),
    )
    monkeypatch.setattr(cid_insights, "save_desktop_campaign", lambda _: None)

    cid_insights.supersede_stopped_insight_refresh_campaign("pilot")

    assert supervisor_updates[0]["status"] == "attention"
    assert supervisor_updates[0]["pid"] == 999999
    assert (run_directory / "campaign-supersession.json").is_file()


def test_supersede_unstarted_refresh_releases_orphan_run_from_interrupted_dispatch(
    tmp_path: Path, monkeypatch
) -> None:
    campaign = {
        "run_id_prefix": "pilot",
        "campaign_type": "content_quality_refresh",
        "assignments": [],
    }
    run_directory = tmp_path / "data/runs/analysis-pilot-worker-15-item-0015"
    job_directory = run_directory / "jobs/pending/job-15"
    job_directory.mkdir(parents=True)
    (run_directory / "run-state.json").write_text(
        json.dumps({"phase": "prepared"}), encoding="utf-8"
    )
    (job_directory / "analysis-job.json").write_text(
        json.dumps({"project_id": "project-15"}), encoding="utf-8"
    )
    saved: list[dict[str, object]] = []
    monkeypatch.setattr(cid_insights, "REPOSITORY_ROOT", tmp_path)
    monkeypatch.setattr(cid_insights, "load_desktop_campaign", lambda _: campaign)
    monkeypatch.setattr(
        cid_insights,
        "insight_refresh_supervisor_state_path",
        lambda _: tmp_path / "missing-supervisor.json",
    )
    monkeypatch.setattr(cid_insights, "save_desktop_campaign", lambda value: saved.append(value))

    cid_insights.supersede_stopped_insight_refresh_campaign("pilot")

    marker = json.loads((run_directory / "campaign-supersession.json").read_text(encoding="utf-8"))
    assert marker["campaign_id"] == "pilot"
    assert marker["project_id"] == "project-15"
    assert saved == [campaign]


def test_failed_pilot_restores_verified_frozen_prior_baseline(tmp_path: Path, monkeypatch) -> None:
    fixture = Path("tests/fixtures/analysis-bundle")
    fixture_analysis = json.loads((fixture / "project-analysis.json").read_text(encoding="utf-8"))
    fixture_run = json.loads((fixture / "agent-run.json").read_text(encoding="utf-8"))
    run_directory = tmp_path / "data/runs/analysis-content-refresh-pilot-test-worker-01"
    job_directory = run_directory / "jobs/completed/job-1"
    prior_directory = job_directory / "input/prior-analysis"
    shutil.copytree(fixture, prior_directory)
    expected_sha256 = cid_insights.analysis_bundle_sha256(prior_directory)
    (job_directory / "analysis-job.json").write_text(
        json.dumps(
            {
                "project_id": fixture_analysis["project_id"],
                "source_fingerprint": fixture_run["source_fingerprint"],
                "prior_analysis": {
                    "analysis_id": fixture_analysis["analysis_id"],
                    "bundle_sha256": expected_sha256,
                    "input_directory": "input/prior-analysis",
                },
            }
        ),
        encoding="utf-8",
    )
    campaign = {
        "run_id_prefix": "content-refresh-pilot-test",
        "semantic_audit_status": "failed",
    }
    monkeypatch.setattr(cid_insights, "REPOSITORY_ROOT", tmp_path)

    restored = cid_insights.restore_superseded_pilot_prior_baselines(
        campaign,
        {run_directory},
    )

    destination = (
        tmp_path
        / "data/analysis-artifacts"
        / fixture_analysis["project_id"]
        / fixture_analysis["analysis_id"]
    )
    assert restored == 1
    assert cid_insights.analysis_bundle_sha256(destination) == expected_sha256


def test_supersede_ignores_unassigned_empty_run_shell(tmp_path: Path, monkeypatch) -> None:
    campaign = {
        "run_id_prefix": "pilot",
        "campaign_type": "content_quality_refresh",
        "assignments": [],
    }
    run_directory = tmp_path / "data/runs/analysis-pilot-worker-15-item-0015"
    run_directory.mkdir(parents=True)
    saved: list[dict[str, object]] = []
    monkeypatch.setattr(cid_insights, "REPOSITORY_ROOT", tmp_path)
    monkeypatch.setattr(cid_insights, "load_desktop_campaign", lambda _: campaign)
    monkeypatch.setattr(
        cid_insights,
        "insight_refresh_supervisor_state_path",
        lambda _: tmp_path / "missing-supervisor.json",
    )
    monkeypatch.setattr(cid_insights, "save_desktop_campaign", lambda value: saved.append(value))

    cid_insights.supersede_stopped_insight_refresh_campaign("pilot")

    assert not (run_directory / "campaign-supersession.json").exists()
    assert saved == [campaign]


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


@pytest.mark.parametrize("identity_repair", [False, True])
def test_prepare_retries_the_same_created_run(monkeypatch, identity_repair) -> None:
    running = {
        "safe_to_start_daily_run": False,
        "active_run_count": 1,
        "operator_attention_required": identity_repair,
        "runs": [
            {
                "run_id": "maintenance-test",
                "recommended_action": "prepare",
                "issues": [{"code": "stale_source_identity_decisions"}] if identity_repair else [],
            }
        ],
    }
    prepared = {
        "safe_to_start_daily_run": False,
        "active_run_count": 1,
        "operator_attention_required": False,
        "runs": [
            {
                "run_id": "maintenance-test",
                "recommended_action": "research",
                "issues": [],
            }
        ],
    }
    inspections = iter([running, prepared])
    pipeline_calls: list[tuple[str, ...]] = []
    monkeypatch.setattr(cid_insights, "require_baseline", lambda _message: None)
    monkeypatch.setattr(cid_insights, "inspect_runs", lambda: next(inspections))
    monkeypatch.setattr(
        cid_insights,
        "run_pipeline",
        lambda *arguments: pipeline_calls.append(arguments),
    )

    cid_insights.phase_prepare("maintenance-test")

    assert pipeline_calls[0][:3] == (
        "prepare-run",
        "--run-id",
        "maintenance-test",
    )


def test_prepare_does_not_retry_a_different_active_run(monkeypatch) -> None:
    monkeypatch.setattr(cid_insights, "require_baseline", lambda _message: None)
    monkeypatch.setattr(
        cid_insights,
        "inspect_runs",
        lambda: {
            "safe_to_start_daily_run": False,
            "active_run_count": 1,
            "operator_attention_required": False,
            "runs": [
                {
                    "run_id": "maintenance-existing",
                    "recommended_action": "prepare",
                    "issues": [],
                }
            ],
        },
    )

    with pytest.raises(cid_insights.ControlPlaneError, match="not safe"):
        cid_insights.phase_prepare("maintenance-new")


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
    assert environment["CID_INSIGHTS_AGENT_MODEL"] == "gpt-6.3-astra"
    assert environment["CID_INSIGHTS_REASONING_EFFORT"] == "medium"
    assert environment["CID_INSIGHTS_SERVICE_TIER"] == "standard"
    assert environment["CID_INSIGHTS_PYTHON"] == cid_insights.sys.executable
    assert Path(environment["UV_CACHE_DIR"]).is_relative_to(cid_insights.REPOSITORY_ROOT)
    assert environment["PYTHONPATH"].endswith("existing-python-path")


def test_pipeline_subcommands_reuse_current_python(monkeypatch) -> None:
    monkeypatch.setenv("PYTHONPATH", "existing-python-path")

    arguments = cid_insights.pipeline_python_arguments("inspect-coverage")
    environment = cid_insights.pipeline_python_environment()

    assert arguments == [
        cid_insights.sys.executable,
        "-m",
        "cid_insights",
        "inspect-coverage",
    ]
    assert environment["PYTHONDONTWRITEBYTECODE"] == "1"
    assert environment["PYTHONPATH"].startswith(str(cid_insights.REPOSITORY_ROOT / "pipeline/src"))
    assert environment["PYTHONPATH"].endswith("existing-python-path")


def test_codex_project_research_uses_astra_medium_standard(monkeypatch, tmp_path) -> None:
    captured_arguments: list[str] = []
    handoff_path = tmp_path / "agent-request.md"
    handoff_path.write_text("Execute the bounded research task.", encoding="utf-8")
    summary_path = tmp_path / "agent-last-message.md"
    latest_summary_path = tmp_path / "latest-agent-last-message.md"

    class FakeProcess:
        pid = 123
        returncode = 0

        def communicate(self, *, input, timeout):
            assert input == "Execute the bounded research task."
            assert timeout is None
            summary_path.write_text("complete", encoding="utf-8")

        def poll(self):
            return self.returncode

    def fake_popen(arguments, **kwargs):
        captured_arguments.extend(arguments)
        return FakeProcess()

    monkeypatch.setattr(cid_insights.shutil, "which", lambda command: command)
    monkeypatch.setattr(cid_insights.subprocess, "Popen", fake_popen)
    monkeypatch.setattr(cid_insights, "AGENT_SUMMARY_PATH", latest_summary_path)

    cid_insights.run_codex_research(
        handoff_path,
        environment={},
        agent_summary_path=summary_path,
    )

    assert captured_arguments[captured_arguments.index("--model") + 1] == "gpt-6.3-astra"
    assert 'model_reasoning_effort="medium"' in captured_arguments
    assert 'service_tier="standard"' in captured_arguments


@pytest.mark.parametrize("sandbox", [None, "mxc"])
def test_automated_codex_project_research_is_ephemeral_and_machine_readable(
    monkeypatch, tmp_path, sandbox
) -> None:
    captured_arguments: list[str] = []
    captured_options: dict[str, object] = {}
    captured_communicate: dict[str, object] = {}
    handoff_path = tmp_path / "agent-request.md"
    handoff_path.write_text("Execute one isolated project.", encoding="utf-8")
    summary_path = tmp_path / "agent-last-message.md"
    events_path = tmp_path / "codex-events.jsonl"
    error_path = tmp_path / "codex-stderr.log"
    job_directory = tmp_path / "job"
    job_directory.mkdir()

    class FakeProcess:
        pid = 123
        returncode = 0

        def communicate(self, *, input, timeout):
            captured_communicate.update({"input": input, "timeout": timeout})
            summary_path.write_text("complete", encoding="utf-8")

        def poll(self):
            return self.returncode

    def fake_popen(arguments, **kwargs):
        captured_arguments.extend(arguments)
        captured_options.update(kwargs)
        return FakeProcess()

    monkeypatch.setattr(cid_insights.shutil, "which", lambda command: command)
    monkeypatch.setattr(cid_insights.subprocess, "Popen", fake_popen)

    cid_insights.run_codex_research(
        handoff_path,
        environment={"CID_INSIGHTS_WINDOWS_SANDBOX": sandbox} if sandbox else {},
        agent_summary_path=summary_path,
        events_path=events_path,
        error_log_path=error_path,
        ephemeral=True,
        update_latest_alias=False,
        announce_manual_finalize=False,
        working_directory=job_directory,
        program_managed_worker=True,
    )

    assert "--ephemeral" in captured_arguments
    assert "--json" in captured_arguments
    assert "--ignore-user-config" in captured_arguments
    assert "--ignore-rules" in captured_arguments
    disabled_features = {
        captured_arguments[index + 1]
        for index, value in enumerate(captured_arguments[:-1])
        if value == "--disable"
    }
    assert disabled_features == set(cid_insights.PROGRAM_MANAGED_CODEX_DISABLED_FEATURES)
    assert "shell_tool" not in disabled_features
    assert "code_mode_host" not in disabled_features
    enabled_features = {
        captured_arguments[index + 1]
        for index, value in enumerate(captured_arguments[:-1])
        if value == "--enable"
    }
    assert {"code_mode", "code_mode_host"} <= enabled_features
    assert 'web_search="live"' in captured_arguments
    if os.name == "nt":
        assert (
            f'windows.sandbox="{sandbox or cid_insights.PROGRAM_MANAGED_CODEX_WINDOWS_SANDBOX}"'
            in captured_arguments
        )
    assert captured_arguments[captured_arguments.index("--sandbox") + 1] == "workspace-write"
    assert captured_options["stdout"].name == str(events_path)
    assert captured_options["cwd"] == job_directory
    assert captured_arguments[captured_arguments.index("--cd") + 1] == str(job_directory)
    assert captured_communicate["timeout"] == cid_insights.INSIGHT_REFRESH_CODEX_TIMEOUT_SECONDS


@pytest.mark.parametrize("missing_bundle,success", [(True, False), (False, False), (False, True)])
def test_incremental_worker_requires_bundle_not_just_zero_exit(
    monkeypatch, tmp_path, missing_bundle, success
):
    monkeypatch.setattr(cid_insights, "REPOSITORY_ROOT", tmp_path)
    job_directory = tmp_path / "data/runs/test/jobs/pending/job"
    job_directory.mkdir(parents=True)
    (job_directory / "analysis-job.json").write_text(
        json.dumps({"output_directory": "data/runs/test/jobs/pending/job/output"}), encoding="utf-8"
    )
    monkeypatch.setattr(cid_insights, "render_research_handoff", lambda **kwargs: "Research")
    monkeypatch.setattr(cid_insights, "research_launch_environment", lambda **kwargs: {})
    monkeypatch.setattr(cid_insights, "run_codex_research", lambda *args, **kwargs: None)
    monkeypatch.setattr(
        cid_insights, "incremental_research_job_needs_execution", lambda _: missing_bundle
    )
    monkeypatch.setattr(
        cid_insights, "load_research_attempt_ledger", lambda _: SimpleNamespace(succeeded=success)
    )
    if not success:
        reason = "a complete research bundle" if missing_bundle else "a successful research attempt"
        with pytest.raises(cid_insights.ControlPlaneError, match=f"without {reason}"):
            cid_insights.run_automated_incremental_research_job(
                run_id="test", job_directory=job_directory
            )
    else:
        cid_insights.run_automated_incremental_research_job(
            run_id="test", job_directory=job_directory
        )


def test_incremental_model_transition_only_before_a_new_attempt(monkeypatch, tmp_path):
    path = tmp_path / "analysis-job.json"
    original = {
        "schema_version": "1.6",
        "job_id": tmp_path.name,
        "run_id": "daily",
        "project_id": "project-demo",
        "required_analysis_id": "analysis-demo",
        "source_fingerprint": "a" * 64,
        "reason": "project_added",
        "source_record": {
            "name": "Demo",
            "description": "Test project",
            "developer": "Example",
            "project_url": "https://example.com",
            "source_board": "general",
        },
        "research_targets": ["upstream_record"],
        "taxonomy_version": "2026.1",
        "output_directory": "output",
        "trigger_mode": "incremental_change",
        "triggered_via": "pipeline_cli",
        "requested_at": "2026-12-02T00:00:00Z",
        "analysis_mode": "full_research",
        "prompt_version": cid_insights.PROJECT_INSIGHT_PROMPT_VERSION,
        "required_model": "gpt-6.2-sol",
        "required_reasoning_effort": "medium",
        "required_service_tier": "standard",
    }
    path.write_text(json.dumps(original))
    ledger = SimpleNamespace(
        succeeded=False, has_active_attempt=False, retry_limit_reached=False, attempts=[object()]
    )
    monkeypatch.setattr(cid_insights, "load_research_attempt_ledger", lambda _: ledger)
    transition = tmp_path / "model-transition.json"
    for flag in ("has_active_attempt", "succeeded", "retry_limit_reached"):
        setattr(ledger, flag, True)
        with pytest.raises(cid_insights.ControlPlaneError, match="reserved or completed"):
            cid_insights.reconcile_incremental_model(tmp_path)
        assert json.loads(path.read_bytes()) == original
        assert not transition.exists()
        setattr(ledger, flag, False)
    cid_insights.reconcile_incremental_model(tmp_path)
    assert json.loads(path.read_bytes()) == {**original, "required_model": "gpt-6.3-astra"}
    change = transition.read_bytes()
    assert json.loads(change)["prior_attempts"] == 1
    cid_insights.reconcile_incremental_model(tmp_path)
    assert transition.read_bytes() == change


def test_incremental_retry_respects_ledger_even_when_all_files_exist(monkeypatch, tmp_path):
    (tmp_path / "analysis-job.json").write_text("{}")
    monkeypatch.setattr(cid_insights.AnalysisJob, "model_validate_json", lambda _: object())
    monkeypatch.setattr(cid_insights, "analysis_output_is_complete", lambda *args: True)
    ledger = SimpleNamespace(succeeded=False, has_active_attempt=False, retry_limit_reached=False)
    monkeypatch.setattr(cid_insights, "load_research_attempt_ledger", lambda _: ledger)
    assert cid_insights.incremental_research_job_needs_execution(tmp_path)
    ledger.has_active_attempt = True
    assert not cid_insights.incremental_research_job_needs_execution(tmp_path)
    ledger.has_active_attempt = False
    ledger.succeeded = True
    assert not cid_insights.incremental_research_job_needs_execution(tmp_path)
    ledger.succeeded = False
    ledger.retry_limit_reached = True
    with pytest.raises(cid_insights.ControlPlaneError, match="retry limit reached"):
        cid_insights.incremental_research_job_needs_execution(tmp_path)


def test_content_refresh_starts_supported_automatic_worker_count(monkeypatch) -> None:
    campaign_calls: list[dict[str, object]] = []
    launched: list[str] = []
    campaign = {
        "run_id_prefix": "content-refresh-pilot",
        "worker_count": 10,
        "total_project_count": 40,
        "assignments": [],
    }
    saved_campaigns: list[dict[str, object]] = []

    def fake_campaign(**kwargs):
        campaign_calls.append(kwargs)
        return Path("campaign.json")

    monkeypatch.setattr(
        cid_insights,
        "phase_desktop_workers",
        fake_campaign,
    )
    monkeypatch.setattr(
        cid_insights,
        "launch_insight_refresh_supervisor",
        launched.append,
    )
    monkeypatch.setattr(
        cid_insights,
        "phase_insight_refresh_progress",
        lambda **kwargs: None,
    )
    monkeypatch.setattr(
        cid_insights,
        "load_desktop_campaign",
        lambda _run_id: campaign,
    )
    monkeypatch.setattr(
        cid_insights,
        "save_desktop_campaign",
        lambda value: saved_campaigns.append(dict(value)),
    )

    cid_insights.phase_insight_refresh(
        run_id="content-refresh-pilot",
        worker_count=10,
        total_project_count=10,
    )

    assert campaign_calls == [
        {
            "run_id": "content-refresh-pilot",
            "worker_count": 10,
            "total_project_count": 10,
            "selection_strategy": "stable_sample",
            "campaign_type": "content_quality_refresh",
            "execution_surface": "codex_cli",
        }
    ]
    assert launched == ["content-refresh-pilot"]
    assert saved_campaigns[-1]["semantic_review_mode"] == "sampled_parallel"
    assert saved_campaigns[-1]["semantic_audit_required"] is True
    assert saved_campaigns[-1]["semantic_audit_status"] == "sampling_active"
    assert saved_campaigns[-1]["semantic_review_samples"] == []


def test_content_refresh_rejects_pilot_larger_than_ten_projects(monkeypatch) -> None:
    monkeypatch.setattr(cid_insights, "desktop_campaign_path", lambda _run_id: Path("missing"))

    with pytest.raises(
        cid_insights.ControlPlaneError,
        match="Pilot must use exactly 10 projects",
    ):
        cid_insights.phase_insight_refresh(
            run_id="content-refresh-pilot",
            worker_count=10,
            total_project_count=40,
        )


def test_content_refresh_rejects_unvetted_worker_count() -> None:
    with pytest.raises(
        cid_insights.ControlPlaneError,
        match="worker count must be one of: 10, 15, 20",
    ):
        cid_insights.phase_insight_refresh(
            run_id="content-refresh-pilot",
            worker_count=9,
            total_project_count=40,
        )


def test_task_progress_registry_resumes_same_scope_and_preserves_checkpoint() -> None:
    first = cid_insights.update_task_progress(
        task_type="control.project_insight",
        scope_id="analysis-wave",
        phase="analyze",
        status="running",
        checkpoint={"completed_project_ids": ["project-1"]},
    )
    resumed = cid_insights.update_task_progress(
        task_type="control.project_insight",
        scope_id="analysis-wave",
        phase="analyze",
        status="running",
    )

    assert first["resume_count"] == 0
    assert resumed["resume_count"] == 1
    assert resumed["checkpoint"] == {"completed_project_ids": ["project-1"]}
    registry = cid_insights.load_task_progress()
    assert registry["current_by_type"]["control.project_insight"] == (
        "control.project_insight:analysis-wave"
    )


def test_task_progress_registry_serializes_concurrent_task_updates() -> None:
    def write(index: int) -> None:
        cid_insights.update_task_progress(
            task_type="control.parallel",
            scope_id=f"scope-{index}",
            phase="test",
            status="complete",
            checkpoint={"index": index},
        )

    with ThreadPoolExecutor(max_workers=8) as executor:
        list(executor.map(write, range(24)))

    registry = cid_insights.load_task_progress()
    entries = [
        entry for entry in registry["tasks"].values() if entry["task_type"] == "control.parallel"
    ]
    assert len(entries) == 24
    assert {entry["checkpoint"]["index"] for entry in entries} == set(range(24))


def test_control_phase_without_run_id_recovers_interrupted_same_phase_scope() -> None:
    cid_insights.update_task_progress(
        task_type="control.project_insight",
        scope_id="analysis-before-restart",
        phase="analyze",
        status="attention",
        parameters={"phase": "analyze", "run_id": "analysis-before-restart"},
        checkpoint={"completed_project_ids": ["project-1"]},
    )

    recovered = cid_insights.resumable_control_run_id(SimpleNamespace(phase="analyze", run_id=None))
    unrelated = cid_insights.resumable_control_run_id(SimpleNamespace(phase="review", run_id=None))

    assert recovered == "analysis-before-restart"
    assert unrelated is None


def test_generic_control_checkpoint_records_completed_phases() -> None:
    checkpoint = {"completed_phases": ["prepare"]}

    updated = cid_insights.control_phase_checkpoint_mutator("research", outcome="success")(
        checkpoint
    )

    assert updated["completed_phases"] == ["prepare", "research"]
    assert updated["last_phase"] == "research"
    assert updated["last_outcome"] == "success"


def test_process_is_running_handles_real_and_missing_windows_pids() -> None:
    if os.name != "nt":
        pytest.skip("Windows-specific native PID check")

    assert cid_insights.process_is_running(os.getpid()) is True
    assert cid_insights.process_is_running(2_147_483_647) is False


def test_program_startup_reaps_verified_worker_with_dead_owner(tmp_path: Path, monkeypatch) -> None:
    metadata_path = tmp_path / "data/runs/analysis-worker/codex-process.json"
    metadata_path.parent.mkdir(parents=True)
    metadata_path.write_text(
        json.dumps(
            {
                "schema_version": "1.0",
                "status": "running",
                "pid": 202,
                "owner_pid": 101,
                "campaign_id": "pilot",
                "expected_command_fragments": ["codex", "analysis-worker"],
            }
        ),
        encoding="utf-8",
    )
    terminated: list[int] = []
    monkeypatch.setattr(cid_insights, "REPOSITORY_ROOT", tmp_path)
    monkeypatch.setattr(
        cid_insights,
        "INSIGHT_REFRESH_SUPERVISOR_DIRECTORY",
        tmp_path / "data/owner/supervisors",
    )
    monkeypatch.setattr(cid_insights, "process_is_running", lambda pid: pid == 202)
    monkeypatch.setattr(cid_insights, "managed_process_identity_matches", lambda _: True)
    monkeypatch.setattr(cid_insights, "terminate_process_tree", terminated.append)

    reaped = cid_insights.reap_orphaned_managed_processes()

    assert reaped == [202]
    assert terminated == [202]
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    assert metadata["status"] == "reaped"
    assert metadata["cleanup_reason"] == "owning supervisor ended before Worker cleanup"


def test_refresh_assignment_reports_superseded_run_as_inactive(tmp_path: Path, monkeypatch) -> None:
    run_directory = tmp_path / "data/runs/analysis-superseded"
    run_directory.mkdir(parents=True)
    (run_directory / cid_insights.CAMPAIGN_SUPERSESSION_FILENAME).write_text("{}", encoding="utf-8")
    monkeypatch.setattr(cid_insights, "REPOSITORY_ROOT", tmp_path)

    assert (
        cid_insights._refresh_assignment_status({"run_id": "analysis-superseded"}) == "superseded"
    )


def test_pilot_promotion_waits_for_semantic_audit_before_advancing_global_cursor(
    monkeypatch,
) -> None:
    cid_insights.update_task_progress(
        task_type="content_quality_refresh",
        scope_id="global",
        phase="inventory_reconcile",
        status="running",
        checkpoint={
            "total_project_count": 3,
            "completed_project_count": 1,
            "completed_project_ids": ["project-1"],
            "remaining_project_count": 2,
            "remaining_project_ids": ["project-2", "project-3"],
            "pending_audit_project_ids": [],
        },
    )
    campaign = {
        "run_id_prefix": "pilot",
        "semantic_audit_required": True,
        "semantic_audit_status": "pending",
        "assignments": [
            {
                "project_id": "project-2",
                "run_id": "run-2",
                "worker_id": "worker-01",
                "job_id": "job-2",
            }
        ],
    }
    monkeypatch.setattr(cid_insights, "_campaign_promoted_count", lambda _campaign: 1)
    monkeypatch.setattr(cid_insights, "save_desktop_campaign", lambda _campaign: None)

    promoted = cid_insights.record_content_refresh_project_promotion(campaign, "project-2")

    assert promoted["checkpoint"]["remaining_project_ids"] == [
        "project-2",
        "project-3",
    ]
    assert promoted["checkpoint"]["pending_audit_project_ids"] == ["project-2"]

    audited = cid_insights.record_content_refresh_semantic_audit_checkpoint(campaign, passed=True)

    assert audited["checkpoint"]["completed_project_count"] == 2
    assert audited["checkpoint"]["remaining_project_ids"] == ["project-3"]
    assert audited["checkpoint"]["pending_audit_project_ids"] == []


def test_content_refresh_reuses_active_campaign_without_duplicate_supervisor(
    tmp_path: Path, monkeypatch
) -> None:
    campaign_path = tmp_path / "campaign.json"
    campaign_path.write_text("{}", encoding="utf-8")
    campaign = {
        "run_id_prefix": "content-refresh-pilot",
        "campaign_type": "content_quality_refresh",
        "worker_count": 15,
        "total_project_count": 40,
        "target_project_ids": [f"project-{index}" for index in range(40)],
        "assignments": [],
    }
    launches: list[str] = []
    status_updates: list[dict[str, object]] = []
    monkeypatch.setattr(cid_insights, "desktop_campaign_path", lambda _run_id: campaign_path)
    monkeypatch.setattr(cid_insights, "load_desktop_campaign", lambda _run_id: campaign)
    monkeypatch.setattr(
        cid_insights,
        "insight_refresh_supervisor_state_path",
        lambda _run_id: tmp_path / "supervisor.json",
    )
    monkeypatch.setattr(
        cid_insights,
        "load_json_file",
        lambda _path: {"status": "running", "pid": 123},
    )
    monkeypatch.setattr(cid_insights, "process_is_running", lambda _pid: True)
    monkeypatch.setattr(cid_insights, "_campaign_promoted_count", lambda _campaign: 0)
    monkeypatch.setattr(cid_insights, "launch_insight_refresh_supervisor", launches.append)
    monkeypatch.setattr(
        cid_insights,
        "phase_desktop_workers",
        lambda **_kwargs: pytest.fail("must not create a duplicate Campaign"),
    )
    monkeypatch.setattr(
        cid_insights,
        "record_content_refresh_campaign_status",
        lambda campaign, **values: status_updates.append(values),
    )

    cid_insights.phase_insight_refresh(
        run_id="content-refresh-pilot",
        worker_count=15,
        total_project_count=40,
    )

    assert launches == []
    assert status_updates[-1]["phase"] == "resume_check"
    assert status_updates[-1]["status"] == "running"


def test_progress_projection_prefers_live_campaign_over_historical_audit(
    tmp_path: Path, monkeypatch
) -> None:
    campaigns = tmp_path / "campaigns"
    supervisors = tmp_path / "supervisors"
    campaigns.mkdir()
    supervisors.mkdir()
    for campaign_id, status, pid in (
        ("completed-pilot", "complete", 100),
        ("running-full", "running", 200),
    ):
        (campaigns / f"{campaign_id}.json").write_text(
            json.dumps(
                {
                    "run_id_prefix": campaign_id,
                    "campaign_type": "content_quality_refresh",
                }
            ),
            encoding="utf-8",
        )
        (supervisors / f"{campaign_id}.json").write_text(
            json.dumps({"status": status, "pid": pid}), encoding="utf-8"
        )
    monkeypatch.setattr(cid_insights, "DESKTOP_CAMPAIGNS_DIRECTORY", campaigns)
    monkeypatch.setattr(cid_insights, "INSIGHT_REFRESH_SUPERVISOR_DIRECTORY", supervisors)
    monkeypatch.setattr(cid_insights, "process_is_running", lambda pid: pid == 200)

    assert cid_insights.active_content_refresh_campaign_id() == "running-full"


def test_semantic_audit_records_main_agent_decision_only_after_complete_pilot(
    monkeypatch,
) -> None:
    campaign = {
        "run_id_prefix": "content-quality-refresh-pilot-test",
        "semantic_audit_required": True,
        "semantic_audit_status": "pending",
        "total_project_count": 2,
        "assignments": [
            {"run_id": "run-1", "project_id": "project-1"},
            {"run_id": "run-2", "project_id": "project-2"},
        ],
    }
    saved: list[dict[str, object]] = []
    progress_calls: list[dict[str, object]] = []
    monkeypatch.setattr(
        cid_insights,
        "load_desktop_campaign",
        lambda _run_id: campaign,
    )
    monkeypatch.setattr(
        cid_insights,
        "save_desktop_campaign",
        lambda value: saved.append(dict(value)),
    )
    monkeypatch.setattr(cid_insights, "load_json_file", lambda _path: {"status": "complete"})
    monkeypatch.setattr(cid_insights, "_campaign_promoted_count", lambda _value: 2)
    monkeypatch.setattr(
        cid_insights,
        "phase_insight_refresh_progress",
        lambda **kwargs: progress_calls.append(kwargs),
    )
    monkeypatch.setattr(
        cid_insights,
        "prune_project_analysis_directories",
        lambda **_kwargs: [],
    )

    cid_insights.record_insight_refresh_semantic_audit(
        run_id="content-quality-refresh-pilot-test",
        outcome="success",
        note="10 项逐项与跨项目审计通过。",
    )

    assert saved[-1]["semantic_audit_status"] == "passed"
    assert saved[-1]["semantic_audit_note"] == "10 项逐项与跨项目审计通过。"
    assert progress_calls[-1]["completed_step"] == "PilotSemanticAudit"


def test_semantic_audit_cannot_pass_an_incomplete_pilot(monkeypatch) -> None:
    campaign = {
        "run_id_prefix": "content-quality-refresh-pilot-test",
        "semantic_audit_required": True,
        "semantic_audit_status": "pending",
        "total_project_count": 2,
        "assignments": [{"run_id": "run-1"}],
    }
    monkeypatch.setattr(
        cid_insights,
        "load_desktop_campaign",
        lambda _run_id: campaign,
    )
    monkeypatch.setattr(cid_insights, "load_json_file", lambda _path: {"status": "complete"})
    monkeypatch.setattr(cid_insights, "_campaign_promoted_count", lambda _value: 1)

    try:
        cid_insights.record_insight_refresh_semantic_audit(
            run_id="content-quality-refresh-pilot-test",
            outcome="success",
            note=None,
        )
    except cid_insights.ControlPlaneError as error:
        assert "complete Pilot" in str(error)
    else:
        raise AssertionError("An incomplete Pilot must not pass semantic audit")


def test_semantic_sample_is_stable_bounded_and_cross_worker(monkeypatch) -> None:
    campaign = {
        "run_id_prefix": "sample-campaign",
        "promotion_order": [
            {
                "position": index,
                "project_id": f"project-{index}",
                "worker_id": f"worker-{((index - 1) % 10) + 1:02d}",
                "run_id": f"run-{index}",
                "job_id": f"job-{index}",
            }
            for index in range(1, 301)
        ],
        "semantic_review_samples": [],
    }
    saved: list[dict[str, object]] = []
    monkeypatch.setattr(
        cid_insights,
        "save_desktop_campaign",
        lambda value: saved.append(dict(value)),
    )

    first = cid_insights.freeze_content_refresh_semantic_sample(
        campaign,
        checkpoint="300",
        window_start=1,
        window_end=300,
    )
    second = cid_insights.freeze_content_refresh_semantic_sample(
        campaign,
        checkpoint="300",
        window_start=1,
        window_end=300,
    )

    assert first == second
    assert first is not None
    assert first["sample_size"] == 8
    assert len({item["worker_id"] for item in first["items"]}) == 8
    assert all(item["run_directory"].startswith("data/runs/") for item in first["items"])
    assert len(saved) == 1


def test_sampled_semantic_audit_records_without_waiting_for_campaign_completion(
    monkeypatch,
) -> None:
    campaign = {
        "run_id_prefix": "content-quality-refresh-all-test",
        "semantic_review_mode": "sampled_parallel",
        "semantic_audit_required": False,
        "semantic_audit_status": "sample_pending",
        "semantic_review_samples": [
            {
                "checkpoint": "300",
                "status": "pending",
                "items": [{"project_id": "project-1"}],
            }
        ],
    }
    saved: list[dict[str, object]] = []
    progress_calls: list[dict[str, object]] = []
    monkeypatch.setattr(cid_insights, "load_desktop_campaign", lambda _run_id: campaign)
    monkeypatch.setattr(
        cid_insights,
        "save_desktop_campaign",
        lambda value: saved.append(dict(value)),
    )
    monkeypatch.setattr(
        cid_insights,
        "phase_insight_refresh_progress",
        lambda **kwargs: progress_calls.append(kwargs),
    )

    cid_insights.record_insight_refresh_semantic_audit(
        run_id="content-quality-refresh-all-test",
        outcome="success",
        note="8 个冻结样本未见系统性问题。",
    )

    assert saved[-1]["semantic_audit_status"] == "samples_passed"
    assert campaign["semantic_review_samples"][0]["status"] == "passed"
    assert progress_calls[-1]["completed_step"] == "SampleSemanticAudit300"


def test_sampled_pilot_audit_gates_current_catalog_until_sample_passes(
    monkeypatch,
) -> None:
    campaign = {
        "run_id_prefix": "content-quality-refresh-pilot-test",
        "semantic_review_mode": "sampled_parallel",
        "semantic_audit_required": True,
        "semantic_audit_status": "sample_pending",
        "assignments": [{"project_id": "project-1"}],
        "semantic_review_samples": [
            {
                "checkpoint": "pilot-10",
                "status": "pending",
                "items": [{"project_id": "project-1"}],
            }
        ],
    }
    saved: list[dict[str, object]] = []
    checkpoint_calls: list[bool] = []
    monkeypatch.setattr(cid_insights, "load_desktop_campaign", lambda _run_id: campaign)
    monkeypatch.setattr(
        cid_insights,
        "save_desktop_campaign",
        lambda value: saved.append(dict(value)),
    )
    monkeypatch.setattr(
        cid_insights,
        "record_content_refresh_semantic_audit_checkpoint",
        lambda _campaign, *, passed: checkpoint_calls.append(passed),
    )
    monkeypatch.setattr(cid_insights, "phase_insight_refresh_progress", lambda **_kwargs: None)

    cid_insights.record_insight_refresh_semantic_audit(
        run_id="content-quality-refresh-pilot-test",
        outcome="success",
        note="8 个冻结样本通过。",
    )

    assert saved[-1]["semantic_audit_status"] == "passed"
    assert checkpoint_calls == [True]


def test_automatic_supervisor_refills_without_a_batch_barrier(monkeypatch, tmp_path) -> None:
    campaign = {
        "run_id_prefix": "automatic-pilot",
        "worker_count": 1,
        "total_project_count": 2,
        "campaign_type": "content_quality_refresh",
        "execution_surface": "codex_cli",
        "prompt_version": cid_insights.PROJECT_INSIGHT_PROMPT_VERSION,
        "execution_contract_sha256": "a" * 64,
        "selection_strategy": "stable_sample",
        "dispatched_count": 1,
        "assignments": [
            {
                "sequence": 1,
                "worker_id": "worker-01",
                "project_id": "project-1",
                "run_id": "analysis-project-1",
            }
        ],
    }
    promoted: set[str] = set()
    ready: set[str] = set()
    executed: list[str] = []

    monkeypatch.setattr(cid_insights, "INSIGHT_REFRESH_SUPERVISOR_DIRECTORY", tmp_path)
    monkeypatch.setattr(
        cid_insights,
        "content_refresh_execution_contract_fingerprint",
        lambda _manifest=None: "a" * 64,
    )
    monkeypatch.setattr(cid_insights, "load_desktop_campaign", lambda _run_id: campaign)
    monkeypatch.setattr(
        cid_insights,
        "inspect_active_run",
        lambda run_id: {
            "run_id": run_id,
            "recommended_action": "publish" if run_id in ready else "research",
        },
    )

    def fake_execute(assignment):
        executed.append(assignment["run_id"])
        ready.add(assignment["run_id"])

    monkeypatch.setattr(
        cid_insights,
        "run_automated_codex_assignment",
        fake_execute,
    )
    monkeypatch.setattr(
        cid_insights,
        "_refresh_assignment_status",
        lambda assignment: "promoted" if assignment["run_id"] in promoted else "queued",
    )
    monkeypatch.setattr(
        cid_insights,
        "save_insight_refresh_supervisor_state",
        lambda *args, **kwargs: None,
    )
    monkeypatch.setattr(
        cid_insights,
        "phase_insight_refresh_progress",
        lambda **kwargs: None,
    )

    def fake_advance(**kwargs):
        current = campaign["assignments"][-1]
        promoted.add(current["run_id"])
        if campaign["dispatched_count"] < campaign["total_project_count"]:
            campaign["assignments"].append(
                {
                    "sequence": 2,
                    "worker_id": "worker-01",
                    "project_id": "project-2",
                    "run_id": "analysis-project-2",
                }
            )
            campaign["dispatched_count"] = 2

    monkeypatch.setattr(cid_insights, "phase_desktop_worker_advance", fake_advance)

    cid_insights.run_automated_content_refresh_campaign("automatic-pilot")

    assert executed == ["analysis-project-1", "analysis-project-2"]
    assert promoted == {"analysis-project-1", "analysis-project-2"}


def test_automatic_supervisor_fills_missing_slots_after_interrupted_startup(
    monkeypatch, tmp_path
) -> None:
    first_assignment = {
        "sequence": 1,
        "worker_id": "worker-01",
        "project_id": "project-1",
        "run_id": "analysis-project-1",
    }
    campaign = {
        "run_id_prefix": "interrupted-startup-pilot",
        "worker_count": 2,
        "total_project_count": 2,
        "campaign_type": "content_quality_refresh",
        "execution_surface": "codex_cli",
        "prompt_version": cid_insights.PROJECT_INSIGHT_PROMPT_VERSION,
        "execution_contract_sha256": "a" * 64,
        "selection_strategy": "stable_sample",
        "dispatched_count": 1,
        "assignments": [first_assignment],
    }
    executed: set[str] = set()
    promoted: set[str] = set()

    monkeypatch.setattr(cid_insights, "INSIGHT_REFRESH_SUPERVISOR_DIRECTORY", tmp_path)
    monkeypatch.setattr(
        cid_insights,
        "content_refresh_execution_contract_fingerprint",
        lambda _manifest=None: "a" * 64,
    )
    monkeypatch.setattr(cid_insights, "load_desktop_campaign", lambda _run_id: campaign)
    monkeypatch.setattr(cid_insights, "desktop_campaign_claim_lock", lambda _run_id: nullcontext())

    def fake_refill(**kwargs):
        assert kwargs["worker_id"] == "worker-02"
        campaign["assignments"].append(
            {
                "sequence": 2,
                "worker_id": "worker-02",
                "project_id": "project-2",
                "run_id": "analysis-project-2",
            }
        )
        campaign["dispatched_count"] = 2

    monkeypatch.setattr(cid_insights, "refill_desktop_worker", fake_refill)
    monkeypatch.setattr(
        cid_insights,
        "inspect_active_run",
        lambda run_id: {
            "run_id": run_id,
            "recommended_action": "publish" if run_id in executed else "research",
        },
    )
    monkeypatch.setattr(
        cid_insights,
        "run_automated_codex_assignment",
        lambda assignment: executed.add(assignment["run_id"]),
    )

    def fake_advance(**kwargs):
        worker_id = kwargs["worker_id"]
        assignment = next(
            item for item in campaign["assignments"] if item["worker_id"] == worker_id
        )
        promoted.add(assignment["run_id"])

    monkeypatch.setattr(cid_insights, "phase_desktop_worker_advance", fake_advance)
    monkeypatch.setattr(
        cid_insights,
        "_refresh_assignment_status",
        lambda assignment: "promoted" if assignment["run_id"] in promoted else "queued",
    )
    monkeypatch.setattr(
        cid_insights,
        "save_insight_refresh_supervisor_state",
        lambda *args, **kwargs: None,
    )
    monkeypatch.setattr(
        cid_insights,
        "phase_insight_refresh_progress",
        lambda **kwargs: None,
    )

    cid_insights.run_automated_content_refresh_campaign("interrupted-startup-pilot")

    assert executed == {"analysis-project-1", "analysis-project-2"}
    assert promoted == {"analysis-project-1", "analysis-project-2"}
    assert campaign["dispatched_count"] == 2


def test_automatic_supervisor_contains_refill_subprocess_failure(monkeypatch, tmp_path) -> None:
    assignment = {
        "sequence": 1,
        "worker_id": "worker-01",
        "project_id": "project-1",
        "run_id": "analysis-project-1",
    }
    campaign = {
        "run_id_prefix": "refill-failure-pilot",
        "worker_count": 1,
        "total_project_count": 2,
        "campaign_type": "content_quality_refresh",
        "execution_surface": "codex_cli",
        "prompt_version": cid_insights.PROJECT_INSIGHT_PROMPT_VERSION,
        "execution_contract_sha256": "a" * 64,
        "execution_contract_manifest": {},
        "selection_strategy": "stable_sample",
        "dispatched_count": 1,
        "assignments": [assignment],
        "promotion_order": [],
        "retry_queue": [],
        "exhausted_project_failures": [],
    }
    supervisor_updates: list[dict[str, object]] = []
    monkeypatch.setattr(cid_insights, "INSIGHT_REFRESH_SUPERVISOR_DIRECTORY", tmp_path)
    monkeypatch.setattr(
        cid_insights,
        "content_refresh_execution_contract_manifest",
        lambda: {},
    )
    monkeypatch.setattr(
        cid_insights,
        "content_refresh_execution_contract_fingerprint",
        lambda _manifest=None: "a" * 64,
    )
    monkeypatch.setattr(cid_insights, "load_desktop_campaign", lambda _run_id: campaign)
    monkeypatch.setattr(cid_insights, "desktop_campaign_claim_lock", lambda _run_id: nullcontext())
    monkeypatch.setattr(
        cid_insights,
        "inspect_active_run",
        lambda _run_id: {"recommended_action": "review"},
    )
    monkeypatch.setattr(
        cid_insights, "isolate_content_refresh_assignment", lambda *_args, **_kwargs: True
    )

    def fail_refill(**_kwargs):
        raise cid_insights.subprocess.CalledProcessError(1, ["prepare-content-quality-refresh"])

    monkeypatch.setattr(cid_insights, "refill_desktop_worker", fail_refill)
    monkeypatch.setattr(
        cid_insights,
        "save_insight_refresh_supervisor_state",
        lambda _run_id, **kwargs: supervisor_updates.append(kwargs),
    )
    monkeypatch.setattr(
        cid_insights, "record_content_refresh_campaign_status", lambda *_args, **_kwargs: None
    )
    monkeypatch.setattr(cid_insights, "phase_insight_refresh_progress", lambda **_kwargs: None)

    cid_insights.run_automated_content_refresh_campaign("refill-failure-pilot")

    assert any(update["status"] == "attention" for update in supervisor_updates)
    assert any(
        "Isolation/refill stopped" in str(state.get("message"))
        for update in supervisor_updates
        for state in update["worker_states"].values()
    )


def test_automatic_supervisor_retries_successful_process_with_incomplete_run(
    monkeypatch, tmp_path
) -> None:
    assignment = {
        "sequence": 1,
        "worker_id": "worker-01",
        "project_id": "project-1",
        "run_id": "analysis-project-1",
    }
    campaign = {
        "run_id_prefix": "retry-pilot",
        "worker_count": 1,
        "total_project_count": 1,
        "campaign_type": "content_quality_refresh",
        "execution_surface": "codex_cli",
        "prompt_version": cid_insights.PROJECT_INSIGHT_PROMPT_VERSION,
        "execution_contract_sha256": "a" * 64,
        "selection_strategy": "stable_sample",
        "dispatched_count": 1,
        "assignments": [assignment],
    }
    execution_count = 0
    promoted = False

    monkeypatch.setattr(cid_insights, "INSIGHT_REFRESH_SUPERVISOR_DIRECTORY", tmp_path)
    monkeypatch.setattr(
        cid_insights,
        "content_refresh_execution_contract_fingerprint",
        lambda _manifest=None: "a" * 64,
    )
    monkeypatch.setattr(cid_insights, "load_desktop_campaign", lambda _run_id: campaign)

    def fake_inspect(run_id):
        if promoted:
            return None
        return {
            "run_id": run_id,
            "recommended_action": "publish" if execution_count >= 2 else "research",
        }

    def fake_execute(_assignment):
        nonlocal execution_count
        execution_count += 1

    def fake_advance(**_kwargs):
        nonlocal promoted
        promoted = True

    monkeypatch.setattr(cid_insights, "inspect_active_run", fake_inspect)
    monkeypatch.setattr(cid_insights, "run_automated_codex_assignment", fake_execute)
    monkeypatch.setattr(cid_insights, "phase_desktop_worker_advance", fake_advance)
    monkeypatch.setattr(
        cid_insights,
        "_refresh_assignment_status",
        lambda _assignment: "promoted" if promoted else "queued",
    )
    monkeypatch.setattr(
        cid_insights,
        "save_insight_refresh_supervisor_state",
        lambda *args, **kwargs: None,
    )
    monkeypatch.setattr(
        cid_insights,
        "phase_insight_refresh_progress",
        lambda **kwargs: None,
    )

    cid_insights.run_automated_content_refresh_campaign("retry-pilot")

    assert execution_count == 2
    assert promoted is True


def test_exact_unchanged_prior_anchors_are_repaired_without_semantic_inference(
    monkeypatch, tmp_path
) -> None:
    run_id = "analysis-anchor-repair"
    job_directory = tmp_path / "data/runs" / run_id / "jobs/pending/job-1"
    (job_directory / "input/prior-analysis").mkdir(parents=True)
    (job_directory / "output").mkdir()
    unchanged = ["保留这项具体能力"]
    changed_prior = "旧结论"
    canonical = json.dumps(unchanged, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    changed_canonical = json.dumps(
        changed_prior, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    )
    job = {
        "schema_version": "1.7",
        "prior_semantic_anchors": [
            {
                "anchor_id": "anchor-1111111111111111",
                "prior_path": "problem_model.user_needs",
                "statement_sha256": hashlib.sha256(canonical.encode()).hexdigest(),
            },
            {
                "anchor_id": "anchor-2222222222222222",
                "prior_path": "editorial.one_sentence",
                "statement_sha256": hashlib.sha256(changed_canonical.encode()).hexdigest(),
            },
        ],
    }
    prior = {
        "problem_model": {"user_needs": unchanged},
        "editorial": {"one_sentence": changed_prior},
    }
    new = {
        "problem_model": {"user_needs": unchanged},
        "editorial": {"one_sentence": "新结论"},
    }
    review = {"prior_anchor_resolutions": []}
    (job_directory / "analysis-job.json").write_text(json.dumps(job), encoding="utf-8")
    (job_directory / "input/prior-analysis/project-analysis.json").write_text(
        json.dumps(prior, ensure_ascii=False), encoding="utf-8"
    )
    (job_directory / "output/project-analysis.json").write_text(
        json.dumps(new, ensure_ascii=False), encoding="utf-8"
    )
    review_path = job_directory / "output/content-quality-self-review.json"
    review_path.write_text(json.dumps(review), encoding="utf-8")
    monkeypatch.setattr(cid_insights, "REPOSITORY_ROOT", tmp_path)

    repaired = cid_insights.repair_exact_prior_anchor_resolutions(run_id)

    resolutions = json.loads(review_path.read_text(encoding="utf-8"))["prior_anchor_resolutions"]
    assert repaired == 1
    assert resolutions == [
        {
            "anchor_id": "anchor-1111111111111111",
            "disposition": "preserved",
            "new_paths": ["problem_model.user_needs"],
        }
    ]


def test_failed_refresh_attempt_is_isolated_and_queued_for_bounded_retry(
    monkeypatch, tmp_path
) -> None:
    assignment = {
        "worker_id": "worker-01",
        "project_id": "project-1",
        "run_id": "analysis-project-1-attempt-1",
        "attempt_number": 1,
    }
    campaign = {
        "run_id_prefix": "retry-campaign",
        "refresh_targets": [
            {
                "project_id": "project-1",
                "refresh_baseline_directory": "data/analysis-artifacts/project-1/prior",
            }
        ],
        "retry_queue": [],
        "exhausted_project_failures": [],
    }
    monkeypatch.setattr(cid_insights, "REPOSITORY_ROOT", tmp_path)
    monkeypatch.setattr(cid_insights, "_refresh_assignment_status", lambda _item: "failed")
    monkeypatch.setattr(cid_insights, "save_desktop_campaign", lambda _campaign: None)

    scheduled = cid_insights.isolate_content_refresh_assignment(
        campaign, assignment, reason="invalid bundle"
    )

    marker_path = (
        tmp_path
        / "data/runs/analysis-project-1-attempt-1"
        / cid_insights.CAMPAIGN_SUPERSESSION_FILENAME
    )
    assert scheduled is True
    assert marker_path.is_file()
    assert assignment["isolated_status"] == "retry_queued"
    assert campaign["retry_queue"] == [
        {
            "project_id": "project-1",
            "refresh_baseline_directory": "data/analysis-artifacts/project-1/prior",
            "retry_attempt": 2,
            "retry_of_run_id": "analysis-project-1-attempt-1",
        }
    ]

    scheduled_again = cid_insights.isolate_content_refresh_assignment(
        campaign, assignment, reason="same completion observed again"
    )

    assert scheduled_again is True
    assert len(campaign["retry_queue"]) == 1
    assert campaign["exhausted_project_failures"] == []


def test_worker_advance_does_not_record_a_partial_finalize_as_promotion(monkeypatch) -> None:
    assignment = {
        "worker_id": "worker-01",
        "project_id": "project-1",
        "run_id": "analysis-project-1",
    }
    campaign = {
        "run_id_prefix": "partial-finalize-campaign",
        "worker_count": 1,
        "campaign_type": "content_quality_refresh",
        "assignments": [assignment],
    }
    monkeypatch.setattr(cid_insights, "load_desktop_campaign", lambda _run_id: campaign)
    monkeypatch.setattr(cid_insights, "desktop_campaign_claim_lock", lambda _run_id: nullcontext())
    monkeypatch.setattr(cid_insights, "phase_finalize", lambda _run_id: None)
    monkeypatch.setattr(cid_insights, "_refresh_assignment_status", lambda _item: "in_progress")
    monkeypatch.setattr(
        cid_insights,
        "inspect_active_run",
        lambda _run_id: {"recommended_action": "research"},
    )
    monkeypatch.setattr(
        cid_insights,
        "record_content_refresh_project_promotion",
        lambda *_args, **_kwargs: pytest.fail("partial Finalize must not be recorded as promoted"),
    )
    monkeypatch.setattr(
        cid_insights,
        "refill_desktop_worker",
        lambda **_kwargs: pytest.fail("partial Finalize must not refill the slot"),
    )

    with pytest.raises(cid_insights.ControlPlaneError, match="Finalize did not promote"):
        cid_insights.phase_desktop_worker_advance(
            run_id="partial-finalize-campaign",
            worker_id="worker-01",
            selection_strategy="stable_sample",
        )


def test_replacement_assignment_rejects_the_same_isolated_run() -> None:
    assignment = {
        "worker_id": "worker-01",
        "project_id": "project-1",
        "run_id": "analysis-project-1-attempt-3",
    }
    campaign = {"assignments": [assignment]}

    assert (
        cid_insights._replacement_worker_assignment(
            campaign, "worker-01", "analysis-project-1-attempt-3"
        )
        is None
    )

    replacement = {**assignment, "run_id": "analysis-project-1-attempt-4"}
    campaign["assignments"].append(replacement)
    assert (
        cid_insights._replacement_worker_assignment(
            campaign, "worker-01", "analysis-project-1-attempt-3"
        )
        == replacement
    )


def test_exhausted_refresh_isolation_is_idempotent(monkeypatch, tmp_path) -> None:
    assignment = {
        "worker_id": "worker-01",
        "project_id": "project-1",
        "run_id": "analysis-project-1-attempt-3",
        "attempt_number": cid_insights.INSIGHT_REFRESH_PROJECT_MAX_ATTEMPTS,
    }
    campaign = {
        "run_id_prefix": "exhausted-campaign",
        "refresh_targets": [{"project_id": "project-1"}],
        "retry_queue": [],
        "exhausted_project_failures": [],
    }
    monkeypatch.setattr(cid_insights, "REPOSITORY_ROOT", tmp_path)
    monkeypatch.setattr(cid_insights, "_refresh_assignment_status", lambda _item: "failed")
    monkeypatch.setattr(cid_insights, "save_desktop_campaign", lambda _campaign: None)

    first = cid_insights.isolate_content_refresh_assignment(
        campaign, assignment, reason="invalid final attempt"
    )
    second = cid_insights.isolate_content_refresh_assignment(
        campaign, assignment, reason="same completion observed again"
    )

    assert first is False
    assert second is False
    assert len(campaign["exhausted_project_failures"]) == 1


def test_promoted_snapshot_corruption_is_recovered_from_immutable_run_output(
    monkeypatch, tmp_path
) -> None:
    project_id = "project-1"
    analysis_id = "analysis-project-1-current"
    job_id = "job-project-1"
    relative_path = "source-snapshots/source-upstream-record.txt"
    expected_content = b"frozen public evidence\n"
    expected_hash = hashlib.sha256(expected_content).hexdigest()
    analysis_directory = tmp_path / "data/analysis-artifacts" / project_id / analysis_id
    (analysis_directory / "source-snapshots").mkdir(parents=True)
    (analysis_directory / relative_path).write_bytes(b"\0" * len(expected_content))
    (analysis_directory / "source-snapshots.json").write_text(
        json.dumps(
            {
                "snapshots": [
                    {
                        "content_path": relative_path,
                        "content_sha256": expected_hash,
                        "byte_count": len(expected_content),
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    (analysis_directory / "agent-run.json").write_text(
        json.dumps({"job_id": job_id}), encoding="utf-8"
    )
    source = tmp_path / "data/runs/run-1/jobs/completed" / job_id / "output" / relative_path
    source.parent.mkdir(parents=True)
    source.write_bytes(expected_content)
    validated: list[Path] = []
    monkeypatch.setattr(cid_insights, "REPOSITORY_ROOT", tmp_path)
    monkeypatch.setattr(cid_insights, "load_analysis_bundle", lambda path: validated.append(path))

    repaired = cid_insights.repair_promoted_source_snapshot_corruption()

    assert repaired == 1
    assert (analysis_directory / relative_path).read_bytes() == expected_content
    assert validated == [analysis_directory]
    assert (tmp_path / "data/owner/content-refresh-recovery.json").is_file()


def test_refresh_retry_dispatch_uses_a_new_run_after_unique_targets(monkeypatch, tmp_path) -> None:
    campaign = {
        "run_id_prefix": "retry-dispatch",
        "worker_count": 1,
        "total_project_count": 1,
        "campaign_type": "content_quality_refresh",
        "execution_surface": "codex_cli",
        "target_project_ids": ["project-1"],
        "refresh_targets": [{"project_id": "project-1"}],
        "dispatched_count": 1,
        "assignments": [
            {
                "sequence": 1,
                "worker_id": "worker-01",
                "project_id": "project-1",
                "run_id": "analysis-retry-dispatch-worker-01-item-0001",
            }
        ],
        "retry_queue": [
            {
                "project_id": "project-1",
                "retry_attempt": 2,
                "retry_of_run_id": "analysis-retry-dispatch-worker-01-item-0001",
            }
        ],
    }
    monkeypatch.setattr(cid_insights, "REPOSITORY_ROOT", tmp_path)

    def fake_prepare(**kwargs):
        run_id = f"analysis-{kwargs['run_id']}"
        job_directory = tmp_path / "data/runs" / run_id / "jobs/pending/job-1"
        job_directory.mkdir(parents=True)
        (job_directory / "analysis-job.json").write_text(
            json.dumps({"job_id": "job-1", "project_id": kwargs["project_id"]}),
            encoding="utf-8",
        )
        (tmp_path / "data/runs" / run_id / "agent-request.md").write_text(
            "# Worker request\n",
            encoding="utf-8",
        )
        return run_id

    previous_decision = (
        tmp_path
        / "data/runs"
        / "analysis-retry-dispatch-worker-01-item-0001"
        / "jobs/failed/job-1/output/review-decision.json"
    )
    previous_decision.parent.mkdir(parents=True)
    previous_decision.write_text(
        json.dumps(
            {
                "disposition": "rejected",
                "reasons": ["User-facing free text contains internal Taxonomy IDs: search"],
            }
        ),
        encoding="utf-8",
    )

    monkeypatch.setattr(cid_insights, "phase_content_quality_refresh", fake_prepare)

    assignment = cid_insights.dispatch_desktop_worker_assignment(
        campaign=campaign,
        worker_id="worker-01",
        worker_pool={},
    )

    assert assignment is not None
    assert assignment["sequence"] == 2
    assert assignment["attempt_number"] == 2
    assert assignment["retry_of_run_id"].endswith("item-0001")
    assert campaign["dispatched_count"] == 1
    assert campaign["retry_queue"] == []
    retry_context = json.loads(
        (
            tmp_path
            / "data/runs"
            / "analysis-retry-dispatch-worker-01-item-0002"
            / "jobs/pending/job-1/input/retry-context.json"
        ).read_text(encoding="utf-8")
    )
    assert retry_context["retry_of_run_id"].endswith("item-0001")
    assert retry_context["attempt_number"] == 2
    assert retry_context["deterministic_failure_reasons"] == [
        "User-facing free text contains internal Taxonomy IDs: search"
    ]
    request = (
        tmp_path / "data/runs/analysis-retry-dispatch-worker-01-item-0002/agent-request.md"
    ).read_text(encoding="utf-8")
    assert "input/retry-context.json" in request


def test_refresh_retry_dispatch_discards_projects_already_promoted(monkeypatch) -> None:
    campaign = {
        "run_id_prefix": "stale-retry",
        "worker_count": 1,
        "total_project_count": 1,
        "campaign_type": "content_quality_refresh",
        "execution_surface": "codex_cli",
        "target_project_ids": ["project-1"],
        "refresh_targets": [{"project_id": "project-1"}],
        "dispatched_count": 1,
        "assignments": [],
        "promotion_order": [{"project_id": "project-1"}],
        "retry_queue": [
            {
                "project_id": "project-1",
                "retry_attempt": 2,
                "retry_of_run_id": "analysis-stale-retry-worker-01-item-0001",
            }
        ],
    }
    monkeypatch.setattr(
        cid_insights,
        "phase_content_quality_refresh",
        lambda **_kwargs: pytest.fail("A promoted project must not be prepared again."),
    )

    assignment = cid_insights.dispatch_desktop_worker_assignment(
        campaign=campaign,
        worker_id="worker-01",
        worker_pool={},
    )

    assert assignment is None
    assert campaign["retry_queue"] == []


def test_project_promotion_removes_stale_retry_and_exhausted_entries(monkeypatch) -> None:
    campaign = {
        "run_id_prefix": "promotion-cleanup",
        "assignments": [
            {
                "worker_id": "worker-01",
                "project_id": "project-1",
                "run_id": "analysis-project-1",
                "job_id": "job-project-1",
            }
        ],
        "promotion_order": [{"project_id": "project-1"}],
        "retry_queue": [{"project_id": "project-1"}, {"project_id": "project-2"}],
        "exhausted_project_failures": [
            {"project_id": "project-1"},
            {"project_id": "project-3"},
        ],
    }
    saved: list[dict[str, object]] = []
    monkeypatch.setattr(cid_insights, "update_task_progress", lambda **_kwargs: {})
    monkeypatch.setattr(
        cid_insights,
        "save_desktop_campaign",
        lambda value: saved.append(dict(value)),
    )

    cid_insights.record_content_refresh_project_promotion(campaign, "project-1")

    assert campaign["retry_queue"] == [{"project_id": "project-2"}]
    assert campaign["exhausted_project_failures"] == [{"project_id": "project-3"}]
    assert len(campaign["promotion_order"]) == 1
    assert saved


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
    monkeypatch.setattr(
        cid_insights,
        "incremental_research_job_needs_execution",
        lambda _job_directory: True,
    )

    cid_insights.phase_research(run_id, limit=1, execute_agent=False)

    scoped_request = tmp_path / "data/runs" / run_id / "agent-request.md"
    assert scoped_request.read_text(encoding="utf-8") == latest_alias.read_text(encoding="utf-8")
    assert run_id in scoped_request.read_text(encoding="utf-8")
    assert "不得再次调用 `Research`" in scoped_request.read_text(encoding="utf-8")


@pytest.mark.parametrize(
    "available,active,target",
    [(None, 0, 10), (1100, 0, 1), (1500, 6, 6), (2304, 2, 4), (6500, 4, 10)],
)
def test_incremental_memory_budget(monkeypatch, available, active, target):
    monkeypatch.setattr(cid_insights, "_available_worker_memory_mib", lambda: available)
    assert cid_insights.incremental_refill_target(10, active) == target


@pytest.mark.parametrize("probe", [False, True])
def test_execute_research_uses_one_program_managed_worker_per_selected_job(
    monkeypatch, tmp_path, probe
) -> None:
    run_id = "maintenance-parallel"
    pending_root = tmp_path / "data/runs" / run_id / "jobs/pending"
    for index in range(12):
        (pending_root / f"job-{index:02d}").mkdir(parents=True)
    executed: list[Path] = []
    monkeypatch.setattr(cid_insights, "REPOSITORY_ROOT", tmp_path)
    monkeypatch.setattr(cid_insights, "RESEARCH_HANDOFF_PATH", tmp_path / "latest.md")
    monkeypatch.setattr(cid_insights, "AGENT_SUMMARY_PATH", tmp_path / "summary.md")
    monkeypatch.setattr(
        cid_insights,
        "run_automated_incremental_research_job",
        lambda *, run_id, job_directory: executed.append(job_directory),
    )
    monkeypatch.setattr(
        cid_insights,
        "incremental_research_job_needs_execution",
        lambda _job_directory: True,
    )

    if probe:
        (pending_root / "job-00/codex-process.json").write_text("{}")
        monkeypatch.setenv("CID_INSIGHTS_INCREMENTAL_WORKERS", "1")
        cid_insights.phase_research(run_id, limit=1, execute_agent=True)
        assert executed == [pending_root / "job-01"]
        return
    cid_insights.phase_research(run_id, limit=11, execute_agent=True)

    assert sorted(path.name for path in executed) == [f"job-{index:02d}" for index in range(11)]
    assert "11 succeeded" in (tmp_path / "summary.md").read_text(encoding="utf-8")


def test_incremental_deadline_stops_twenty_workers_without_refill(monkeypatch, tmp_path):
    pending = tmp_path / "data/runs/timed/jobs/pending"
    for index in range(25):
        (pending / f"job-{index:02d}").mkdir(parents=True)
    monkeypatch.setattr(cid_insights, "REPOSITORY_ROOT", tmp_path)
    monkeypatch.setattr(cid_insights, "RESEARCH_HANDOFF_PATH", tmp_path / "latest.md")
    monkeypatch.setattr(cid_insights, "AGENT_SUMMARY_PATH", tmp_path / "summary.md")
    monkeypatch.setattr(cid_insights, "_available_worker_memory_mib", lambda: 12000)
    monkeypatch.setattr(cid_insights, "incremental_research_job_needs_execution", lambda _: True)
    monkeypatch.setenv("CID_INSIGHTS_INCREMENTAL_WORKERS", "20")
    monkeypatch.setenv("CID_INSIGHTS_RESEARCH_DEADLINE", "2026-12-27T08:00:00+08:00")
    cutoff = cid_insights.incremental_research_deadline()
    clock = SimpleNamespace(time=lambda: cutoff - 10)
    monkeypatch.setattr(cid_insights, "time", clock)
    executed = []
    barrier = threading.Barrier(20, timeout=5)

    def start(*, run_id, job_directory):
        executed.append(job_directory)
        barrier.wait()
        clock.time = lambda: cutoff
        raise cid_insights.ResearchDeadlineReached("test deadline")

    monkeypatch.setattr(cid_insights, "run_automated_incremental_research_job", start)
    with pytest.raises(cid_insights.ResearchDeadlineReached, match="20 interrupted"):
        cid_insights.phase_research("timed", limit=25, execute_agent=True)
    assert len(set(executed)) == len(executed) == 20
    assert "5 not started" in (tmp_path / "summary.md").read_text()
    with pytest.raises(cid_insights.ResearchDeadlineReached, match="already closed"):
        cid_insights.phase_research("timed", limit=25, execute_agent=True)
    monkeypatch.setenv("CID_INSIGHTS_RESEARCH_DEADLINE", "2026-12-27T08:00:00")
    with pytest.raises(cid_insights.ControlPlaneError, match="offset"):
        cid_insights.incremental_research_deadline()


def test_deadline_bounds_worker_and_closes_active_attempt(monkeypatch, tmp_path):
    request = tmp_path / "request.md"
    request.write_text("example")
    closed = []
    attempts = []
    clock = SimpleNamespace(time=lambda: 10.0)

    class Process:
        pid = 123
        returncode = None

        def communicate(self, input=None, timeout=None):
            if input is not None:
                assert timeout == 5.0
                clock.time = lambda: 15.0
                raise cid_insights.subprocess.TimeoutExpired("test", timeout)
            self.returncode = 1

        def poll(self):
            return self.returncode

    monkeypatch.setattr(cid_insights, "time", clock)
    monkeypatch.setattr(cid_insights.shutil, "which", lambda _: "codex")
    monkeypatch.setattr(cid_insights.subprocess, "Popen", lambda *a, **kw: Process())
    monkeypatch.setattr(cid_insights, "attach_process_to_parent_lifetime_job", lambda _: 456)
    monkeypatch.setattr(cid_insights, "close_windows_handle", closed.append)
    monkeypatch.setattr(cid_insights, "terminate_process_tree", closed.append)
    monkeypatch.setattr(
        cid_insights,
        "load_research_attempt_ledger",
        lambda _: SimpleNamespace(has_active_attempt=True),
    )
    monkeypatch.setattr(cid_insights, "finish_research_attempt", lambda **kw: attempts.append(kw))
    with pytest.raises(cid_insights.ResearchDeadlineReached):
        cid_insights.run_codex_research(
            request,
            environment={},
            agent_summary_path=tmp_path / "summary.md",
            working_directory=tmp_path,
            process_metadata_path=tmp_path / "codex-process.json",
            timeout_seconds=2400,
            deadline=15.0,
        )
    assert closed[:2] == [123, 456]
    assert attempts[0]["outcome"] == "interrupted"
    assert attempts[0]["failure_code"] == "owner_deadline"


@pytest.mark.parametrize("intermittent", [False, True])
def test_execute_research_drains_workers_after_repeated_failures(
    monkeypatch, tmp_path, intermittent
) -> None:
    run_id = "maintenance-failure-streak"
    pending_root = tmp_path / "data/runs" / run_id / "jobs/pending"
    for index in range(20):
        (pending_root / f"job-{index:02d}").mkdir(parents=True)
    executed = []

    def fail_job(*, run_id, job_directory):
        executed.append(job_directory)
        if not intermittent or len(executed) % 3:
            raise cid_insights.ControlPlaneError("Worker unavailable")

    monkeypatch.setattr(cid_insights, "REPOSITORY_ROOT", tmp_path)
    monkeypatch.setattr(cid_insights, "RESEARCH_HANDOFF_PATH", tmp_path / "latest.md")
    monkeypatch.setattr(cid_insights, "AGENT_SUMMARY_PATH", tmp_path / "summary.md")
    monkeypatch.setattr(cid_insights, "INCREMENTAL_RESEARCH_MAX_WORKERS", 1)
    monkeypatch.setattr(cid_insights, "incremental_research_job_needs_execution", lambda _: True)
    monkeypatch.setattr(cid_insights, "run_automated_incremental_research_job", fail_job)
    with pytest.raises(cid_insights.ControlPlaneError, match="Workers failed"):
        cid_insights.phase_research(run_id, limit=20, execute_agent=True)
    assert len(executed) == (20 if intermittent else 3)
    expected = (
        "6 succeeded, 14 failed, 0 not started"
        if intermittent
        else ("0 succeeded, 3 failed, 17 not started")
    )
    assert expected in (tmp_path / "summary.md").read_text()


def test_execute_research_skips_jobs_with_complete_worker_bundles(monkeypatch, tmp_path) -> None:
    run_id = "maintenance-resume"
    pending_root = tmp_path / "data/runs" / run_id / "jobs/pending"
    completed = pending_root / "job-complete"
    incomplete = pending_root / "job-incomplete"
    completed.mkdir(parents=True)
    incomplete.mkdir()
    executed: list[Path] = []
    monkeypatch.setattr(cid_insights, "REPOSITORY_ROOT", tmp_path)
    monkeypatch.setattr(cid_insights, "RESEARCH_HANDOFF_PATH", tmp_path / "latest.md")
    monkeypatch.setattr(cid_insights, "AGENT_SUMMARY_PATH", tmp_path / "summary.md")
    monkeypatch.setattr(
        cid_insights,
        "incremental_research_job_needs_execution",
        lambda job_directory: job_directory == incomplete,
    )
    monkeypatch.setattr(
        cid_insights,
        "run_automated_incremental_research_job",
        lambda *, run_id, job_directory: executed.append(job_directory),
    )

    cid_insights.phase_research(run_id, limit=10, execute_agent=True)

    assert executed == [incomplete]
    assert "1 succeeded" in (tmp_path / "summary.md").read_text(encoding="utf-8")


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


def test_macro_progress_ignores_outputs_superseded_by_newer_current_report(
    monkeypatch,
    tmp_path,
) -> None:
    current_path = tmp_path / "data/macro-insights/macro-report-current/macro-insight.json"
    current_path.parent.mkdir(parents=True)
    current_path.write_text(
        json.dumps(
            {
                "report_id": "macro-report-current",
                "report_type": "trend",
                "topic": None,
                "generated_at": "2026-08-12T00:00:00Z",
                "validation_status": "validated",
            }
        ),
        encoding="utf-8",
    )
    old_output_path = tmp_path / "data/macro-runs/macro-job-old/output/macro-insight.json"
    old_output_path.parent.mkdir(parents=True)
    old_output_path.write_text(
        json.dumps(
            {
                "report_id": "macro-report-old",
                "report_type": "trend",
                "topic": None,
                "generated_at": "2026-08-11T00:00:00Z",
                "validation_status": "pending_validation",
            }
        ),
        encoding="utf-8",
    )
    new_output_path = tmp_path / "data/macro-runs/macro-job-new/output/macro-insight.json"
    new_output_path.parent.mkdir(parents=True)
    new_output_path.write_text(
        json.dumps(
            {
                "report_id": "macro-report-new",
                "report_type": "monthly",
                "topic": None,
                "generated_at": "2026-08-13T00:00:00Z",
                "validation_status": "pending_validation",
            }
        ),
        encoding="utf-8",
    )
    os.utime(old_output_path, (1, 1))
    os.utime(current_path, (2, 2))
    os.utime(new_output_path, (3, 3))
    monkeypatch.setattr(cid_insights, "REPOSITORY_ROOT", tmp_path)

    progress = cid_insights.collect_macro_progress()

    assert progress["pending_validation_count"] == 1

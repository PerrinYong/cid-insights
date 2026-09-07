from __future__ import annotations

import importlib.util
from contextlib import nullcontext
from pathlib import Path
from types import ModuleType, SimpleNamespace

import pytest


def _load_owner_control() -> ModuleType:
    module_path = Path(__file__).parents[2] / "scripts" / "cid_insights.py"
    specification = importlib.util.spec_from_file_location("cid_owner_control", module_path)
    assert specification is not None
    assert specification.loader is not None
    module = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(module)
    return module


def test_desktop_project_request_resolves_bounded_batch_parameters() -> None:
    control = _load_owner_control()

    request = control.render_desktop_project_request(
        run_id_prefix="desktop-test",
        research_limit=8,
        batch_count=10,
    )

    assert "{{" not in request
    assert control.REPOSITORY_ROOT.as_posix() in request
    assert "每批最多 `8` 个" in request
    assert "最多执行\n`10` 批" in request
    assert "backfill-desktop-test-<三位序号>" in request


def test_desktop_worker_request_uses_rolling_refill_without_a_batch_barrier() -> None:
    control = _load_owner_control()
    request = control.render_desktop_workers_request(
        run_id_prefix="campaign-test",
        assignments=[
            {
                "worker_id": "worker-01",
                "project_id": "project-1",
                "run_id": "backfill-campaign-test-worker-01-item-0001",
                "request_path": "data/runs/run-1/agent-request.md",
                "session_action": "reuse",
                "thread_id": "thread-1",
                "campaign_total": 25,
            }
        ],
    )

    assert "总预算 25 个项目" in request
    assert "DesktopWorkerAdvance" in request
    assert "不等待其他 Worker" in request
    assert "{{" not in request


def test_desktop_worker_advance_finalizes_before_refill(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    control = _load_owner_control()
    calls: list[tuple[str, str]] = []
    monkeypatch.setattr(
        control,
        "load_desktop_campaign",
        lambda _prefix: {
            "assignments": [
                {
                    "worker_id": "worker-01",
                    "run_id": "backfill-campaign-test-worker-01-item-0001",
                }
            ]
        },
    )
    monkeypatch.setattr(
        control,
        "phase_finalize",
        lambda run_id: calls.append(("finalize", run_id)),
    )
    monkeypatch.setattr(
        control,
        "desktop_campaign_claim_lock",
        lambda _prefix: nullcontext(),
    )
    monkeypatch.setattr(
        control,
        "refill_desktop_worker",
        lambda **arguments: calls.append(("refill", arguments["worker_id"])),
    )

    control.phase_desktop_worker_advance(
        run_id="campaign-test",
        worker_id="worker-01",
        selection_strategy="recent_first",
    )

    assert calls == [
        ("finalize", "backfill-campaign-test-worker-01-item-0001"),
        ("refill", "worker-01"),
    ]


def test_desktop_worker_advance_does_not_refill_after_finalize_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    control = _load_owner_control()
    monkeypatch.setattr(
        control,
        "load_desktop_campaign",
        lambda _prefix: {
            "assignments": [
                {
                    "worker_id": "worker-01",
                    "run_id": "backfill-campaign-test-worker-01-item-0001",
                }
            ]
        },
    )
    monkeypatch.setattr(
        control,
        "phase_finalize",
        lambda _run_id: (_ for _ in ()).throw(control.ControlPlaneError("review")),
    )
    monkeypatch.setattr(
        control,
        "desktop_campaign_claim_lock",
        lambda _prefix: nullcontext(),
    )
    monkeypatch.setattr(
        control,
        "refill_desktop_worker",
        lambda **_arguments: pytest.fail("refill must not run after Finalize failure"),
    )

    with pytest.raises(control.ControlPlaneError, match="review"):
        control.phase_desktop_worker_advance(
            run_id="campaign-test",
            worker_id="worker-01",
            selection_strategy="recent_first",
        )


def test_desktop_worker_advance_locks_finalize_and_refill(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    control = _load_owner_control()
    calls: list[str] = []

    class RecordingLock:
        def __enter__(self) -> None:
            calls.append("lock-enter")

        def __exit__(self, *_arguments: object) -> None:
            calls.append("lock-exit")

    monkeypatch.setattr(
        control,
        "desktop_campaign_claim_lock",
        lambda _prefix: RecordingLock(),
    )
    monkeypatch.setattr(
        control,
        "load_desktop_campaign",
        lambda _prefix: {
            "assignments": [
                {
                    "worker_id": "worker-01",
                    "run_id": "backfill-campaign-test-worker-01-item-0001",
                }
            ]
        },
    )
    monkeypatch.setattr(control, "phase_finalize", lambda _run_id: calls.append("finalize"))
    monkeypatch.setattr(
        control,
        "refill_desktop_worker",
        lambda **_arguments: calls.append("refill"),
    )

    control.phase_desktop_worker_advance(
        run_id="campaign-test",
        worker_id="worker-01",
        selection_strategy="recent_first",
    )

    assert calls == ["lock-enter", "finalize", "refill", "lock-exit"]


def test_refill_desktop_worker_rejects_a_worker_with_an_active_run(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    control = _load_owner_control()
    campaign = {
        "schema_version": "1.0",
        "run_id_prefix": "campaign-test",
        "worker_count": 2,
        "total_project_count": 4,
        "dispatched_count": 2,
        "selection_strategy": "recent_first",
        "assignments": [
            {
                "worker_id": "worker-01",
                "run_id": "backfill-campaign-test-worker-01-item-0001",
            }
        ],
    }
    monkeypatch.setattr(control, "load_desktop_campaign", lambda _prefix: campaign)
    monkeypatch.setattr(
        control,
        "inspect_active_run",
        lambda run_id: {"run_id": run_id, "recommended_action": "research"},
    )

    with pytest.raises(control.ControlPlaneError, match="still owns active Run"):
        control.refill_desktop_worker(
            run_id_prefix="campaign-test",
            worker_id="worker-01",
            selection_strategy="recent_first",
        )


def test_refill_desktop_worker_dispatches_immediately_after_its_run_is_terminal(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    control = _load_owner_control()
    campaign = {
        "schema_version": "1.0",
        "run_id_prefix": "campaign-test",
        "worker_count": 2,
        "total_project_count": 4,
        "dispatched_count": 2,
        "selection_strategy": "recent_first",
        "assignments": [
            {
                "worker_id": "worker-01",
                "run_id": "backfill-campaign-test-worker-01-item-0001",
            }
        ],
    }
    assignment = {
        "worker_id": "worker-01",
        "run_id": "backfill-campaign-test-worker-01-item-0003",
        "request_path": "data/runs/run-3/agent-request.md",
    }
    saved: list[dict] = []
    monkeypatch.setattr(control, "load_desktop_campaign", lambda _prefix: campaign)
    monkeypatch.setattr(control, "inspect_active_run", lambda _run_id: None)
    monkeypatch.setattr(control, "load_desktop_worker_pool", lambda: {})
    monkeypatch.setattr(
        control,
        "dispatch_desktop_worker_assignment",
        lambda **_arguments: assignment,
    )
    monkeypatch.setattr(control, "save_desktop_campaign", lambda value: saved.append(value))
    monkeypatch.setattr(control, "write_desktop_campaign_handoff", lambda _value: None)

    control.refill_desktop_worker(
        run_id_prefix="campaign-test",
        worker_id="worker-01",
        selection_strategy="recent_first",
    )

    assert saved == [campaign]


def test_backfill_allows_healthy_capacity_while_peer_runs_await_processing_or_review(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    control = _load_owner_control()
    pipeline_calls: list[tuple[str, ...]] = []
    monkeypatch.setattr(control, "require_baseline", lambda _message: None)
    monkeypatch.setattr(
        control,
        "inspect_runs",
        lambda: {
            "selected_active_run_id": None,
            "runs": [
                {
                    "run_id": "backfill-peer",
                    "run_kind": "backfill",
                    "recommended_action": "review",
                }
            ],
        },
    )
    monkeypatch.setattr(
        control,
        "inspect_coverage",
        lambda: {
            "coverage_complete": False,
            "remaining_unqueued_project_count": 5,
        },
    )
    monkeypatch.setattr(
        control, "run_pipeline", lambda *arguments: pipeline_calls.append(arguments)
    )

    control.phase_backfill("backfill-next", 1, "recent_first")

    assert pipeline_calls[0][0] == "prepare-backfill"


def test_owner_parser_exposes_cli_and_desktop_batch_surfaces() -> None:
    control = _load_owner_control()
    parser = control.create_argument_parser()

    cli = parser.parse_args(
        [
            "analyzeloop",
            "--run-id",
            "bulk-test",
            "--limit",
            "8",
            "--batch-count",
            "10",
            "--execute-agent",
        ]
    )
    desktop = parser.parse_args(
        [
            "desktopanalyze",
            "--run-id",
            "desktop-test",
            "--limit",
            "8",
            "--batch-count",
            "10",
        ]
    )

    assert cli.phase == "analyzeloop"
    assert cli.execute_agent is True
    assert desktop.phase == "desktopanalyze"
    assert desktop.execute_agent is False


def test_owner_parser_exposes_agent_assisted_progress_surface() -> None:
    control = _load_owner_control()
    arguments = control.create_argument_parser().parse_args(
        [
            "progress",
            "--completed-step",
            "Finalize",
            "--run-id",
            "backfill-test",
            "--outcome",
            "partial",
            "--progress-note",
            "Two items require review.",
        ]
    )

    assert arguments.phase == "progress"
    assert arguments.completed_step == "Finalize"
    assert arguments.run_id == "backfill-test"
    assert arguments.outcome == "partial"
    assert arguments.progress_note == "Two items require review."


def test_owner_parser_exposes_review_resume_surface() -> None:
    control = _load_owner_control()
    arguments = control.create_argument_parser().parse_args(
        [
            "resumereview",
            "--run-id",
            "backfill-test",
            "--job-id",
            "job-test",
            "--review-note",
            "Corrected deterministic validation failures.",
        ]
    )

    assert arguments.phase == "resumereview"
    assert arguments.run_id == "backfill-test"
    assert arguments.job_id == "job-test"
    assert arguments.review_note == "Corrected deterministic validation failures."


def test_control_step_catalog_drives_parser_and_describes_every_phase(capsys) -> None:
    control = _load_owner_control()
    catalog = control.load_control_steps()
    step_ids = [step["id"] for step in catalog["steps"]]
    parser = control.create_argument_parser()

    for step_id in step_ids:
        assert parser.parse_args([step_id]).phase == step_id

    arguments = parser.parse_args(["steps", "--step", "analyze"])
    control.phase_steps(arguments.step, arguments.json_output)
    output = capsys.readouterr().out
    assert "Step: analyze" in output
    assert "-Phase Analyze" in output
    assert "cid-insights.bat analyze --run-id" in output
    assert "cid-insights.sh analyze --run-id" in output
    assert "prompts/project-insight-run.md" in output


def test_control_step_catalog_supports_machine_readable_discovery(capsys) -> None:
    control = _load_owner_control()

    control.phase_steps("compile", True)

    payload = __import__("json").loads(capsys.readouterr().out)
    assert payload["id"] == "compile"
    assert payload["execution"] == "deterministic_program"
    assert payload["commands"]["powershell"].endswith("-Phase Compile")
    assert payload["commands"]["posix"].endswith("cid-insights.sh compile")

    control.phase_steps("progress", True)
    progress = __import__("json").loads(capsys.readouterr().out)
    assert progress["execution"] == "deterministic_program"
    assert "prompt" not in progress


def test_control_step_catalog_exposes_exactly_two_framework_layers(capsys) -> None:
    control = _load_owner_control()
    catalog = control.load_control_steps()

    assert set(catalog["layers"]) == {"analysis", "product"}
    assert all(step["layers"] for step in catalog["steps"])
    assert all(set(step["layers"]) <= set(catalog["layers"]) for step in catalog["steps"])

    control.phase_steps(None, False, "analysis")
    analysis_output = capsys.readouterr().out
    assert "数据生产与分析 [analysis]" in analysis_output
    assert "prepare" in analysis_output
    assert "databasemigrate" not in analysis_output

    control.phase_steps(None, False, "product")
    product_output = capsys.readouterr().out
    assert "Web 产品 [product]" in product_output
    assert "databasemigrate" in product_output
    assert "macroresearch" not in product_output


def test_verify_steps_preserve_layer_specific_and_end_to_end_entrypoints() -> None:
    control = _load_owner_control()
    catalog = {step["id"]: step for step in control.load_control_steps()["steps"]}

    assert catalog["analysisverify"]["layers"] == ["analysis"]
    assert catalog["productverify"]["layers"] == ["product"]
    assert catalog["verify"]["layers"] == ["analysis", "product"]


def test_local_production_environment_supplies_defaults_without_overriding_process_values(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    control = _load_owner_control()
    environment_path = tmp_path / "production.env"
    environment_path.write_text(
        "CID_API_BASE_URL=https://configured.example\nCID_API_WRITE_TOKEN=file-token\n",
        encoding="utf-8",
    )
    monkeypatch.delenv("CID_API_BASE_URL", raising=False)
    monkeypatch.setenv("CID_API_WRITE_TOKEN", "explicit-token")

    control.load_local_production_environment(environment_path)

    assert control.os.environ["CID_API_BASE_URL"] == "https://configured.example"
    assert control.os.environ["CID_API_WRITE_TOKEN"] == "explicit-token"


def test_ecs_smoke_uses_configured_public_url(monkeypatch: pytest.MonkeyPatch) -> None:
    control = _load_owner_control()
    commands: list[tuple[str, ...]] = []

    def load_environment() -> None:
        monkeypatch.setenv("VITE_CID_API_BASE_URL", "https://cidi.example/")

    monkeypatch.setattr(control, "load_local_production_environment", load_environment)
    monkeypatch.setattr(control, "run_command", lambda *command: commands.append(command))

    control.phase_ecs_smoke()

    assert control.os.environ["CID_WEB_BASE_URL"] == "https://cidi.example"
    assert commands == [
        (
            "npm",
            "--prefix",
            "apps/web",
            "run",
            "test:e2e:deployed",
            "--",
            "--retries=2",
        )
    ]


def test_finalize_only_processes_and_promotes_the_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    control = _load_owner_control()
    run_id = "backfill-test"
    (tmp_path / "data" / "runs" / run_id).mkdir(parents=True)
    pipeline_calls: list[tuple[str, ...]] = []
    published_runs: list[str] = []
    states = iter([{"recommended_action": "publish"}, {"recommended_action": "publish"}])

    monkeypatch.setattr(control, "REPOSITORY_ROOT", tmp_path)
    monkeypatch.setattr(control, "inspect_active_run", lambda _run_id: next(states))
    monkeypatch.setattr(
        control, "run_pipeline", lambda *arguments: pipeline_calls.append(arguments)
    )
    monkeypatch.setattr(
        control,
        "publish_run",
        lambda _run, run_directory: published_runs.append(run_directory),
    )

    control.phase_finalize(run_id)

    assert pipeline_calls == [("process-run", "--run-directory", f"data/runs/{run_id}")]
    assert published_runs == [f"data/runs/{run_id}"]


@pytest.mark.parametrize(
    ("run_kind", "expected_command"),
    [("backfill", "promote-approved"), ("daily", "promote-run")],
)
def test_run_promotion_does_not_call_publication_commands(
    run_kind: str, expected_command: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    control = _load_owner_control()
    pipeline_calls: list[tuple[str, ...]] = []
    monkeypatch.setattr(
        control, "run_pipeline", lambda *arguments: pipeline_calls.append(arguments)
    )

    control.publish_run({"run_kind": run_kind}, "data/runs/test")

    assert pipeline_calls == [(expected_command, "--run-directory", "data/runs/test")]


def test_submit_current_does_not_publish_analytics_or_web_release(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    control = _load_owner_control()
    normalized_path = tmp_path / "data" / "current" / "source-snapshot.json"
    normalized_path.parent.mkdir(parents=True)
    normalized_path.write_text(
        '{"source_snapshot_id":"source-test","records":[]}', encoding="utf-8"
    )
    raw_manifest = tmp_path / "snapshot.json"
    raw_manifest.write_text("{}", encoding="utf-8")
    commands: list[tuple[str, ...]] = []

    monkeypatch.setattr(control, "REPOSITORY_ROOT", tmp_path)
    monkeypatch.setenv("CID_API_BASE_URL", "https://cidi.example")
    monkeypatch.setattr(control, "require_online_submission_environment", lambda: None)
    monkeypatch.setattr(control, "current_raw_snapshot_manifest", lambda: raw_manifest)
    monkeypatch.setattr(control, "load_quality_policy", lambda _path: object())
    monkeypatch.setattr(control, "run_command", lambda *command: commands.append(command))
    monkeypatch.setattr(
        control,
        "phase_publish_online",
        lambda: pytest.fail("SubmitCurrent must not publish analytics or a Web Release"),
    )

    control.phase_submit_current()

    assert [command[3] for command in commands] == ["raw", "normalized"]


def test_submission_ledger_skips_only_an_exact_acknowledged_asset(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    control = _load_owner_control()
    resource_path = tmp_path / "analysis"
    resource_path.mkdir()
    commands: list[tuple[str, ...]] = []
    ledger = {"schema_version": "1.0", "submissions": {}}

    monkeypatch.setattr(control, "REPOSITORY_ROOT", tmp_path)
    monkeypatch.setenv("CID_API_BASE_URL", "https://cidi.example/")
    monkeypatch.setattr(control, "run_command", lambda *command: commands.append(command))

    assert control.submit_if_unconfirmed(
        submission_kind="project-insight",
        resource_path=resource_path,
        idempotency_key="analysis-1",
        content_fingerprint="sha-1",
        ledger=ledger,
    )
    assert not control.submit_if_unconfirmed(
        submission_kind="project-insight",
        resource_path=resource_path,
        idempotency_key="analysis-1",
        content_fingerprint="sha-1",
        ledger=ledger,
    )
    assert control.submit_if_unconfirmed(
        submission_kind="project-insight",
        resource_path=resource_path,
        idempotency_key="analysis-1",
        content_fingerprint="sha-2",
        ledger=ledger,
    )

    assert len(commands) == 2
    persisted = control.load_submission_ledger(tmp_path / ".local/submission-ledger.json")
    entry = persisted["submissions"]["https://cidi.example|project-insight|analysis-1"]
    assert entry["content_fingerprint"] == "sha-2"


def test_project_insight_submissions_use_bounded_pool_and_checkpoint_ledger(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    control = _load_owner_control()
    submitted: list[str] = []
    ledger = {
        "schema_version": "1.0",
        "submissions": {
            "https://cidi.example|project-insight|analysis-1": {"content_fingerprint": "sha-1"}
        },
    }
    analyses = [
        (
            SimpleNamespace(analysis_id=f"analysis-{index}"),
            tmp_path / f"analysis-{index}" / "project-analysis.json",
            f"sha-{index}",
        )
        for index in range(1, 5)
    ]

    monkeypatch.setattr(control, "REPOSITORY_ROOT", tmp_path)
    monkeypatch.setenv("CID_API_BASE_URL", "https://cidi.example/")
    monkeypatch.setattr(
        control,
        "submit_project_insight_via_api",
        lambda _path, analysis_id: submitted.append(analysis_id),
    )

    uploaded, confirmed = control.submit_project_insights_concurrently(
        analyses,
        ledger=ledger,
        worker_count=2,
    )

    assert uploaded == 3
    assert confirmed == 1
    assert sorted(submitted) == ["analysis-2", "analysis-3", "analysis-4"]
    persisted = control.load_submission_ledger(tmp_path / ".local/submission-ledger.json")
    assert len(persisted["submissions"]) == 4


def test_invalid_submission_ledger_replays_safely(tmp_path: Path) -> None:
    control = _load_owner_control()
    ledger_path = tmp_path / "submission-ledger.json"
    ledger_path.write_text("not-json", encoding="utf-8")

    assert control.load_submission_ledger(ledger_path) == {
        "schema_version": "1.0",
        "submissions": {},
    }


def test_progress_does_not_turn_missing_serving_into_backfill_work(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    control = _load_owner_control()
    coverage = {
        "project_count": 10,
        "eligible_analyzed_project_count": 2,
        "remaining_project_count": 8,
        "remaining_unqueued_project_count": 8,
        "active_queued_project_count": 0,
        "ineligible_formal_project_count": 0,
        "stale_formal_project_count": 0,
        "analysis_coverage": 0.2,
        "coverage_complete": False,
        "research_budget_per_cycle": 8,
        "minimum_full_budget_cycle_count": 1,
        "minimum_model_family": "gpt-5.6",
        "quality_policy_version": "1.3",
    }
    runs = {
        "run_count": 0,
        "active_run_count": 0,
        "completed_run_count": 0,
        "attention_run_count": 0,
        "operator_attention_required": False,
        "safe_to_start_daily_run": True,
        "runs": [],
    }

    monkeypatch.setattr(control, "REPOSITORY_ROOT", tmp_path)
    monkeypatch.setattr(control, "inspect_coverage", lambda: coverage)
    monkeypatch.setattr(control, "read_pipeline_json", lambda *_args: runs)
    monkeypatch.setattr(
        control,
        "collect_macro_progress",
        lambda: {"pending_validation_count": 0},
    )

    snapshot = control.build_progress_snapshot(
        completed_step="Status", run_id="wave-test", outcome="success", progress_note=None
    )

    suggested_steps = [action["step"] for action in snapshot["suggested_next_actions"]]
    assert suggested_steps == ["Analyze"]


def test_progress_document_has_a_bounded_deterministic_history() -> None:
    control = _load_owner_control()
    snapshot = {
        "generated_at": "2026-08-02T08:00:00Z",
        "operating_mode": "manual_owner_triggered",
        "source_normalization": {
            "normalized_record_count": 12,
            "unparsed_project_entry_count": 1,
            "source_revision": "revision-1",
        },
        "project_insight": {
            "project_count": 10,
            "eligible_analyzed_project_count": 2,
            "remaining_project_count": 8,
            "active_queued_project_count": 0,
            "ineligible_formal_project_count": 1,
            "stale_formal_project_count": 0,
            "analysis_coverage": 0.2,
            "research_budget_per_cycle": 8,
            "minimum_full_budget_cycle_count": 1,
            "estimated_total_research_hours_remaining": 2.5,
            "minimum_model_family": "gpt-5.6",
            "quality_policy_version": "1.3",
        },
        "run_state": {
            "run_count": 12,
            "completed_run_count": 10,
            "active_run_count": 2,
            "attention_run_count": 0,
        },
        "analytics_and_serving": {
            "status": "available",
            "data_version": "data-1",
            "document_count": 14,
        },
        "macro_insight": {
            "job_count": 1,
            "report_count": 1,
            "validated_report_count": 1,
            "pending_validation_count": 0,
        },
        "online_delivery": {
            "database": "not_checked",
            "api_submission": "not_checked",
            "web_deployment": "not_checked",
        },
        "suggested_next_actions": [{"step": "Analyze", "reason": "Continue coverage."}],
    }
    events = [
        {
            "generated_at": f"2026-08-02T08:{index:02d}:00Z",
            "step": "Finalize",
            "run_id": f"run-{index}",
            "outcome": "success",
            "note": f"event-{index}",
        }
        for index in range(12)
    ]

    document = control.render_progress_document(snapshot, events)

    assert "| event-0 |" not in document
    assert "| event-1 |" not in document
    assert "| event-2 |" in document
    assert document.count("| `Finalize` |") == 10
    assert "固定模板和最多 10 条事件" in document

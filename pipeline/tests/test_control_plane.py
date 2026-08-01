import importlib.util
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
    assert Path(environment["UV_CACHE_DIR"]).is_relative_to(cid_insights.REPOSITORY_ROOT)
    assert environment["PYTHONPATH"].endswith("existing-python-path")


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

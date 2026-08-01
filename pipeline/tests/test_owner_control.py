from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType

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
    assert commands == [("npm", "--prefix", "apps/web", "run", "test:e2e:deployed")]

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType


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

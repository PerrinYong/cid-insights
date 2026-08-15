"""Protect the repository boundaries used by maintainers and automation."""

from __future__ import annotations

import json
from pathlib import Path

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]


def test_runtime_concerns_have_distinct_top_level_boundaries() -> None:
    expected_paths = (
        "data",
        "docs",
        "prompts",
        "scripts",
        "pipeline/src/cid_insights",
        "apps/web",
    )

    for relative_path in expected_paths:
        assert (REPOSITORY_ROOT / relative_path).exists(), relative_path


def test_legacy_mixed_concern_directories_are_absent() -> None:
    deprecated_paths = (
        "apps/pipeline",
        "automation",
        "config/prompts",
    )

    for relative_path in deprecated_paths:
        assert not (REPOSITORY_ROOT / relative_path).exists(), relative_path


def test_schedule_uses_versioned_prompt_asset() -> None:
    schedule_path = REPOSITORY_ROOT / "config/schedules/daily.json"
    schedule = json.loads(schedule_path.read_text(encoding="utf-8"))
    prompt_path = schedule["automation_prompt"]

    assert prompt_path.startswith("prompts/")
    assert (REPOSITORY_ROOT / prompt_path).is_file()


def test_owner_control_plane_has_cross_platform_entry_points() -> None:
    entry_points = (
        "scripts/cid-insights.ps1",
        "scripts/cid-insights.bat",
        "scripts/cid-insights.sh",
        "scripts/cid_insights.py",
    )

    for relative_path in entry_points:
        assert (REPOSITORY_ROOT / relative_path).is_file(), relative_path


def test_web_serving_and_router_responsibilities_are_separated() -> None:
    expected_paths = (
        "apps/web/src/types/serving.ts",
        "apps/web/src/types/view-models.ts",
        "apps/web/src/data/serving-client.ts",
        "apps/web/src/data/serving-presentation.ts",
        "apps/web/src/data/serving.ts",
        "apps/web/src/router/routes.ts",
        "apps/web/src/router/index.ts",
    )

    for relative_path in expected_paths:
        assert (REPOSITORY_ROOT / relative_path).is_file(), relative_path


def test_public_showcase_is_registered_as_an_isolated_submodule() -> None:
    gitmodules = (REPOSITORY_ROOT / ".gitmodules").read_text(encoding="utf-8")
    expected_url = "git@github.com:PerrinYong/chinese-independent-developer-insights.git"

    assert "path = public/chinese-independent-developer-insights" in gitmodules
    assert f"url = {expected_url}" in gitmodules

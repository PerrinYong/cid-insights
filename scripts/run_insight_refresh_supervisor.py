"""Detached entry point for the automatic Project Insight refresh Worker pool."""

from __future__ import annotations

import argparse
import importlib.util
import sys
from pathlib import Path

CONTROL_PLANE_PATH = Path(__file__).with_name("cid_insights.py")
CONTROL_PLANE_SPEC = importlib.util.spec_from_file_location(
    "cid_insights_refresh_control_plane",
    CONTROL_PLANE_PATH,
)
assert CONTROL_PLANE_SPEC is not None and CONTROL_PLANE_SPEC.loader is not None
CONTROL_PLANE = importlib.util.module_from_spec(CONTROL_PLANE_SPEC)
CONTROL_PLANE_SPEC.loader.exec_module(CONTROL_PLANE)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-id", required=True)
    arguments = parser.parse_args()
    try:
        CONTROL_PLANE.run_automated_content_refresh_campaign(arguments.run_id)
    except Exception as error:  # noqa: BLE001 - detached boundary must persist failure state
        CONTROL_PLANE.save_insight_refresh_supervisor_state(
            arguments.run_id.removeprefix("backfill-"),
            status="failed",
            message=f"Supervisor terminated: {type(error).__name__}: {error}",
        )
        raise
    return 0


if __name__ == "__main__":
    sys.exit(main())

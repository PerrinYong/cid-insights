"""Run an explicit sequence of product phases through the normal control plane."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CONTROL = ROOT / "scripts/cid_insights.py"
PHASES = {
    "verify": "verify",
    "verify-api": "apiverify",
    "verify-web": "webverify",
    "verify-product": "productverify",
    "preflight": "ecspreflight",
    "build-api": "ecsbuildapi",
    "build-web": "ecsbuildweb",
    "package": "ecspackage",
    "build": "ecsbuild",
    "check": "ecscheck",
    "stage": "ecsstage",
    "activate": "ecsactivate",
    "status": "ecsstatus",
    "smoke": "ecssmoke",
    "database-status": "databasestatus",
    "tls": "ecstlsconfigure",
}
RELEASE_STEPS = {"build-api", "build-web", "package", "build", "check", "stage", "activate"}


def plan(steps: list[str], release_id: str | None) -> tuple[str | None, list[list[str]]]:
    if not steps or len(set(steps)) != len(steps):
        raise ValueError("Select at least one step, without duplicates")
    selected = set(steps)
    if unknown := selected.difference(PHASES):
        raise ValueError(f"Unknown steps: {sorted(unknown)}")
    if "build" in selected and selected.intersection({"build-api", "build-web", "package"}):
        raise ValueError("Use build or its individual steps, not both")
    if selected & RELEASE_STEPS:
        if release_id is None:
            if "build" not in selected and not {"build-api", "build-web", "package"} <= selected:
                raise ValueError("Provide --release-id for an existing or partial build")
            release_id = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ-cn")
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,60}-cn", release_id):
            raise ValueError("Expected an alphanumeric release ID ending in -cn")
    elif release_id is not None:
        raise ValueError("No selected step uses --release-id")
    order = {
        "build-api": 0,
        "build-web": 0,
        "package": 1,
        "build": 1,
        "check": 2,
        "stage": 3,
        "activate": 4,
    }
    ranks = [order[s] for s in steps if s in order]
    if ranks != sorted(ranks):
        raise ValueError("Expected build, package, check, stage, activate in dependency order")
    if selected.intersection({"build", "package", "build-api", "build-web"}) and (
        ("activate" in selected and "stage" not in selected)
        or (selected & {"check", "stage"} and not selected & {"package", "build"})
    ):
        raise ValueError("Cannot consume a new build without packaging / staging it first")
    commands = []
    for step in steps:
        cmd = [sys.executable, str(CONTROL), PHASES[step], "--target", "cn"]
        if step in RELEASE_STEPS:
            cmd.extend(["--release-id", release_id])
        commands.append(cmd)
    return release_id, commands


def main(single: str | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    if single is None:
        parser.add_argument("steps", nargs="+", choices=PHASES)
    parser.add_argument("--release-id")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    steps = [single] if single else args.steps
    try:
        release_id, commands = plan(steps, args.release_id)
    except ValueError as error:
        parser.error(str(error))
    print(
        json.dumps(
            {"target": "cn", "release_id": release_id, "steps": steps, "dry_run": args.dry_run}
        ),
        flush=True,
    )
    for step, command in zip(steps, commands, strict=True):
        print(f"[{step}] {subprocess.list2cmdline(command)}", flush=True)
        if not args.dry_run:
            result = subprocess.run(command, cwd=ROOT)
            if result.returncode:
                print(f"Failed at {step} (exit {result.returncode})", file=sys.stderr)
                return result.returncode
    return 0


if __name__ == "__main__":
    sys.exit(main())

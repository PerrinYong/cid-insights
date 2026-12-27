"""Run an explicit sequence of product phases through the normal control plane."""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from contextlib import ExitStack, contextmanager, nullcontext
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CONTROL = ROOT / "scripts/cid_insights.py"
PHASES = {
    "verify": "verify",
    "verify-ci": "civerify",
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
DEPLOY_STEPS = ("check", "stage", "activate", "status", "smoke")
JENKINS_FILES = {
    "CID_PRODUCTION_FILE": "production.cn.env",
    "CID_SSH_FILE": "cid-insights-ecs-ed25519",
    "CID_HOSTS_FILE": "known_hosts",
    "CID_CERT_FILE": "cidinsight.cn.pem",
    "CID_KEY_FILE": "cidinsight.cn.key",
    "CID_CA_FILE": "aliyun-rds-ca.pem",
}


@contextmanager
def jenkins_files():
    """Expose file bindings to the existing CN control plane without copying secrets."""
    local = ROOT / ".local"
    if local.is_symlink() or not local.is_dir():
        raise ValueError("Expected a real .local directory containing the restored archive")
    with ExitStack() as cleanup:
        for variable, name in JENKINS_FILES.items():
            source = Path(os.environ.get(variable, ""))
            if (
                not source.is_absolute()
                or not source.is_file()
                or source.resolve().is_relative_to(ROOT)
            ):
                raise ValueError(f"Missing or unsafe Jenkins file binding: {variable}")
            link = local / name
            if link.exists() or link.is_symlink():
                raise ValueError(f"Reserved Jenkins path is already occupied: {name}")
            link.symlink_to(source)
            cleanup.callback(link.unlink, missing_ok=True)
        yield


def plan(steps: list[str], release_id: str | None) -> tuple[str | None, list[list[str]]]:
    if not steps or len(set(steps)) != len(steps):
        raise ValueError("Select at least one step, without duplicates")
    selected = set(steps)
    if unknown := selected.difference(PHASES):
        raise ValueError(f"Unknown steps: {sorted(unknown)}")
    if "build" in selected and selected.intersection({"build-api", "build-web", "package"}):
        raise ValueError("Use build or its individual steps, not both")
    if selected & RELEASE_STEPS or ("smoke" in selected and release_id is not None):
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
    if (
        "smoke" in selected
        and selected & (RELEASE_STEPS - {"check"})
        and ("activate" not in selected or steps.index("smoke") < steps.index("activate"))
    ):
        raise ValueError("Smoke tests of a new release must follow activation")
    if selected.intersection({"build", "package", "build-api", "build-web"}) and (
        ("activate" in selected and "stage" not in selected)
        or (selected & {"check", "stage"} and not selected & {"package", "build"})
    ):
        raise ValueError("Cannot consume a new build without packaging / staging it first")
    commands = []
    for step in steps:
        cmd = [sys.executable, str(CONTROL), PHASES[step], "--target", "cn"]
        if step in RELEASE_STEPS or (step == "smoke" and release_id):
            cmd.extend(["--release-id", release_id])
        commands.append(cmd)
    return release_id, commands


def main(single: str | tuple[str, ...] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    if single is None:
        parser.add_argument("steps", nargs="+", choices=PHASES)
    parser.add_argument("--release-id")
    if single == DEPLOY_STEPS:
        parser.add_argument("--jenkins", action="store_true", help="Use Jenkins Secret files")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    steps = list(single) if isinstance(single, tuple) else [single] if single else args.steps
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
    bind = getattr(args, "jenkins", False) and not args.dry_run
    try:
        with jenkins_files() if bind else nullcontext():
            for step, command in zip(steps, commands, strict=True):
                print(f"[{step}] {subprocess.list2cmdline(command)}", flush=True)
                if not args.dry_run:
                    env = os.environ.copy()
                    if "smoke" in steps and release_id:
                        env["CID_REQUIRE_SMOKE"] = "1"
                    result = subprocess.run(command, cwd=ROOT, env=env)
                    if result.returncode:
                        print(f"Failed at {step} (exit {result.returncode})", file=sys.stderr)
                        return result.returncode
    except (OSError, ValueError) as error:
        parser.error(str(error))
    return 0


if __name__ == "__main__":
    sys.exit(main())

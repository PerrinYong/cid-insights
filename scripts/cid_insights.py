"""Cross-platform owner control plane for CID Insights."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable
from concurrent.futures import FIRST_COMPLETED, Future, ThreadPoolExecutor, wait
from contextlib import contextmanager, suppress
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPOSITORY_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPOSITORY_ROOT / "pipeline/src"))

from cid_insights.analysis_catalog import (  # noqa: E402
    iter_analysis_paths,
    load_content_quality_refresh_baseline_directories,
    load_latest_eligible_analysis_bundles,
    prune_project_analysis_directories,
)
from cid_insights.analysis_jobs import (  # noqa: E402
    PROJECT_INSIGHT_PROMPT_VERSION,
    analysis_input_fingerprint,
    source_record_input,
)
from cid_insights.analysis_provenance import (  # noqa: E402
    analysis_bundle_meets_publication_policy,
)
from cid_insights.analytics_identity import analytics_submission_run_id  # noqa: E402
from cid_insights.contracts.analysis import AnalysisJob  # noqa: E402
from cid_insights.contracts.files import (  # noqa: E402
    analysis_bundle_sha256,
    analysis_output_is_complete,
    load_analysis_bundle,
)
from cid_insights.contracts.review import ReviewDisposition  # noqa: E402
from cid_insights.contracts.source import ParsedSourceSnapshot  # noqa: E402
from cid_insights.model_policy import (  # noqa: E402
    MACRO_INSIGHT_MODEL_POLICY,
    PROJECT_INSIGHT_MODEL_POLICY,
)
from cid_insights.project_classifications import (  # noqa: E402
    current_classifications,
    load_classifications,
)
from cid_insights.quality import (  # noqa: E402
    load_quality_policy,
    load_taxonomy,
    review_analysis_bundle,
)
from cid_insights.research_attempts import (  # noqa: E402
    archive_failed_research_output,
    finish_research_attempt,
    load_research_attempt_ledger,
)
from cid_insights.source_records import representative_source_records  # noqa: E402
from cid_insights.workflows.run_status import inspect_run_directory  # noqa: E402

SCHEDULE_PATH = REPOSITORY_ROOT / "config/schedules/daily.json"
CONTROL_STEPS_PATH = REPOSITORY_ROOT / "scripts/control-steps.json"
RESEARCH_RUN_PROMPT_PATH = REPOSITORY_ROOT / "prompts/project-insight-run.md"
MACRO_RUN_PROMPT_PATH = REPOSITORY_ROOT / "prompts/macro-insight-run.md"
DESKTOP_PROJECT_PROMPT_PATH = REPOSITORY_ROOT / "prompts/project-insight-desktop-session.md"
DESKTOP_WORKERS_PROMPT_PATH = REPOSITORY_ROOT / "prompts/project-insight-desktop-workers.md"
CONTENT_REFRESH_WORKER_PROMPT_PATH = (
    REPOSITORY_ROOT / "prompts/project-insight-content-refresh-worker.md"
)
RESEARCH_HANDOFF_PATH = REPOSITORY_ROOT / "data/owner/analysis-run-request.md"
MACRO_HANDOFF_PATH = REPOSITORY_ROOT / "data/owner/macro-insight-request.md"
DESKTOP_PROJECT_REQUEST_PATH = REPOSITORY_ROOT / "data/owner/project-insight-desktop-request.md"
DESKTOP_WORKERS_REQUEST_PATH = REPOSITORY_ROOT / "data/owner/desktop-workers-request.md"
DESKTOP_WORKERS_MANIFEST_PATH = REPOSITORY_ROOT / "data/owner/desktop-workers-manifest.json"
DESKTOP_WORKER_POOL_PATH = REPOSITORY_ROOT / "data/owner/desktop-worker-pool.json"
DESKTOP_CAMPAIGNS_DIRECTORY = REPOSITORY_ROOT / "data/owner/desktop-worker-campaigns"
INSIGHT_REFRESH_PROGRESS_PATH = REPOSITORY_ROOT / "docs/operations/项目 Insight 内容刷新进度.md"
INSIGHT_REFRESH_PROGRESS_EVENTS_PATH = (
    REPOSITORY_ROOT / "data/owner/insight-refresh-progress-events.json"
)
INSIGHT_REFRESH_SUPERVISOR_PATH = REPOSITORY_ROOT / "scripts/run_insight_refresh_supervisor.py"
INSIGHT_REFRESH_SUPERVISOR_DIRECTORY = REPOSITORY_ROOT / "data/owner/insight-refresh-supervisors"
TASK_PROGRESS_PATH = REPOSITORY_ROOT / "data/owner/task-progress.json"
TASK_PROGRESS_LOCK_PATH = REPOSITORY_ROOT / "data/owner/task-progress.lock"
CAMPAIGN_SUPERSESSION_FILENAME = "campaign-supersession.json"
AGENT_SUMMARY_PATH = REPOSITORY_ROOT / "data/owner/agent-last-message.md"
MACRO_AGENT_SUMMARY_PATH = REPOSITORY_ROOT / "data/owner/macro-agent-last-message.md"
DEPLOYMENT_CONTROL_PATH = REPOSITORY_ROOT / "scripts/deployment.py"
LOCAL_PRODUCTION_ENV_PATH = REPOSITORY_ROOT / ".local/production.env"
PRODUCTION_TARGET_ENV_PATHS = {
    "cn": REPOSITORY_ROOT / ".local/production.cn.env",
}
PRODUCTION_TARGETS = tuple(PRODUCTION_TARGET_ENV_PATHS)
QUALITY_POLICY_PATH = REPOSITORY_ROOT / "config/quality/defaults.json"
MAX_PARALLEL_BACKFILL_RUNS = 20
INSIGHT_REFRESH_WORKER_COUNTS = frozenset({10, 15, 20})
INSIGHT_REFRESH_CHECKPOINT_SIZE = 300
INSIGHT_REFRESH_SEMANTIC_SAMPLE_SIZE = 8
INSIGHT_REFRESH_PILOT_PROJECT_COUNT = 10
INSIGHT_REFRESH_HEARTBEAT_SECONDS = 30
INSIGHT_REFRESH_CODEX_TIMEOUT_SECONDS = 130 * 60
INCREMENTAL_RESEARCH_CODEX_TIMEOUT_SECONDS = 40 * 60
INSIGHT_REFRESH_PROJECT_MAX_ATTEMPTS = 3
INCREMENTAL_RESEARCH_MAX_WORKERS = 20
INCREMENTAL_RESEARCH_FAILURE_STREAK_LIMIT = 3
ATOMIC_REPLACE_MAX_ATTEMPTS = 20
ATOMIC_REPLACE_INITIAL_DELAY_SECONDS = 0.05
ATOMIC_REPLACE_MAX_DELAY_SECONDS = 0.5


def _is_transient_windows_replace_error(error: OSError) -> bool:
    return os.name == "nt" and getattr(error, "winerror", None) in {5, 32}


def atomic_write_bytes(path: Path, content: bytes) -> None:
    """Atomically replace a file, tolerating brief Windows reader/AV locks."""
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(
        dir=path.parent,
        prefix=f".{path.name}.",
        suffix=".tmp",
    )
    temporary_path = Path(temporary_name)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        delay = ATOMIC_REPLACE_INITIAL_DELAY_SECONDS
        for attempt in range(1, ATOMIC_REPLACE_MAX_ATTEMPTS + 1):
            try:
                os.replace(temporary_path, path)
                return
            except OSError as error:
                if not _is_transient_windows_replace_error(error):
                    raise
                if attempt == ATOMIC_REPLACE_MAX_ATTEMPTS:
                    raise
                time.sleep(delay)
                delay = min(delay * 2, ATOMIC_REPLACE_MAX_DELAY_SECONDS)
    finally:
        temporary_path.unlink(missing_ok=True)


def atomic_write_text(path: Path, content: str) -> None:
    atomic_write_bytes(path, content.encode("utf-8"))


PROGRAM_MANAGED_CODEX_DISABLED_FEATURES = (
    "apps",
    "browser_use",
    "browser_use_external",
    "browser_use_full_cdp_access",
    "computer_use",
    "goals",
    "hooks",
    "image_generation",
    "in_app_browser",
    "multi_agent",
    "plugin_sharing",
    "plugins",
    "remote_plugin",
    "skill_mcp_dependency_install",
    "skill_search",
    "tool_suggest",
    "workspace_dependencies",
)
PROGRAM_MANAGED_CODEX_WINDOWS_SANDBOX = "unelevated"


class ControlPlaneError(RuntimeError):
    """An actionable error at the human-operated control boundary."""


def load_local_production_environment(path: Path = LOCAL_PRODUCTION_ENV_PATH) -> None:
    """Load local-only production defaults without overriding explicit process values."""
    if not path.is_file():
        return
    for line_number, raw_line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            raise ControlPlaneError(f"Invalid environment entry at {path}:{line_number}")
        name, value = line.split("=", 1)
        os.environ.setdefault(name.strip(), value.strip())


def production_target_environment_path(target: str) -> Path:
    if target not in PRODUCTION_TARGET_ENV_PATHS:
        raise ControlPlaneError(f"Unsupported production target: {target}")
    path = PRODUCTION_TARGET_ENV_PATHS[target]
    if target == "cn" and not path.is_file():
        return LOCAL_PRODUCTION_ENV_PATH
    return path


@contextmanager
def production_target_environment(target: str):
    path = production_target_environment_path(target)
    if not path.is_file():
        raise ControlPlaneError(f"Production target environment does not exist: {path}")
    values: dict[str, str] = {}
    for line_number, raw_line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            raise ControlPlaneError(f"Invalid environment entry at {path}:{line_number}")
        name, value = line.split("=", 1)
        values[name.strip()] = value.strip()
    configured_region = values.get("CID_DEPLOY_REGION", target).lower()
    if configured_region != target:
        raise ControlPlaneError(f"CID_DEPLOY_REGION in {path} must be {target}")
    values["CID_DEPLOY_REGION"] = target
    values["CID_API_TARGET_ID"] = target
    # Legacy CN environments only pinned the browser. Pin writes to that origin too.
    if target == "cn" and values.get("CID_WEB_ORIGIN_IP"):
        if values.get("CID_API_CONNECT_IP") not in (None, "", values["CID_WEB_ORIGIN_IP"]):
            raise ControlPlaneError("CN API and Web must use the same origin IP.")
        values["CID_API_CONNECT_IP"] = values["CID_WEB_ORIGIN_IP"]
    previous = {name: os.environ.get(name) for name in values}
    os.environ.update(values)
    try:
        yield
    finally:
        for name, value in previous.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value


def research_handoff_path(run_id: str) -> Path:
    """Return the immutable run-scoped Agent entry path used for parallel-safe execution."""
    return REPOSITORY_ROOT / "data/runs" / run_id / "agent-request.md"


def research_summary_path(run_id: str) -> Path:
    return REPOSITORY_ROOT / "data/runs" / run_id / "agent-last-message.md"


def macro_handoff_path(macro_job_id: str) -> Path:
    return REPOSITORY_ROOT / "data/macro-runs" / macro_job_id / "agent-request.md"


def macro_summary_path(macro_job_id: str) -> Path:
    return REPOSITORY_ROOT / "data/macro-runs" / macro_job_id / "agent-last-message.md"


def load_control_steps() -> dict[str, Any]:
    catalog = json.loads(CONTROL_STEPS_PATH.read_text(encoding="utf-8"))
    layers = catalog.get("layers")
    if not isinstance(layers, dict) or set(layers) != {"analysis", "product"}:
        raise ControlPlaneError(
            "scripts/control-steps.json must define exactly the analysis and product layers."
        )
    steps = catalog.get("steps")
    if not isinstance(steps, list) or not steps:
        raise ControlPlaneError("scripts/control-steps.json must define a non-empty steps list.")
    identifiers: list[str] = []
    for step in steps:
        if not isinstance(step, dict):
            raise ControlPlaneError("Every control step must be an object.")
        missing = {
            "id",
            "phase",
            "layers",
            "category",
            "execution",
            "purpose",
            "arguments",
        } - step.keys()
        if missing:
            raise ControlPlaneError(
                "Control step is missing required fields: " + ", ".join(sorted(missing))
            )
        identifier = step["id"]
        if not isinstance(identifier, str) or identifier != identifier.lower():
            raise ControlPlaneError("Control step ids must be lowercase strings.")
        if step["phase"].lower() != identifier:
            raise ControlPlaneError("Control step phase must match its case-insensitive id.")
        step_layers = step["layers"]
        if (
            not isinstance(step_layers, list)
            or not step_layers
            or len(step_layers) != len(set(step_layers))
            or not set(step_layers).issubset(layers)
        ):
            raise ControlPlaneError(
                f"Control step {identifier} must reference one or both declared layers."
            )
        identifiers.append(identifier)
    if len(identifiers) != len(set(identifiers)):
        raise ControlPlaneError("Control step ids must be unique.")
    return catalog


def control_step_ids() -> tuple[str, ...]:
    return tuple(step["id"] for step in load_control_steps()["steps"])


def render_control_step_commands(step: dict[str, Any]) -> dict[str, str]:
    cli_arguments = step["arguments"]
    powershell_arguments = cli_arguments
    parameter_names = {
        "--apply": "-Apply",
        "--migrate-only": "-MigrateOnly",
        "--batch-count": "-BatchCount",
        "--completed-step": "-CompletedStep",
        "--execute-agent": "-ExecuteAgent",
        "--job-id": "-JobId",
        "--outcome": "-Outcome",
        "--period-start": "-PeriodStart",
        "--period-end": "-PeriodEnd",
        "--progress-note": "-ProgressNote",
        "--project-id": "-ProjectId",
        "--report-type": "-ReportType",
        "--review-note": "-ReviewNote",
        "--run-id": "-RunId",
        "--release-id": "-ReleaseId",
        "--limit": "-Limit",
        "--topic": "-Topic",
        "--target": "-Target",
        "--worker-count": "-WorkerCount",
        "--worker-id": "-WorkerId",
        "--worker-session": "-WorkerSession",
    }
    for cli_name, powershell_name in parameter_names.items():
        powershell_arguments = powershell_arguments.replace(cli_name, powershell_name)

    suffix = f" {cli_arguments}" if cli_arguments else ""
    powershell_suffix = f" {powershell_arguments}" if powershell_arguments else ""
    return {
        "powershell": (f".\\scripts\\cid-insights.ps1 -Phase {step['phase']}{powershell_suffix}"),
        "cmd": f"scripts\\cid-insights.bat {step['id']}{suffix}",
        "posix": f"./scripts/cid-insights.sh {step['id']}{suffix}",
    }


def phase_steps(
    step_id: str | None,
    json_output: bool,
    layer: str | None = None,
) -> None:
    catalog = load_control_steps()
    selected = catalog["steps"]
    if step_id is not None:
        selected = [step for step in selected if step["id"] == step_id]
        if not selected:
            raise ControlPlaneError(f"Unknown control step: {step_id}")
    if layer is not None:
        selected = [step for step in selected if layer in step["layers"]]
        if step_id is not None and not selected:
            raise ControlPlaneError(f"Control step {step_id} does not belong to layer {layer}.")

    if json_output:
        if step_id is not None:
            payload = {**selected[0], "commands": render_control_step_commands(selected[0])}
        else:
            payload = {
                **catalog,
                "steps": [
                    {**step, "commands": render_control_step_commands(step)} for step in selected
                ],
            }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return

    if step_id is None:
        print("CID Insights control steps by framework layer:")
        for layer_id, metadata in catalog["layers"].items():
            if layer is not None and layer_id != layer:
                continue
            layer_steps = [step for step in selected if layer_id in step["layers"]]
            print(f"\n{metadata['label']} [{layer_id}]")
            print(metadata["purpose"])
            for step in layer_steps:
                layer_suffix = "+".join(step["layers"])
                print(f"- {step['id']:<20} [{layer_suffix}/{step['category']}] {step['purpose']}")
        print("\nUse Steps -Layer <analysis|product> or Steps -Step <id> for details.")
        return

    step = selected[0]
    print(f"Step: {step['id']}")
    print(f"Layers: {', '.join(step['layers'])}")
    print(f"Category: {step['category']}")
    print(f"Execution: {step['execution']}")
    print(f"Purpose: {step['purpose']}")
    commands = render_control_step_commands(step)
    print(f"PowerShell: {commands['powershell']}")
    print(f"CMD: {commands['cmd']}")
    print(f"POSIX: {commands['posix']}")
    if step.get("prompt"):
        print(f"Prompt: {step['prompt']}")
    if step.get("session_prompt"):
        print(f"Main Session Prompt: {step['session_prompt']}")
    for session_prompt in step.get("session_prompts", []):
        print(f"Main Session Prompt: {session_prompt}")


def run_command(command: str, *arguments: str) -> None:
    executable = shutil.which(command)
    if executable is None:
        raise ControlPlaneError(f"Required command is unavailable: {command}")
    subprocess.run([executable, *arguments], cwd=REPOSITORY_ROOT, check=True)


def load_submission_ledger(path: Path | None = None) -> dict[str, Any]:
    """Load local upload acknowledgements; invalid state safely degrades to replay."""
    path = path or REPOSITORY_ROOT / ".local/submission-ledger.json"
    if not path.is_file():
        return {"schema_version": "1.0", "submissions": {}}
    try:
        ledger = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        print(f"Ignoring unreadable submission ledger and replaying safely: {path}")
        return {"schema_version": "1.0", "submissions": {}}
    if ledger.get("schema_version") != "1.0" or not isinstance(ledger.get("submissions"), dict):
        print(f"Ignoring invalid submission ledger and replaying safely: {path}")
        return {"schema_version": "1.0", "submissions": {}}
    return ledger


def save_submission_ledger(ledger: dict[str, Any], path: Path | None = None) -> None:
    path = path or REPOSITORY_ROOT / ".local/submission-ledger.json"
    ledger["updated_at"] = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    atomic_write_text(path, json.dumps(ledger, ensure_ascii=False, indent=2) + "\n")


def submit_if_unconfirmed(
    *,
    submission_kind: str,
    resource_path: Path,
    idempotency_key: str,
    content_fingerprint: str,
    ledger: dict[str, Any],
) -> bool:
    """Submit one exact asset unless this API target already acknowledged it."""
    api_target = online_target_identity()
    ledger_key = f"{api_target}|{submission_kind}|{idempotency_key}"
    existing = ledger["submissions"].get(ledger_key)
    if isinstance(existing, dict) and existing.get("content_fingerprint") == content_fingerprint:
        return False
    run_command(
        "uv",
        "run",
        "cid-insights-upload",
        submission_kind,
        str(resource_path),
        "--idempotency-key",
        idempotency_key,
    )
    ledger["submissions"][ledger_key] = {
        "content_fingerprint": content_fingerprint,
        "submitted_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
    }
    save_submission_ledger(ledger)
    return True


def submit_project_insight_via_api(resource_path: Path, idempotency_key: str) -> None:
    """Load and submit one validated Project Insight without a nested CLI process."""
    from cid_insights_api.client import submit
    from cid_insights_api.submission_artifacts import load_project_insight_submission

    contract = load_project_insight_submission(resource_path)
    submit(
        api_base_url=os.environ["CID_API_BASE_URL"],
        token=os.environ["CID_API_WRITE_TOKEN"],
        route="/api/v1/submissions/project-insights",
        idempotency_key=idempotency_key,
        payload=contract.model_dump(mode="json"),
    )


def submit_project_insights_concurrently(
    analyses: list[tuple[Any, Path, str]],
    *,
    ledger: dict[str, Any],
    worker_count: int = 10,
) -> tuple[int, int]:
    """Submit Project Insights through a bounded rolling pool and checkpoint receipts."""
    api_target = online_target_identity()
    pending: list[tuple[Any, Path, str, str]] = []
    confirmed_count = 0
    for analysis, analysis_path, content_fingerprint in analyses:
        ledger_key = f"{api_target}|project-insight|{analysis.analysis_id}"
        existing = ledger["submissions"].get(ledger_key)
        if (
            isinstance(existing, dict)
            and existing.get("content_fingerprint") == content_fingerprint
        ):
            confirmed_count += 1
            continue
        pending.append((analysis, analysis_path, content_fingerprint, ledger_key))

    submitted_count = 0
    pending_iterator = iter(pending)
    active: dict[Future[None], tuple[Any, Path, str, str]] = {}
    with ThreadPoolExecutor(max_workers=max(1, min(worker_count, len(pending) or 1))) as executor:
        for _ in range(min(worker_count, len(pending))):
            item = next(pending_iterator)
            analysis, analysis_path, _fingerprint, _ledger_key = item
            active[
                executor.submit(
                    submit_project_insight_via_api,
                    analysis_path.parent,
                    analysis.analysis_id,
                )
            ] = item
        while active:
            completed, _ = wait(active, return_when=FIRST_COMPLETED)
            for future in completed:
                analysis, _analysis_path, content_fingerprint, ledger_key = active.pop(future)
                future.result()
                ledger["submissions"][ledger_key] = {
                    "content_fingerprint": content_fingerprint,
                    "submitted_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
                }
                save_submission_ledger(ledger)
                submitted_count += 1
                try:
                    item = next(pending_iterator)
                except StopIteration:
                    continue
                next_analysis, next_path, _next_fingerprint, _next_ledger_key = item
                active[
                    executor.submit(
                        submit_project_insight_via_api,
                        next_path.parent,
                        next_analysis.analysis_id,
                    )
                ] = item
    return submitted_count, confirmed_count


def online_target_identity() -> str:
    base_url = os.environ["CID_API_BASE_URL"].rstrip("/")
    target_id = os.environ.get("CID_API_TARGET_ID", "").strip()
    return f"{target_id}@{base_url}" if target_id else base_url


def run_deployment(action: str, target: str = "cn", release_id: str | None = None) -> None:
    run_command(
        "uv",
        "run",
        "python",
        str(DEPLOYMENT_CONTROL_PATH),
        action,
        "--target",
        target,
        *(["--release-id", release_id] if release_id else []),
    )


def read_command_json(command: str, *arguments: str) -> dict[str, Any]:
    executable = shutil.which(command)
    if executable is None:
        raise ControlPlaneError(f"Required command is unavailable: {command}")
    completed = subprocess.run(
        [executable, *arguments],
        cwd=REPOSITORY_ROOT,
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    return json.loads(completed.stdout)


def read_command_text(command: str, *arguments: str) -> str:
    executable = shutil.which(command)
    if executable is None:
        raise ControlPlaneError(f"Required command is unavailable: {command}")
    completed = subprocess.run(
        [executable, *arguments],
        cwd=REPOSITORY_ROOT,
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    return completed.stdout.strip()


def pipeline_python_environment() -> dict[str, str]:
    """Return an environment that exposes the in-repository Pipeline package."""
    environment = os.environ.copy()
    pipeline_source = str(REPOSITORY_ROOT / "pipeline/src")
    existing_python_path = environment.get("PYTHONPATH")
    environment["PYTHONPATH"] = (
        pipeline_source
        if not existing_python_path
        else f"{pipeline_source}{os.pathsep}{existing_python_path}"
    )
    environment["PYTHONDONTWRITEBYTECODE"] = "1"
    return environment


def pipeline_python_arguments(*arguments: str) -> list[str]:
    """Reuse the current interpreter instead of nesting an ``uv run`` process."""
    return [sys.executable, "-m", "cid_insights", *arguments]


def run_pipeline(*arguments: str) -> None:
    subprocess.run(
        pipeline_python_arguments(*arguments),
        cwd=REPOSITORY_ROOT,
        env=pipeline_python_environment(),
        check=True,
    )


def read_pipeline_json(*arguments: str) -> dict[str, Any]:
    completed = subprocess.run(
        pipeline_python_arguments(*arguments),
        cwd=REPOSITORY_ROOT,
        env=pipeline_python_environment(),
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    return json.loads(completed.stdout)


def read_pipeline_text(*arguments: str) -> str:
    completed = subprocess.run(
        pipeline_python_arguments(*arguments),
        cwd=REPOSITORY_ROOT,
        env=pipeline_python_environment(),
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    return completed.stdout.strip()


def inspect_runs() -> dict[str, Any]:
    return read_pipeline_json("inspect-runs", "--active-only")


def inspect_active_run(run_id: str) -> dict[str, Any] | None:
    """Inspect one exact Run without relying on the bounded operator dashboard."""
    run_directory = REPOSITORY_ROOT / "data/runs" / run_id
    if not run_directory.is_dir():
        return None
    inspection = inspect_run_directory(run_directory)
    if inspection.is_terminal:
        return None
    return inspection.model_dump(mode="json")


def inspect_coverage() -> dict[str, Any]:
    return read_pipeline_json("inspect-coverage")


def validate_scheduled_model_policies(schedule: dict[str, Any]) -> None:
    expected = {
        "local_automation": PROJECT_INSIGHT_MODEL_POLICY,
        "macro_insight": MACRO_INSIGHT_MODEL_POLICY,
    }
    for section_name, policy in expected.items():
        section = schedule.get(section_name)
        if not isinstance(section, dict):
            raise ControlPlaneError(f"Schedule is missing the {section_name!r} model policy.")
        actual = (
            section.get("configured_model"),
            section.get("reasoning_effort"),
            section.get("service_tier"),
        )
        required = (policy.model, policy.reasoning_effort, policy.service_tier)
        if actual != required:
            raise ControlPlaneError(
                f"Schedule {section_name!r} model policy is {actual!r}; expected {required!r}."
            )


def load_json_file(path: Path) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ControlPlaneError(f"Expected a JSON object: {path}")
    return payload


def _utc_timestamp() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def load_task_progress(path: Path | None = None) -> dict[str, Any]:
    """Load the durable progress registry shared by every control-plane task type."""
    progress_path = path or TASK_PROGRESS_PATH
    if not progress_path.is_file():
        return {
            "schema_version": "1.0",
            "updated_at": None,
            "current_by_type": {},
            "tasks": {},
        }
    payload = load_json_file(progress_path)
    if payload is None:
        return {
            "schema_version": "1.0",
            "updated_at": None,
            "current_by_type": {},
            "tasks": {},
        }
    if (
        payload.get("schema_version") != "1.0"
        or not isinstance(payload.get("current_by_type"), dict)
        or not isinstance(payload.get("tasks"), dict)
    ):
        raise ControlPlaneError(f"Invalid task progress registry: {progress_path}")
    return payload


def _task_progress_key(task_type: str, scope_id: str) -> str:
    return f"{task_type}:{scope_id}"


@contextmanager
def task_progress_lock(path: Path | None = None):
    """Serialize cross-process progress updates and recover a dead owner's stale lock."""
    lock_path = path or TASK_PROGRESS_LOCK_PATH
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    deadline = time.monotonic() + 30
    while True:
        try:
            lock_path.mkdir()
        except (FileExistsError, PermissionError):
            try:
                lock_age = time.time() - lock_path.stat().st_mtime
            except (FileNotFoundError, PermissionError):
                if time.monotonic() >= deadline:
                    raise ControlPlaneError(
                        f"Task progress registry lock could not be acquired: {lock_path}"
                    ) from None
                time.sleep(0.05)
                continue
            if lock_age > 120:
                if lock_path.is_dir():
                    with suppress(OSError):
                        lock_path.rmdir()
                else:
                    lock_path.unlink(missing_ok=True)
                continue
            if time.monotonic() >= deadline:
                raise ControlPlaneError(
                    f"Task progress registry remained locked for 30 seconds: {lock_path}"
                ) from None
            time.sleep(0.05)
            continue
        break
    try:
        yield
    finally:
        lock_path.rmdir()


def save_task_progress(progress: dict[str, Any], path: Path | None = None) -> None:
    progress_path = path or TASK_PROGRESS_PATH
    progress["schema_version"] = "1.0"
    progress["updated_at"] = _utc_timestamp()
    atomic_write_text(
        progress_path,
        json.dumps(progress, ensure_ascii=False, indent=2) + "\n",
    )


def update_task_progress(
    *,
    task_type: str,
    scope_id: str,
    phase: str,
    status: str,
    parameters: dict[str, Any] | None = None,
    checkpoint: dict[str, Any] | None = None,
    checkpoint_mutator: Callable[[dict[str, Any]], dict[str, Any]] | None = None,
    message: str | None = None,
) -> dict[str, Any]:
    """Atomically merge one durable task marker while preserving its prior checkpoint."""
    with task_progress_lock():
        progress = load_task_progress()
        key = _task_progress_key(task_type, scope_id)
        existing = progress["tasks"].get(key, {})
        now = _utc_timestamp()
        resume_count = int(existing.get("resume_count", 0))
        if status == "running" and existing.get("status") in {
            "running",
            "stopping",
            "attention",
            "failed",
        }:
            resume_count += 1
        existing_checkpoint = existing.get("checkpoint", {})
        if not isinstance(existing_checkpoint, dict):
            existing_checkpoint = {}
        effective_checkpoint = (
            checkpoint_mutator(dict(existing_checkpoint))
            if checkpoint_mutator is not None
            else checkpoint
            if checkpoint is not None
            else existing_checkpoint
        )
        entry = {
            **existing,
            "task_type": task_type,
            "scope_id": scope_id,
            "phase": phase,
            "status": status,
            "created_at": existing.get("created_at", now),
            "updated_at": now,
            "resume_count": resume_count,
            "parameters": parameters if parameters is not None else existing.get("parameters", {}),
            "checkpoint": effective_checkpoint,
            "message": message,
        }
        history = list(existing.get("history", []))
        event = {"at": now, "phase": phase, "status": status, "message": message}
        if not history or history[-1] != event:
            history.append(event)
        entry["history"] = history[-20:]
        progress["tasks"][key] = entry
        progress["current_by_type"][task_type] = key
        # Keep all non-terminal markers and a bounded recent terminal history.
        terminal = {"complete", "superseded", "failed"}
        terminal_keys = [
            item_key
            for item_key, item in progress["tasks"].items()
            if item.get("status") in terminal and item_key != key
        ]
        terminal_keys.sort(
            key=lambda item_key: progress["tasks"][item_key].get("updated_at", ""),
            reverse=True,
        )
        for stale_key in terminal_keys[100:]:
            progress["tasks"].pop(stale_key, None)
        save_task_progress(progress)
        return entry


def current_task_progress(task_type: str, scope_id: str) -> dict[str, Any] | None:
    progress = load_task_progress()
    entry = progress["tasks"].get(_task_progress_key(task_type, scope_id))
    return entry if isinstance(entry, dict) else None


def current_task_for_type(task_type: str) -> dict[str, Any] | None:
    """Return the durable current marker selected by the program for a task type."""
    progress = load_task_progress()
    key = progress["current_by_type"].get(task_type)
    entry = progress["tasks"].get(key) if isinstance(key, str) else None
    return entry if isinstance(entry, dict) else None


def resumable_control_run_id(arguments: argparse.Namespace) -> str | None:
    """Recover an interrupted same-phase scope when the caller omits a Run ID."""
    if arguments.run_id is not None:
        return arguments.run_id
    task_type = control_task_type(arguments.phase)
    current = current_task_for_type(task_type)
    if current is None or current.get("status") not in {
        "running",
        "stopping",
        "attention",
        "failed",
    }:
        return None
    parameters = current.get("parameters", {})
    if not isinstance(parameters, dict) or parameters.get("phase") != arguments.phase:
        return None
    scope_id = current.get("scope_id")
    return scope_id if isinstance(scope_id, str) and scope_id else None


def collect_macro_progress() -> dict[str, Any]:
    jobs = []
    for job_path in sorted((REPOSITORY_ROOT / "data/macro-runs").glob("*/macro-insight-job.json")):
        job = load_json_file(job_path)
        if job is not None:
            jobs.append(job)

    reports = []
    promoted_report_mtimes_by_scope: dict[tuple[Any, Any], float] = {}
    for report_path in sorted(
        (REPOSITORY_ROOT / "data/macro-insights").glob("*/macro-insight.json")
    ):
        report = load_json_file(report_path)
        if report is None:
            continue
        if report.get("validation_status") == "validated":
            scope = (report.get("report_type"), report.get("topic"))
            promoted_report_mtimes_by_scope[scope] = max(
                promoted_report_mtimes_by_scope.get(scope, 0.0),
                report_path.stat().st_mtime,
            )
        reports.append(
            {
                "report_id": report.get("report_id"),
                "report_type": report.get("report_type"),
                "period_start": report.get("period_start"),
                "period_end": report.get("period_end"),
                "data_version": report.get("data_version"),
                "generated_at": report.get("generated_at"),
                "topic": report.get("topic"),
                "validation_status": report.get("validation_status", "legacy_unvalidated"),
            }
        )

    promoted_report_ids = {report.get("report_id") for report in reports}
    pending_validation_count = 0
    for output_path in sorted(
        (REPOSITORY_ROOT / "data/macro-runs").glob("*/output/macro-insight.json")
    ):
        output = load_json_file(output_path)
        if output is None or output.get("validation_status") != "pending_validation":
            continue
        if output.get("report_id") in promoted_report_ids:
            continue
        promoted_mtime = promoted_report_mtimes_by_scope.get(
            (output.get("report_type"), output.get("topic"))
        )
        if promoted_mtime is not None and output_path.stat().st_mtime <= promoted_mtime:
            continue
        pending_validation_count += 1

    reports.sort(key=lambda value: value.get("generated_at") or "", reverse=True)
    report_type_counts: dict[str, int] = {}
    for report in reports:
        report_type = str(report.get("report_type") or "unknown")
        report_type_counts[report_type] = report_type_counts.get(report_type, 0) + 1
    validated_count = sum(report["validation_status"] == "validated" for report in reports)
    return {
        "job_count": len(jobs),
        "report_count": len(reports),
        "validated_report_count": validated_count,
        "pending_validation_count": pending_validation_count,
        "legacy_unvalidated_report_count": sum(
            report["validation_status"] == "legacy_unvalidated" for report in reports
        ),
        "report_type_counts": report_type_counts,
        "latest_reports": reports[:5],
    }


def build_progress_snapshot(
    *,
    completed_step: str,
    run_id: str | None,
    outcome: str,
    progress_note: str | None,
) -> dict[str, Any]:
    coverage = inspect_coverage()
    runs = read_pipeline_json("inspect-runs", "--limit", "10")
    source_path = REPOSITORY_ROOT / "data/current/source-snapshot.json"
    source = load_json_file(source_path)

    serving_pointer_path = REPOSITORY_ROOT / "data/serving/current.json"
    serving_pointer = load_json_file(serving_pointer_path)
    serving_manifest = None
    serving_manifest_path = None
    if serving_pointer is not None:
        serving_manifest_path = (
            REPOSITORY_ROOT / "data/serving" / str(serving_pointer.get("manifest_path", ""))
        )
        serving_manifest = load_json_file(serving_manifest_path)

    macro_progress = collect_macro_progress()
    suggested_actions: list[dict[str, str]] = []
    if runs.get("operator_attention_required"):
        suggested_actions.append(
            {
                "step": "Inspect",
                "reason": "存在需要 Owner 处理的活动 Run、复核或修复问题。",
            }
        )
    elif coverage["remaining_project_count"] > 0:
        suggested_actions.append(
            {
                "step": "Analyze",
                "reason": (
                    f"仍有 {coverage['remaining_project_count']} 个项目未达到正式 Insight "
                    "覆盖标准，可按指定项目或有界批次继续。"
                ),
            }
        )
    if macro_progress["pending_validation_count"]:
        suggested_actions.append(
            {
                "step": "MacroFinalize",
                "reason": (
                    f"有 {macro_progress['pending_validation_count']} 份宏观报告等待 "
                    "确定性校验；执行 MacroFinalize，失败时修复同一运行后重试。"
                ),
            }
        )

    snapshot = {
        "schema_version": "1.0",
        "generated_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "operating_mode": "manual_owner_triggered",
        "last_execution": {
            "step": completed_step,
            "run_id": run_id,
            "outcome": outcome,
            "note": progress_note,
        },
        "source_normalization": {
            "status": "available" if source is not None else "missing",
            "source_snapshot_id": source.get("source_snapshot_id") if source else None,
            "source_revision": source.get("source_revision") if source else None,
            "parsed_at": source.get("parsed_at") if source else None,
            "detected_project_entry_count": (
                source.get("detected_project_entry_count") if source else None
            ),
            "normalized_record_count": len(source.get("records", [])) if source else 0,
            "unparsed_project_entry_count": (
                source.get("unparsed_project_entry_count") if source else None
            ),
        },
        "project_insight": {
            "project_count": coverage["project_count"],
            "eligible_analyzed_project_count": coverage["eligible_analyzed_project_count"],
            "classification_only_project_count": coverage.get(
                "classification_only_project_count", 0
            ),
            "remaining_project_count": coverage["remaining_project_count"],
            "remaining_unqueued_project_count": coverage["remaining_unqueued_project_count"],
            "active_queued_project_count": coverage["active_queued_project_count"],
            "ineligible_formal_project_count": coverage["ineligible_formal_project_count"],
            "stale_formal_project_count": coverage["stale_formal_project_count"],
            "analysis_coverage": coverage["analysis_coverage"],
            "coverage_complete": coverage["coverage_complete"],
            "research_budget_per_cycle": coverage["research_budget_per_cycle"],
            "minimum_full_budget_cycle_count": coverage["minimum_full_budget_cycle_count"],
            "estimated_total_research_hours_remaining": coverage.get(
                "estimated_total_research_hours_remaining"
            ),
            "minimum_model_family": coverage["minimum_model_family"],
            "quality_policy_version": coverage["quality_policy_version"],
        },
        "run_state": {
            "run_count": runs["run_count"],
            "active_run_count": runs["active_run_count"],
            "completed_run_count": runs["completed_run_count"],
            "attention_run_count": runs["attention_run_count"],
            "operator_attention_required": runs["operator_attention_required"],
            "safe_to_start_daily_run": runs["safe_to_start_daily_run"],
            "recent_runs": runs["runs"],
        },
        "analytics_and_serving": {
            "status": "available" if serving_manifest is not None else "missing",
            "data_version": (serving_pointer.get("data_version") if serving_pointer else None),
            "manifest_path": (
                str(serving_manifest_path.relative_to(REPOSITORY_ROOT)).replace("\\", "/")
                if serving_manifest_path is not None
                else None
            ),
            "document_count": len(serving_manifest.get("files", [])) if serving_manifest else 0,
        },
        "macro_insight": macro_progress,
        "online_delivery": {
            "database": "not_checked",
            "api_submission": "not_checked",
            "web_deployment": "not_checked",
            "reason": "Progress 是本地只读检查，不连接生产环境。",
        },
        "suggested_next_actions": suggested_actions,
        "evidence_paths": [
            "data/current/source-snapshot.json",
            "data/owner/analysis-history.json",
            "data/serving/current.json",
            "data/macro-runs/",
            "data/macro-insights/",
        ],
    }
    return snapshot


def load_progress_events(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    events = payload.get("events") if isinstance(payload, dict) else None
    return events if isinstance(events, list) else []


def write_progress_events(events: list[dict[str, Any]], path: Path) -> None:
    payload = {"schema_version": "1.0", "events": events[-10:]}
    atomic_write_text(path, json.dumps(payload, ensure_ascii=False, indent=2) + "\n")


def markdown_cell(value: Any) -> str:
    normalized_value = "—" if value is None or value == "" else value
    return str(normalized_value).replace("|", "\\|").replace("\n", " ")


def render_progress_document(snapshot: dict[str, Any], events: list[dict[str, Any]]) -> str:
    source = snapshot["source_normalization"]
    insight = snapshot["project_insight"]
    runs = snapshot["run_state"]
    analytics = snapshot["analytics_and_serving"]
    macro = snapshot["macro_insight"]
    online = snapshot["online_delivery"]
    coverage_percent = insight["analysis_coverage"] * 100
    event_rows = []
    for event in reversed(events[-10:]):
        event_rows.append(
            "| {generated_at} | `{step}` | `{run_id}` | `{outcome}` | {note} |".format(
                generated_at=markdown_cell(event.get("generated_at")),
                step=markdown_cell(event.get("step")),
                run_id=markdown_cell(event.get("run_id")),
                outcome=markdown_cell(event.get("outcome")),
                note=markdown_cell(event.get("note")),
            )
        )
    action_rows = [
        f"{index}. `{markdown_cell(action.get('step'))}`：{markdown_cell(action.get('reason'))}"
        for index, action in enumerate(snapshot["suggested_next_actions"][:5], 1)
    ] or ["1. 当前没有程序建议的下一动作。"]
    return "\n".join(
        [
            "# CID Insights 执行进度",
            "",
            "> 本文由 `Progress` 确定性生成；固定模板和最多 10 条事件保证更新成本不随历史增长。",
            "",
            f"- 快照时间：`{snapshot['generated_at']}`",
            f"- 运行模式：`{snapshot['operating_mode']}`",
            (
                f"- 当前覆盖：{insight['eligible_analyzed_project_count']:,} / "
                f"{insight['project_count']:,}（{coverage_percent:.2f}%）"
            ),
            f"- 仅分类（非完整 Insight）：{insight.get('classification_only_project_count', 0):,}",
            f"- 剩余项目：{insight['remaining_project_count']:,}",
            "",
            "## 流程地图",
            "",
            "| 阶段 | 当前事实 |",
            "| --- | --- |",
            (
                f"| 来源规范化 | {source['normalized_record_count']:,} 条；未解析 "
                f"{source['unparsed_project_entry_count'] or 0:,} 条；revision "
                f"`{markdown_cell(source['source_revision'])}` |"
            ),
            (
                f"| 单项目 Insight | 合格 {insight['eligible_analyzed_project_count']:,}；"
                f"未覆盖 {insight['remaining_project_count']:,}；活动队列 "
                f"{insight['active_queued_project_count']:,} |"
            ),
            (
                f"| 运行状态 | 共 {runs['run_count']:,}；完成 "
                f"{runs['completed_run_count']:,}；活动 {runs['active_run_count']:,}；"
                f"需处理 {runs['attention_run_count']:,} |"
            ),
            (
                f"| 统计 / Serving | `{analytics['status']}`；数据版本 "
                f"`{markdown_cell(analytics['data_version'])}`；文档 "
                f"{analytics['document_count']:,} |"
            ),
            (
                f"| 宏观 Insight | Job {macro['job_count']:,}；报告 "
                f"{macro['report_count']:,}；已验证 {macro['validated_report_count']:,}；"
                f"待确定性校验 {macro['pending_validation_count']:,}；历史未验证 "
                f"{macro.get('legacy_unvalidated_report_count', 0):,} |"
            ),
            (
                f"| 线上交付 | 数据库 `{online['database']}`；API "
                f"`{online['api_submission']}`；Web `{online['web_deployment']}` |"
            ),
            "",
            "## 质量与容量",
            "",
            "| 指标 | 当前值 |",
            "| --- | ---: |",
            (
                f"| 正式但不合格 / 已过期 | "
                f"{insight['ineligible_formal_project_count']:,} / "
                f"{insight['stale_formal_project_count']:,} |"
            ),
            (
                f"| 每批预算 / 最少剩余批次 | {insight['research_budget_per_cycle']:,} / "
                f"{insight['minimum_full_budget_cycle_count']:,} |"
            ),
            (
                "| 预计剩余研究时间 | "
                f"{markdown_cell(insight.get('estimated_total_research_hours_remaining'))} 小时 |"
            ),
            (
                f"| 模型门槛 / 质量策略 | `{insight['minimum_model_family']}` / "
                f"`{insight['quality_policy_version']}` |"
            ),
            "",
            "## 最近执行",
            "",
            "| UTC 时间 | 步骤 | Run ID | 结果 | 摘要 |",
            "| --- | --- | --- | --- | --- |",
            *event_rows,
            "",
            "## 下一步",
            "",
            *action_rows,
            "",
            "## 边界",
            "",
            (
                "- 本地 `Progress` 不连接生产 MySQL、API 或 Web；"
                "线上状态未单独检查时保持 `not_checked`。"
            ),
            "- 覆盖率不足时不据此形成强生态趋势结论。",
            "- 完整事实仍以运行账本、正式 Insight、数据库记录和发布清单为准。",
            "",
        ]
    )


def phase_progress(
    *,
    completed_step: str,
    run_id: str | None,
    outcome: str,
    progress_note: str | None,
) -> None:
    run_pipeline("write-analysis-history")
    snapshot = build_progress_snapshot(
        completed_step=completed_step,
        run_id=run_id,
        outcome=outcome,
        progress_note=progress_note,
    )
    owner_directory = REPOSITORY_ROOT / "data/owner"
    owner_directory.mkdir(parents=True, exist_ok=True)
    snapshot_path = owner_directory / "progress-snapshot.json"
    events_path = owner_directory / "progress-events.json"
    document_path = REPOSITORY_ROOT / "docs/operations/执行进度.md"
    snapshot_path.write_text(
        json.dumps(snapshot, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    events = load_progress_events(events_path)
    event = {"generated_at": snapshot["generated_at"], **snapshot["last_execution"]}
    if not events or events[-1] != event:
        events.append(event)
    events = events[-10:]
    write_progress_events(events, events_path)
    document_path.write_text(render_progress_document(snapshot, events), encoding="utf-8")
    print(f"Progress snapshot: {snapshot_path}")
    print(f"Owner progress document: {document_path}")
    print("Progress document updated deterministically; no Agent rewrite is required.")


def _refresh_assignment_status(assignment: dict[str, Any]) -> str:
    run_directory = REPOSITORY_ROOT / "data/runs" / assignment["run_id"]
    if (run_directory / "analysis-promotion-summary.json").is_file():
        return "promoted"
    if (run_directory / CAMPAIGN_SUPERSESSION_FILENAME).is_file():
        return "superseded"
    for status, relative_root in (
        ("review", Path("review-queue")),
        ("failed", Path("jobs/failed")),
    ):
        root = run_directory / relative_root
        if root.is_dir() and any(path.is_dir() for path in root.iterdir()):
            return status
    pending_root = run_directory / "jobs/pending"
    pending_jobs = (
        [path for path in pending_root.iterdir() if path.is_dir()] if pending_root.is_dir() else []
    )
    if len(pending_jobs) != 1:
        return "pending" if pending_jobs else "unknown"
    attempts_path = pending_jobs[0] / "research-attempts.json"
    if not attempts_path.is_file():
        return "queued"
    attempts = load_json_file(attempts_path) or {}
    entries = attempts.get("attempts", [])
    return entries[-1].get("outcome", "in_progress") if entries else "queued"


def active_content_refresh_campaign_id() -> str | None:
    """Return the newest live program-managed refresh Campaign, if one exists."""
    candidates = sorted(
        DESKTOP_CAMPAIGNS_DIRECTORY.glob("*.json"),
        key=lambda path: path.stat().st_mtime,
        reverse=True,
    )
    for path in candidates:
        campaign = load_json_file(path) or {}
        if campaign.get("campaign_type") != "content_quality_refresh":
            continue
        campaign_id = campaign.get("run_id_prefix")
        if not isinstance(campaign_id, str):
            continue
        supervisor = load_json_file(insight_refresh_supervisor_state_path(campaign_id)) or {}
        if supervisor.get("status") in {"launching", "running", "stopping"} and process_is_running(
            supervisor.get("pid")
        ):
            return campaign_id
    return None


def phase_insight_refresh_progress(
    *,
    run_id: str | None,
    completed_step: str,
    outcome: str,
    progress_note: str | None,
) -> None:
    """Write a fixed-length progress document for the current refresh campaign."""
    # Progress is a deterministic reconciliation point, not a projection of a
    # possibly stale session counter.  Always read the marker and verify it against
    # current Source/Analysis authority before rendering the document.
    requested_campaign_id = run_id.removeprefix("backfill-") if run_id else None
    projection_campaign_id = active_content_refresh_campaign_id() or requested_campaign_id
    targets = content_quality_refresh_campaign_targets()
    global_progress = sync_content_refresh_inventory_progress(
        targets,
        phase="progress_reconcile",
        status="running" if targets else "complete",
        campaign_id=projection_campaign_id,
    )
    global_checkpoint = global_progress.get("checkpoint", {})
    campaign_path = (
        desktop_campaign_path(projection_campaign_id) if projection_campaign_id else None
    )
    if campaign_path is None or not campaign_path.is_file():
        candidates = sorted(
            DESKTOP_CAMPAIGNS_DIRECTORY.glob("*.json"),
            key=lambda path: path.stat().st_mtime,
            reverse=True,
        )
        campaign_path = next(
            (
                path
                for path in candidates
                if (load_json_file(path) or {}).get("campaign_type") == "content_quality_refresh"
            ),
            None,
        )
    campaign = load_json_file(campaign_path) if campaign_path is not None else None
    assignments = campaign.get("assignments", []) if campaign else []
    assignment_rows = [
        {**assignment, "status": _refresh_assignment_status(assignment)}
        for assignment in assignments
    ]
    status_counts: dict[str, int] = {}
    for assignment in assignment_rows:
        status = assignment["status"]
        status_counts[status] = status_counts.get(status, 0) + 1
    promoted_count = status_counts.get("promoted", 0)
    campaign_total = int(campaign.get("total_project_count", 0)) if campaign else 0
    dispatched_count = int(campaign.get("dispatched_count", 0)) if campaign else 0
    campaign_superseded = bool(campaign and campaign.get("superseded_at"))
    remaining_dispatch_count = (
        0 if campaign_superseded else max(campaign_total - dispatched_count, 0)
    )
    active_count = sum(
        count
        for status, count in status_counts.items()
        if status not in {"promoted", "review", "failed", "unknown", "superseded"}
    )
    generated_at = datetime.now(timezone.utc).isoformat()
    campaign_id = campaign.get("run_id_prefix", "not_started") if campaign else "not_started"
    supervisor = (
        load_json_file(insight_refresh_supervisor_state_path(campaign_id)) if campaign else None
    )
    execution_surface = (
        campaign.get("execution_surface", "not_started") if campaign else "not_started"
    )
    supervisor_status = supervisor.get("status", "not_started") if supervisor else "not_started"
    supervisor_pid = supervisor.get("pid", "-") if supervisor else "-"
    semantic_review_mode = (
        campaign.get("semantic_review_mode", "legacy_blocking") if campaign else "not_started"
    )
    semantic_audit_required = bool(
        campaign.get("semantic_audit_required", "-pilot-" in campaign_id) if campaign else False
    )
    semantic_audit_status = (
        campaign.get(
            "semantic_audit_status",
            "pending" if semantic_audit_required else "not_required",
        )
        if campaign
        else "not_started"
    )
    semantic_samples = campaign.get("semantic_review_samples", []) if campaign else []
    pending_samples = [sample for sample in semantic_samples if sample.get("status") == "pending"]
    event = {
        "generated_at": generated_at,
        "completed_step": completed_step,
        "run_id": campaign.get("run_id_prefix") if campaign else run_id,
        "outcome": outcome,
        "note": progress_note,
    }
    events = load_progress_events(INSIGHT_REFRESH_PROGRESS_EVENTS_PATH)
    if campaign:
        events = [item for item in events if item.get("run_id") == campaign_id]
    if not events or events[-1] != event:
        events.append(event)
    scheme_alignment_indexes = [
        index
        for index, item in enumerate(events)
        if item.get("completed_step") == "SchemeAlignment"
    ]
    if scheme_alignment_indexes:
        events = events[scheme_alignment_indexes[-1] :]
    events = events[-10:]
    write_progress_events(events, INSIGHT_REFRESH_PROGRESS_EVENTS_PATH)

    recent_rows = assignment_rows[-10:]
    lines = [
        "# Project Insight 内容刷新进度",
        "",
        "> 本文由 `InsightRefreshProgress` 确定性更新；采用固定模板并仅保留最近 10 条分配和事件。",
        "",
        f"- 快照时间：`{generated_at}`",
        f"- 当前 Prompt：`{PROJECT_INSIGHT_PROMPT_VERSION}`",
        f"- 当前 Campaign：内容质量刷新（运行定位符 `{campaign_id}`）",
        (
            f"- Worker 配置：{campaign.get('worker_count', 0) if campaign else 0} "
            f"/ 上限 {MAX_PARALLEL_BACKFILL_RUNS}"
        ),
        f"- 执行面：`{execution_surface}`",
        f"- 自动监督进程：{supervisor_status}（PID {supervisor_pid}）",
        f"- 语义抽查模式：`{semantic_review_mode}`",
        f"- 语义抽查状态：`{semantic_audit_status}`",
        f"- 待审抽样检查点：{len(pending_samples):,}",
        f"- 全局刷新范围：{int(global_checkpoint.get('total_project_count', 0)):,}",
        f"- 全局已完成：{int(global_checkpoint.get('completed_project_count', 0)):,}",
        f"- 全局剩余：{int(global_checkpoint.get('remaining_project_count', 0)):,}",
        f"- 待语义审计候选：{int(global_checkpoint.get('pending_audit_project_count', 0)):,}",
        f"- 持久进度标记：`{TASK_PROGRESS_PATH.relative_to(REPOSITORY_ROOT).as_posix()}`",
        f"- 进度标记更新时间：`{global_progress.get('updated_at', '-')}`",
        f"- Campaign 目标：{campaign_total:,}",
        f"- 已分配：{dispatched_count:,}",
        f"- 已晋级：{promoted_count:,}",
        f"- 活动中：{active_count:,}",
        f"- 待分配：{remaining_dispatch_count:,}",
        f"- Review：{status_counts.get('review', 0):,}",
        f"- Failed：{status_counts.get('failed', 0):,}",
        f"- 已释放/取代：{status_counts.get('superseded', 0):,}",
        "",
        "## 执行原则",
        "",
        (
            "- 所有启动先读取持久任务进度标记，并以 Source、执行契约和 Project ID 集合与 "
            "current 权威资产对账；不依赖 Agent 会话记忆。"
        ),
        "- 运行 10、15 或 20 个程序 Worker 槽；任一项目完成后立即 Finalize 并补位。",
        "- Campaign 启动时一次冻结项目和 pre-refresh baseline；单项补位只检查本项目正式目录。",
        "- Campaign/Run ID 只用于恢复和审计；当前方案、程序类型和字段不编码试跑轮次。",
        (
            "- 每 300 个晋级结果冻结 8 个跨 Worker 样本，Main Session 可直接读取并与 Worker "
            "推进并行；循环中不 Compile、"
            "不发布、不部署。"
        ),
        (
            "- 程序校验格式、ID、Evidence、Taxonomy 与关系；自然语言具体性、真实性和表达"
            "质量由 Prompt、Worker 自检及 Main Session 阅读负责。"
        ),
        (
            "- 新 Campaign 的抽样审读不阻塞单项晋级或 Worker 补位；发现系统性缺陷时才请求"
            "优雅停止，单项缺陷只隔离对应项目。"
        ),
        "",
        "## 最近分配",
        "",
        "| 序号 | Worker | Project | Run | 状态 |",
        "| ---: | --- | --- | --- | --- |",
    ]
    lines.extend(
        f"| {row['sequence']} | {row['worker_id']} | {row['project_id']} | "
        f"`{row['run_id']}` | {row['status']} |"
        for row in recent_rows
    )
    if not recent_rows:
        lines.append("| - | - | - | - | not_started |")
    lines.extend(
        [
            "",
            "## 待审语义样本",
            "",
            "| 检查点 | Project | Worker | 可直接读取的 Run |",
            "| --- | --- | --- | --- |",
        ]
    )
    for sample in pending_samples[-3:]:
        for item in sample.get("items", []):
            lines.append(
                f"| {sample.get('checkpoint', '')} | {item.get('project_id', '')} | "
                f"{item.get('worker_id', '')} | `{item.get('run_directory', '')}` |"
            )
    if not pending_samples:
        lines.append("| - | - | - | - |")
    lines.extend(
        [
            "",
            "## 最近检查点",
            "",
            "| 时间 | 步骤 | Campaign | 结果 | 说明 |",
            "| --- | --- | --- | --- | --- |",
        ]
    )
    lines.extend(
        f"| {item.get('generated_at', '')} | {item.get('completed_step', '')} | "
        f"{item.get('run_id') or ''} | {item.get('outcome', '')} | "
        f"{item.get('note') or ''} |"
        for item in events
    )
    if not events:
        lines.append("| - | - | - | - | - |")
    lines.extend(
        [
            "",
            "## 当前门禁",
            "",
            (
                "- Schema、ID、Evidence、Taxonomy、prior 叙述锚点和跨文件关系继续由程序逐项"
                "并行校验；失败项目不会晋级。"
            ),
            "- Main Session 只审程序冻结的 Pilot/每 300 项/最终样本；抽读期间 Worker 不停机。",
            "- 系统性缺陷执行 InsightRefreshStop；孤立缺陷只处理对应项目，不重跑整批。",
            "- 全量完成后只 Compile 一次，再刷新必要的 Macro/趋势报告。",
            "",
        ]
    )
    INSIGHT_REFRESH_PROGRESS_PATH.write_text("\n".join(lines), encoding="utf-8")
    print(f"Insight refresh progress document: {INSIGHT_REFRESH_PROGRESS_PATH}")


def phase_status() -> None:
    run_pipeline("write-analysis-history")
    coverage = inspect_coverage()
    snapshot_path = REPOSITORY_ROOT / "data/current/source-snapshot.json"
    if not snapshot_path.is_file():
        raise ControlPlaneError("Current normalized source snapshot is missing. Run Prepare first.")
    snapshot = ParsedSourceSnapshot.model_validate_json(snapshot_path.read_text(encoding="utf-8"))
    representative_records = representative_source_records(snapshot)
    classifications = current_classifications(REPOSITORY_ROOT / "data", snapshot)
    source_boards_by_project: dict[str, set[str]] = {}
    for record in snapshot.records:
        source_boards_by_project.setdefault(record.project_id, set()).add(record.source_board)

    quality_policy = load_quality_policy(QUALITY_POLICY_PATH)
    eligible_bundles = load_latest_eligible_analysis_bundles(
        REPOSITORY_ROOT / "data/analysis-artifacts",
        quality_policy,
    )
    projects: list[dict[str, Any]] = []
    for project_id, record in representative_records.items():
        bundle = eligible_bundles.get(project_id)
        current_fingerprint = analysis_input_fingerprint(source_record_input(record))
        current_bundle = (
            bundle
            if bundle is not None and bundle.run.source_fingerprint == current_fingerprint
            else None
        )
        label = classifications.get(project_id) if current_bundle is None else None
        projects.append(
            {
                "project_id": project_id,
                "project_name": record.project_name,
                "developer_name": record.developer_name,
                "analysis_status": "approved"
                if current_bundle is not None
                else (label.scope if label else "pending"),
                "classification_summary": label.source_summary if label else None,
                "classification_inference": label.inference if label else None,
                "observed_tags": json.dumps(label.observed_tags) if label else None,
                "inferred_tags": json.dumps(label.inferred_tags) if label else None,
                "unknown_fields": "|".join(label.unknown_fields) if label else None,
                "analysis_agent": current_bundle.run.agent if current_bundle is not None else None,
                "analysis_model": current_bundle.run.model if current_bundle is not None else None,
                "analysis_prompt_version": (
                    current_bundle.run.prompt_version if current_bundle is not None else None
                ),
                "collected_on": record.collected_on.isoformat() if record.collected_on else None,
                "status": record.project_status.value,
                "primary_url": record.canonical_project_url or record.project_url,
                "source_boards": sorted(source_boards_by_project[project_id]),
            }
        )

    approved_count = sum(project["analysis_status"] == "approved" for project in projects)
    if (
        len(projects) != coverage["project_count"]
        or approved_count != coverage["eligible_analyzed_project_count"]
    ):
        raise ControlPlaneError("Formal analysis inventory does not match coverage inspection.")

    owner_directory = REPOSITORY_ROOT / "data/owner"
    owner_directory.mkdir(parents=True, exist_ok=True)
    inventory_path = owner_directory / "analysis-progress.csv"
    field_names = [
        "project_id",
        "project_name",
        "developer_name",
        "analysis_status",
        "analysis_agent",
        "analysis_model",
        "analysis_prompt_version",
        "collected_on",
        "status",
        "primary_url",
        "source_boards",
        "classification_summary",
        "classification_inference",
        "observed_tags",
        "inferred_tags",
        "unknown_fields",
    ]
    with inventory_path.open("w", encoding="utf-8-sig", newline="") as inventory_file:
        writer = csv.DictWriter(inventory_file, fieldnames=field_names)
        writer.writeheader()
        for project in sorted(
            projects,
            key=lambda value: (
                value.get("analysis_status") or "",
                value.get("collected_on") or "",
                value["project_id"],
            ),
        ):
            row = {name: project.get(name) for name in field_names}
            row["source_boards"] = "|".join(project.get("source_boards") or [])
            writer.writerow(row)

    print(json.dumps(coverage, ensure_ascii=False, indent=2))
    print(f"Exact project inventory: {inventory_path}")
    print(f"Approved Insight: {approved_count} / {len(projects)}")
    classified_count = sum(
        project["analysis_status"] == "classification_only" for project in projects
    )
    print(f"Classification only: {classified_count}")
    print(f"Pending Insight: {len(projects) - approved_count - classified_count}")


def phase_review() -> None:
    run_pipeline(
        "render-review-workspace",
        "--runs-root",
        "data/runs",
        "--output",
        "data/owner/review-workspace.html",
    )
    print(
        "Open data/owner/review-workspace.html in a browser. "
        "The file is local-only and ignored by Git."
    )


def phase_data_compact(*, apply: bool, migrate_only: bool = False) -> None:
    arguments = [
        "compact-data",
        "--repository-root",
        ".",
        "--quality-policy",
        "config/quality/defaults.json",
    ]
    if apply:
        arguments.append("--apply")
    if migrate_only:
        arguments.append("--migrate-only")
    run_pipeline(*arguments)


def require_baseline(message: str) -> None:
    if not (REPOSITORY_ROOT / "data/current/source-snapshot.json").is_file():
        raise ControlPlaneError(message)


def phase_prepare(run_id: str) -> None:
    require_baseline(
        "Incremental baseline is missing. Run "
        "'uv run python -m cid_insights bootstrap-baseline' once as the owner."
    )
    inspection = inspect_runs()
    if not inspection["safe_to_start_daily_run"]:
        matching_run = next(
            (run for run in inspection["runs"] if run["run_id"] == run_id),
            None,
        )
        retrying_same_created_run = (
            matching_run is not None
            and inspection.get("active_run_count") == 1
            and not inspection.get("operator_attention_required", False)
            and matching_run.get("recommended_action") == "prepare"
            and not matching_run.get("issues")
        )
        repairing_same_identity_run = (
            matching_run is not None
            and inspection.get("active_run_count") == 1
            and {issue["code"] for issue in matching_run.get("issues", [])}
            == {"stale_source_identity_decisions"}
        )
        # The pipeline additionally refuses re-prepare once any research output,
        # Attempt ledger or validated/review/failed Job exists.
        if not (retrying_same_created_run or repairing_same_identity_run):
            raise ControlPlaneError(
                "A new daily run is not safe. Run Inspect and resolve the active run or "
                "operator issue."
            )
    frozen_source = os.environ.get("CID_INSIGHTS_FROZEN_SOURCE")
    run_pipeline(
        "prepare-run",
        *(["--frozen-source", frozen_source] if frozen_source else []),
        "--run-id",
        run_id,
        "--sources",
        "config/sources/sources.json",
        "--identity-decisions",
        "config/identity/project-decisions.json",
        "--baseline",
        "data/current/source-snapshot.json",
        "--triggered-via",
        "owner_control",
    )
    prepared = inspect_runs()
    selected = next(
        (run for run in prepared["runs"] if run["run_id"] == run_id),
        None,
    )
    if selected is None:
        raise ControlPlaneError(f"Prepared run '{run_id}' is absent from run inspection.")
    if prepared["operator_attention_required"] or selected["recommended_action"] in {
        "review",
        "repair",
    }:
        issue_codes = ", ".join(issue["code"] for issue in selected["issues"])
        raise ControlPlaneError(
            f"Prepared run '{run_id}' requires operator attention: {issue_codes}"
        )


def research_launch_environment(
    *,
    run_id: str,
    research_limit: int,
    execution_surface: str,
    handoff_path: Path,
    agent_summary_path: Path | None = None,
) -> dict[str, str]:
    run_directory = REPOSITORY_ROOT / "data/runs" / run_id
    environment = os.environ.copy()
    pipeline_source = str(REPOSITORY_ROOT / "pipeline/src")
    existing_python_path = environment.get("PYTHONPATH")
    environment["PYTHONPATH"] = (
        pipeline_source
        if not existing_python_path
        else f"{pipeline_source}{os.pathsep}{existing_python_path}"
    )
    environment.update(
        {
            # Nested Codex runs use a workspace sandbox and cannot rely on the
            # user's global uv cache being readable.
            "UV_CACHE_DIR": str(REPOSITORY_ROOT / "data/owner/cache/uv"),
            "CID_INSIGHTS_WORKSPACE_ROOT": str(REPOSITORY_ROOT),
            "CID_INSIGHTS_RUN_ID": run_id,
            "CID_INSIGHTS_RUN_DIRECTORY": str(run_directory),
            "CID_INSIGHTS_PENDING_JOBS_DIRECTORY": str(run_directory / "jobs/pending"),
            "CID_INSIGHTS_RESEARCH_PROMPT": str(REPOSITORY_ROOT / "prompts/project-insight.md"),
            "CID_INSIGHTS_ORCHESTRATION_PROMPT": str(RESEARCH_RUN_PROMPT_PATH),
            "CID_INSIGHTS_HANDOFF_PATH": str(handoff_path),
            "CID_INSIGHTS_AGENT_SUMMARY_PATH": str(agent_summary_path or AGENT_SUMMARY_PATH),
            "CID_INSIGHTS_RESEARCH_LIMIT": str(research_limit),
            "CID_INSIGHTS_EXECUTION_SURFACE": execution_surface,
            "CID_INSIGHTS_AGENT_MODEL": PROJECT_INSIGHT_MODEL_POLICY.model,
            "CID_INSIGHTS_REASONING_EFFORT": PROJECT_INSIGHT_MODEL_POLICY.reasoning_effort,
            "CID_INSIGHTS_SERVICE_TIER": PROJECT_INSIGHT_MODEL_POLICY.service_tier,
            "CID_INSIGHTS_PYTHON": sys.executable,
        }
    )
    return environment


def render_research_handoff(
    *,
    run_id: str,
    research_limit: int,
    execution_surface: str,
) -> str:
    handoff = RESEARCH_RUN_PROMPT_PATH.read_text(encoding="utf-8")
    replacements = {
        "{{WORKSPACE_ROOT}}": REPOSITORY_ROOT.as_posix(),
        "{{RUN_ID}}": run_id,
        "{{RESEARCH_LIMIT}}": str(research_limit),
        "{{EXECUTION_SURFACE}}": execution_surface,
        "{{MODEL}}": PROJECT_INSIGHT_MODEL_POLICY.model,
        "{{REASONING_EFFORT}}": PROJECT_INSIGHT_MODEL_POLICY.reasoning_effort,
        "{{SERVICE_TIER}}": PROJECT_INSIGHT_MODEL_POLICY.service_tier,
    }
    for placeholder, value in replacements.items():
        handoff = handoff.replace(placeholder, value)
    if "{{" in handoff or "}}" in handoff:
        raise ControlPlaneError("Research run Prompt contains an unresolved placeholder.")
    return handoff


def render_desktop_project_request(
    *,
    run_id_prefix: str,
    research_limit: int,
    batch_count: int,
) -> str:
    request = DESKTOP_PROJECT_PROMPT_PATH.read_text(encoding="utf-8")
    replacements = {
        "{{WORKSPACE_ROOT}}": REPOSITORY_ROOT.as_posix(),
        "{{RUN_ID_PREFIX}}": run_id_prefix,
        "{{RESEARCH_LIMIT}}": str(research_limit),
        "{{BATCH_COUNT}}": str(batch_count),
    }
    for placeholder, value in replacements.items():
        request = request.replace(placeholder, value)
    if "{{" in request or "}}" in request:
        raise ControlPlaneError("Desktop project Prompt contains an unresolved placeholder.")
    return request


def render_desktop_workers_request(
    *,
    run_id_prefix: str,
    assignments: list[dict[str, Any]],
    campaign_type: str = "standard",
) -> str:
    request = DESKTOP_WORKERS_PROMPT_PATH.read_text(encoding="utf-8")
    assignment_rows = "\n".join(
        (
            "| {worker_id} | `{project_id}` | `{run_id}` | `{request_path}` | "
            "{session_action} | {thread_id} |"
        ).format(**assignment)
        for assignment in assignments
    )
    replacements = {
        "{{WORKSPACE_ROOT}}": REPOSITORY_ROOT.as_posix(),
        "{{RUN_ID_PREFIX}}": run_id_prefix,
        "{{WORKER_COUNT}}": str(len(assignments)),
        "{{TOTAL_PROJECT_COUNT}}": str(
            max(assignment.get("campaign_total", len(assignments)) for assignment in assignments)
        ),
        "{{WORKER_ASSIGNMENTS}}": assignment_rows,
        "{{CAMPAIGN_TYPE}}": campaign_type,
        "{{WORKER_PROMPT}}": (
            CONTENT_REFRESH_WORKER_PROMPT_PATH.relative_to(REPOSITORY_ROOT).as_posix()
            if campaign_type == "content_quality_refresh"
            else "prompts/project-insight.md"
        ),
    }
    for placeholder, value in replacements.items():
        request = request.replace(placeholder, value)
    if "{{" in request or "}}" in request:
        raise ControlPlaneError("Desktop Worker Prompt contains an unresolved placeholder.")
    return request


def desktop_campaign_path(run_id_prefix: str) -> Path:
    return DESKTOP_CAMPAIGNS_DIRECTORY / f"{run_id_prefix}.json"


def save_desktop_campaign(campaign: dict[str, Any]) -> None:
    path = desktop_campaign_path(campaign["run_id_prefix"])
    campaign["updated_at"] = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    atomic_write_text(path, json.dumps(campaign, ensure_ascii=False, indent=2) + "\n")


def create_desktop_campaign(campaign: dict[str, Any]) -> None:
    """Claim a new campaign id before any project Run is reserved."""
    path = desktop_campaign_path(campaign["run_id_prefix"])
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with path.open("x", encoding="utf-8") as campaign_file:
            json.dump(campaign, campaign_file, ensure_ascii=False, indent=2)
            campaign_file.write("\n")
    except FileExistsError as error:
        raise ControlPlaneError(
            f"Desktop Worker campaign already exists: {path}. Use DesktopWorkerAdvance "
            "for completed Workers, or DesktopWorkerNext after a separate Finalize."
        ) from error


def load_desktop_campaign(run_id_prefix: str) -> dict[str, Any]:
    path = desktop_campaign_path(run_id_prefix)
    if not path.is_file():
        raise ControlPlaneError(
            f"Desktop Worker campaign does not exist: {path}. Run DesktopWorkers first."
        )
    campaign = json.loads(path.read_text(encoding="utf-8"))
    if campaign.get("schema_version") not in {"1.0", "1.1"} or not isinstance(
        campaign.get("assignments"), list
    ):
        raise ControlPlaneError(f"Invalid Desktop Worker campaign: {path}")
    if campaign.get("schema_version") == "1.1" and (
        campaign.get("campaign_type") != "content_quality_refresh"
        or not isinstance(campaign.get("refresh_targets"), list)
        or not isinstance(campaign.get("execution_contract_sha256"), str)
    ):
        raise ControlPlaneError(f"Invalid content refresh campaign: {path}")
    return campaign


@contextmanager
def desktop_campaign_claim_lock(run_id_prefix: str):
    """Serialize campaign claims so concurrent completions cannot lose an assignment."""
    lock_path = desktop_campaign_path(run_id_prefix).with_suffix(".claim-lock")
    try:
        lock_path.mkdir(parents=True)
    except FileExistsError as error:
        raise ControlPlaneError(
            f"Desktop Worker campaign claim is already in progress: {lock_path}. "
            "Wait for the coordinator operation to finish; after a crashed process, "
            "inspect active Runs before removing this local lock."
        ) from error
    try:
        yield
    finally:
        lock_path.rmdir()


def load_desktop_worker_pool(path: Path | None = None) -> dict[str, dict[str, str]]:
    """Load stable Desktop Worker identities used across analysis waves."""
    path = path or DESKTOP_WORKER_POOL_PATH
    if not path.is_file():
        return {}
    payload = json.loads(path.read_text(encoding="utf-8"))
    workers = payload.get("workers")
    if payload.get("schema_version") != "1.0" or not isinstance(workers, list):
        raise ControlPlaneError(f"Invalid Desktop Worker pool: {path}")
    bindings: dict[str, dict[str, str]] = {}
    for worker in workers:
        if not isinstance(worker, dict):
            raise ControlPlaneError(f"Invalid Desktop Worker binding in {path}")
        worker_id = worker.get("worker_id")
        thread_id = worker.get("thread_id")
        host_id = worker.get("host_id", "local")
        if (
            worker_id
            not in {f"worker-{index:02d}" for index in range(1, MAX_PARALLEL_BACKFILL_RUNS + 1)}
            or not isinstance(thread_id, str)
            or not thread_id.strip()
            or not isinstance(host_id, str)
            or not host_id.strip()
            or worker_id in bindings
        ):
            raise ControlPlaneError(f"Invalid Desktop Worker binding in {path}: {worker!r}")
        bindings[worker_id] = {
            "worker_id": worker_id,
            "thread_id": thread_id.strip(),
            "host_id": host_id.strip(),
        }
    return bindings


def phase_desktop_worker_pool(worker_sessions: list[str]) -> None:
    """Inspect or update the persistent mapping from Worker IDs to Desktop Sessions."""
    bindings = load_desktop_worker_pool()
    for raw_binding in worker_sessions:
        worker_id, separator, thread_id = raw_binding.partition("=")
        worker_id = worker_id.strip().lower()
        thread_id = thread_id.strip()
        if (
            separator != "="
            or worker_id
            not in {f"worker-{index:02d}" for index in range(1, MAX_PARALLEL_BACKFILL_RUNS + 1)}
            or not thread_id
        ):
            raise ControlPlaneError(
                "--worker-session must use worker-01=<desktop-thread-id> through worker-20."
            )
        bindings[worker_id] = {
            "worker_id": worker_id,
            "thread_id": thread_id,
            "host_id": "local",
        }
    payload = {
        "schema_version": "1.0",
        "updated_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "execution_surface": "chatgpt_desktop_session",
        "reuse_policy": "prefer_registered_session",
        "workers": [bindings[worker_id] for worker_id in sorted(bindings)],
    }
    if worker_sessions:
        DESKTOP_WORKER_POOL_PATH.parent.mkdir(parents=True, exist_ok=True)
        DESKTOP_WORKER_POOL_PATH.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        print(f"Desktop Worker pool updated: {DESKTOP_WORKER_POOL_PATH.resolve()}")
    print(json.dumps(payload, ensure_ascii=False, indent=2))


class ResearchDeadlineReached(ControlPlaneError):
    """Owner's absolute stop time has passed; do not refill or advance phases."""


def incremental_research_deadline() -> float | None:
    raw = os.environ.get("CID_INSIGHTS_RESEARCH_DEADLINE")
    if raw is None:
        return None
    try:
        cutoff = datetime.fromisoformat(raw)
        if cutoff.tzinfo is None:
            raise ValueError
        return cutoff.timestamp()
    except ValueError as error:
        raise ControlPlaneError(
            "Research deadline requires an ISO timestamp with offset"
        ) from error


def run_codex_research(
    handoff_path: Path,
    *,
    environment: dict[str, str],
    agent_summary_path: Path,
    events_path: Path | None = None,
    error_log_path: Path | None = None,
    ephemeral: bool = False,
    update_latest_alias: bool = True,
    announce_manual_finalize: bool = True,
    process_metadata_path: Path | None = None,
    campaign_id: str | None = None,
    managed_run_id: str | None = None,
    working_directory: Path = REPOSITORY_ROOT,
    program_managed_worker: bool = False,
    timeout_seconds: int | None = None,
    deadline: float | None = None,
) -> None:
    executable = os.environ.get("CID_INSIGHTS_CODEX_EXECUTABLE") or shutil.which("codex")
    if executable is None:
        raise ControlPlaneError(
            "Codex CLI is unavailable. Install or expose 'codex', then retry; "
            f"the generated shared research Prompt remains at {handoff_path}."
        )
    arguments = [executable, "exec"]
    if program_managed_worker:
        # Single-project Workers only need the built-in shell/file tools and live
        # web search. Avoid loading the desktop user's plugins, MCP servers,
        # collaboration surfaces and multimedia runtimes once
        # per slot; those helpers otherwise multiply process and memory use. The
        # controlled Run sandbox replaces user/project execpolicy rules so a
        # personal allow-list cannot silently block the required shell tools.
        arguments.extend(("--ignore-user-config", "--ignore-rules"))
        # GPT-6.3 Astra's catalog declares code_mode_only: this host is required
        # for file/Shell tools, not an optional plugin surface.
        arguments.extend(("--enable", "code_mode", "--enable", "code_mode_host"))
        arguments.extend(("--config", "project_doc_max_bytes=65536"))
        for feature in PROGRAM_MANAGED_CODEX_DISABLED_FEATURES:
            arguments.extend(("--disable", feature))
    arguments.extend(
        [
            "--cd",
            str(working_directory),
            "--model",
            PROJECT_INSIGHT_MODEL_POLICY.model,
            "--config",
            f'model_reasoning_effort="{PROJECT_INSIGHT_MODEL_POLICY.reasoning_effort}"',
            "--config",
            f'service_tier="{PROJECT_INSIGHT_MODEL_POLICY.service_tier}"',
            "--config",
            'approval_policy="never"',
            "--config",
            'web_search="live"',
            "--sandbox",
            "workspace-write",
            "--output-last-message",
            str(agent_summary_path),
        ]
    )
    windows_sandbox = None
    if program_managed_worker and os.name == "nt":
        # --ignore-user-config also removes the Windows sandbox implementation.
        windows_sandbox = environment.get(
            "CID_INSIGHTS_WINDOWS_SANDBOX", PROGRAM_MANAGED_CODEX_WINDOWS_SANDBOX
        )
        if windows_sandbox not in {"unelevated", "mxc"}:
            raise ControlPlaneError("Unsupported CID Insights Windows sandbox")
        arguments.extend(("--config", f'windows.sandbox="{windows_sandbox}"'))
    if ephemeral:
        arguments.append("--ephemeral")
    if events_path is not None:
        arguments.append("--json")
    arguments.append("-")
    popen_options: dict[str, Any] = {
        "cwd": working_directory,
        "text": True,
        "encoding": "utf-8",
        "env": environment,
        "stdin": subprocess.PIPE,
    }
    if os.name == "nt":
        popen_options["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        popen_options["start_new_session"] = True
    output_file = None
    error_file = None
    process: subprocess.Popen[str] | None = None
    windows_job_handle: int | None = None
    try:
        if events_path is not None:
            events_path.parent.mkdir(parents=True, exist_ok=True)
            output_file = events_path.open("w", encoding="utf-8")
            popen_options["stdout"] = output_file
            if timeout_seconds is None:
                timeout_seconds = INSIGHT_REFRESH_CODEX_TIMEOUT_SECONDS
        if error_log_path is not None:
            error_log_path.parent.mkdir(parents=True, exist_ok=True)
            error_file = error_log_path.open("w", encoding="utf-8")
            popen_options["stderr"] = error_file
        if deadline is not None and time.time() >= deadline:
            raise ResearchDeadlineReached("Research deadline reached before Worker launch")
        process = subprocess.Popen(arguments, **popen_options)
        if process_metadata_path is not None:
            # Attach before any disk I/O: launchers can immediately spawn children.
            windows_job_handle = attach_process_to_parent_lifetime_job(process)
            save_managed_process_metadata(
                process_metadata_path,
                status="running",
                windows_job_object=windows_job_handle is not None,
                pid=process.pid,
                owner_pid=os.getpid(),
                campaign_id=campaign_id,
                run_id=managed_run_id or process_metadata_path.parent.name,
                expected_command_fragments=[
                    "codex",
                    "exec",
                    str(agent_summary_path),
                ],
                worker_surface=(
                    "project_research_minimal" if program_managed_worker else "default"
                ),
                disabled_features=(
                    list(PROGRAM_MANAGED_CODEX_DISABLED_FEATURES) if program_managed_worker else []
                ),
                user_config_ignored=program_managed_worker,
                execpolicy_rules_ignored=program_managed_worker,
                windows_sandbox=windows_sandbox,
                started_at=_utc_timestamp(),
            )
        try:
            wait_seconds: float | None = timeout_seconds
            if deadline is not None:
                remaining = max(0.0, deadline - time.time())
                wait_seconds = remaining if wait_seconds is None else min(wait_seconds, remaining)
            process.communicate(
                input=handoff_path.read_text(encoding="utf-8"),
                timeout=wait_seconds,
            )
        except subprocess.TimeoutExpired:
            cutoff = deadline is not None and time.time() >= deadline
            # Stop by ancestry first: a launcher may have forked before Job attachment.
            if process.poll() is None:
                terminate_process_tree(process.pid)
            if windows_job_handle is not None:
                close_windows_handle(windows_job_handle)
                windows_job_handle = None
            with suppress(subprocess.TimeoutExpired):
                process.communicate(timeout=10)
            if process_metadata_path is not None:
                save_managed_process_metadata(
                    process_metadata_path,
                    status="interrupted" if cutoff else "timeout",
                    exit_code=process.returncode,
                    finished_at=_utc_timestamp(),
                )
            if cutoff and process.poll() is not None:
                ledger = load_research_attempt_ledger(working_directory)
                if ledger and ledger.has_active_attempt:
                    finish_research_attempt(
                        job_directory=working_directory,
                        outcome="interrupted",
                        failure_code="owner_deadline",
                        failure_message="Research window ended; partial output preserved.",
                    )
                raise ResearchDeadlineReached("Worker stopped at the research deadline") from None
            raise
        if process.returncode:
            if process_metadata_path is not None:
                save_managed_process_metadata(
                    process_metadata_path,
                    status="failed",
                    exit_code=process.returncode,
                    finished_at=_utc_timestamp(),
                )
            raise subprocess.CalledProcessError(process.returncode, arguments)
        if process_metadata_path is not None:
            save_managed_process_metadata(
                process_metadata_path,
                status="exited",
                exit_code=0,
                finished_at=_utc_timestamp(),
            )
    except BaseException:
        if process is not None and process.poll() is None:
            terminate_process_tree(process.pid)
            with suppress(subprocess.TimeoutExpired):
                process.wait(timeout=10)
        if process_metadata_path is not None:
            metadata = load_json_file(process_metadata_path) or {}
            if metadata.get("status") == "running":
                save_managed_process_metadata(
                    process_metadata_path,
                    status="interrupted",
                    exit_code=process.returncode if process is not None else None,
                    finished_at=_utc_timestamp(),
                )
        raise
    finally:
        close_windows_handle(windows_job_handle)
        if output_file is not None:
            output_file.close()
        if error_file is not None:
            error_file.close()
    if update_latest_alias:
        AGENT_SUMMARY_PATH.parent.mkdir(parents=True, exist_ok=True)
        AGENT_SUMMARY_PATH.write_text(
            agent_summary_path.read_text(encoding="utf-8"),
            encoding="utf-8",
        )
    print(f"Codex research finished. Agent summary: {agent_summary_path}")
    if update_latest_alias:
        print(f"Latest Agent summary alias: {AGENT_SUMMARY_PATH}")
    if announce_manual_finalize:
        print(
            "Run Finalize separately so deterministic validation and promotion "
            "remain an explicit owner action."
        )


def run_automated_codex_assignment(assignment: dict[str, Any]) -> None:
    """Execute one isolated campaign assignment with the production Codex policy."""
    run_id = assignment["run_id"]
    run_directory = REPOSITORY_ROOT / "data/runs" / run_id
    pending_directory = run_directory / "jobs/pending"
    pending_jobs = sorted(
        (path for path in pending_directory.iterdir() if path.is_dir()),
        key=lambda path: path.name,
    )
    if len(pending_jobs) != 1:
        raise ControlPlaneError(
            f"Automated Worker Run {run_id} must contain exactly one pending Insight Job."
        )
    handoff_path = research_handoff_path(run_id)
    summary_path = research_summary_path(run_id)
    handoff_path.write_text(
        render_research_handoff(
            run_id=run_id,
            research_limit=1,
            execution_surface="codex_cli",
        ),
        encoding="utf-8",
    )
    environment = research_launch_environment(
        run_id=run_id,
        research_limit=1,
        execution_surface="codex_cli",
        handoff_path=handoff_path,
        agent_summary_path=summary_path,
    )
    environment["PYTHONDONTWRITEBYTECODE"] = "1"
    environment["UV_NO_SYNC"] = "1"
    run_codex_research(
        handoff_path,
        environment=environment,
        agent_summary_path=summary_path,
        events_path=run_directory / "codex-events.jsonl",
        error_log_path=run_directory / "codex-stderr.log",
        ephemeral=True,
        update_latest_alias=False,
        announce_manual_finalize=False,
        process_metadata_path=run_directory / "codex-process.json",
        campaign_id=assignment.get("_campaign_id"),
        program_managed_worker=True,
        # workspace-write is rooted at this one-project Run. The Worker can read the
        # repository and execute validators, but cannot format or patch shared
        # code, Prompt, Schema, Taxonomy, or another Worker's output.
        working_directory=run_directory,
    )


def reconcile_incremental_model(job_directory: Path) -> None:
    """Apply the current execution policy only before a new incremental attempt."""
    path = job_directory / "analysis-job.json"
    payload = json.loads(path.read_text(encoding="utf-8"))
    old_model = payload.get("required_model")
    policy = PROJECT_INSIGHT_MODEL_POLICY
    if old_model is None or old_model == policy.model:
        return
    job = AnalysisJob.model_validate(payload)
    if (
        job.trigger_mode not in {"incremental_change", "incremental_queue"}
        or job.analysis_mode == "content_quality_refresh"
        or job.job_id != job_directory.name
        or job.prompt_version != PROJECT_INSIGHT_PROMPT_VERSION
        or job.required_reasoning_effort != policy.reasoning_effort
        or job.required_service_tier != policy.service_tier
        or old_model != "gpt-6.2-sol"
        or policy.model != "gpt-6.3-astra"
    ):
        raise ControlPlaneError(f"Model transition not authorized for {job.job_id}")
    record = load_json_file(job_directory / "codex-process.json") or {}
    ledger = load_research_attempt_ledger(job_directory)
    if (
        record.get("status") == "running"
        or (
            ledger and (ledger.has_active_attempt or ledger.succeeded or ledger.retry_limit_reached)
        )
        or any((job_directory / "output").glob("*"))
    ):
        raise ControlPlaneError(f"Cannot change a reserved or completed Job: {job.job_id}")
    change = {
        "job_id": job.job_id,
        "previous_model": old_model,
        "required_model": policy.model,
        "prior_attempts": len(ledger.attempts) if ledger else 0,
        "changed_at": _utc_timestamp(),
    }
    payload["required_model"] = policy.model
    AnalysisJob.model_validate(payload)
    atomic_write_text(job_directory / "model-transition.json", json.dumps(change, indent=2))
    atomic_write_text(path, json.dumps(payload, ensure_ascii=False, indent=2) + "\n")


def run_automated_incremental_research_job(*, run_id: str, job_directory: Path) -> None:
    """Run one existing daily-run Job in an isolated minimal Codex worker."""
    deadline = incremental_research_deadline()
    if deadline is not None and time.time() >= deadline:
        raise ResearchDeadlineReached("Research deadline reached before Job pickup")
    job_path = job_directory / "analysis-job.json"
    if not job_path.is_file():
        raise ControlPlaneError(f"Incremental research Job is missing: {job_path}")
    job = json.loads(job_path.read_text(encoding="utf-8"))
    output_directory = REPOSITORY_ROOT / job["output_directory"]
    if output_directory.parent != job_directory:
        raise ControlPlaneError(
            f"Incremental research Job output escapes its Job directory: {job_path}"
        )

    archive_failed_research_output(job_directory)
    reconcile_incremental_model(job_directory)
    handoff_path = job_directory / "agent-request.md"
    agent_summary_path = job_directory / "agent-last-message.md"
    handoff = render_research_handoff(
        run_id=run_id,
        research_limit=1,
        execution_surface="codex_cli",
    )
    handoff += (
        "\n## 程序分配的唯一 Job\n\n"
        f"只处理 `{job_path.relative_to(REPOSITORY_ROOT).as_posix()}`。"
        "不得扫描、领取或写入其他 Job；不得再次调用 Research、Analyze、"
        "DesktopWorkers、InsightRefresh 或任何带 ExecuteAgent 的控制面。"
        "当前进程已经是执行研究的单项目 Worker，直接从 begin-research-attempt 开始。\n"
        "Windows 沙箱的文件助手可能无响应。生成的研究数据请按文件用内置业务导入命令提交，"
        "不要使用文件补丁工具写研究数据。PowerShell 示例（stdin 为 UTF-8 JSON 对象，"
        "键为相对 output 的文件名，值为 JSON 对象或文本；一次一份，不拼接整个 Bundle）：\n"
        "$OutputEncoding=[System.Text.UTF8Encoding]::new($false)\n"
        '@\'\n{"project-brief.md":"替换为完整简报正文"}\n\'@ | '
        "& $env:CID_INSIGHTS_PYTHON -m cid_insights.worker_data\n"
        "来源正文文件名使用 source-snapshots/英文数字下划线.txt。先导入真实来源正文，"
        "再导入 source-snapshots.json；程序按原文自动填写 byte_count 和 content_sha256。"
        "导入不等于校验。校验和 Attempt 命令使用 CID_INSIGHTS_PYTHON。"
        "若工具连续两次长时间无响应，停止重复调用并明确报告，不把失败当成成功。\n"
    )
    handoff_path.write_text(handoff, encoding="utf-8")
    environment = research_launch_environment(
        run_id=run_id,
        research_limit=1,
        execution_surface="codex_cli",
        handoff_path=handoff_path,
        agent_summary_path=agent_summary_path,
    )
    environment["CID_INSIGHTS_JOB_DIRECTORY"] = str(job_directory)
    environment["PYTHONDONTWRITEBYTECODE"] = "1"
    environment["UV_NO_SYNC"] = "1"
    run_codex_research(
        handoff_path,
        environment=environment,
        agent_summary_path=agent_summary_path,
        events_path=job_directory / "codex-events.jsonl",
        error_log_path=job_directory / "codex-stderr.log",
        ephemeral=True,
        update_latest_alias=False,
        announce_manual_finalize=False,
        process_metadata_path=job_directory / "codex-process.json",
        campaign_id=run_id,
        managed_run_id=run_id,
        working_directory=job_directory,
        program_managed_worker=True,
        timeout_seconds=INCREMENTAL_RESEARCH_CODEX_TIMEOUT_SECONDS,
        deadline=deadline,
    )
    if incremental_research_job_needs_execution(job_directory):
        raise ControlPlaneError(
            f"Worker exited without a complete research bundle: {job_directory.name}; "
            "inspect agent-last-message.md and codex-events.jsonl before retrying."
        )
    ledger = load_research_attempt_ledger(job_directory)
    if ledger is None or not ledger.succeeded:
        raise ControlPlaneError(
            f"Worker exited without a successful research attempt: {job_directory.name}"
        )


def incremental_research_job_needs_execution(job_directory: Path) -> bool:
    """Match Inspect: failed output is not ready even if all files exist."""
    job_path = job_directory / "analysis-job.json"
    if not job_path.is_file():
        raise ControlPlaneError(f"Incremental research Job is missing: {job_path}")
    job = AnalysisJob.model_validate_json(job_path.read_text(encoding="utf-8"))
    ledger = load_research_attempt_ledger(job_directory)
    if ledger is not None and ledger.retry_limit_reached:
        raise ControlPlaneError(f"Research retry limit reached: {job_directory.name}")
    needs_execution = not analysis_output_is_complete(job_directory / "output", job) or (
        ledger is not None and not (ledger.succeeded or ledger.has_active_attempt)
    )
    return needs_execution


def current_serving_manifest_path() -> Path:
    pointer_path = REPOSITORY_ROOT / "data/serving/current.json"
    if not pointer_path.is_file():
        raise ControlPlaneError("Compiled serving data is missing. Run Compile first.")
    pointer = json.loads(pointer_path.read_text(encoding="utf-8"))
    manifest_path = REPOSITORY_ROOT / "data/serving" / pointer["manifest_path"]
    if not manifest_path.is_file():
        raise ControlPlaneError(f"Serving manifest is missing: {manifest_path}")
    return manifest_path


def phase_macro_prepare(
    *,
    report_type: str,
    period_start: str | None,
    period_end: str | None,
    topic: str | None,
) -> None:
    command = [
        "prepare-macro-insight",
        "--repository-root",
        ".",
        "--serving-manifest",
        str(current_serving_manifest_path().relative_to(REPOSITORY_ROOT)),
        "--output",
        "data/macro-runs",
        "--report-type",
        report_type,
        "--triggered-via",
        "owner_control",
    ]
    if period_start:
        command.extend(["--period-start", period_start])
    if period_end:
        command.extend(["--period-end", period_end])
    if topic:
        command.extend(["--topic", topic])
    job_path = Path(read_pipeline_text(*command))
    job = json.loads(job_path.read_text(encoding="utf-8"))
    print(f"Macro Insight Job: {job_path}")
    print(f"Macro Job ID: {job['macro_job_id']}")
    print(
        "Next: run MacroResearch with --run-id "
        f"{job['macro_job_id']} (and optionally --execute-agent)."
    )


def macro_launch_environment(
    *,
    macro_job_id: str,
    execution_surface: str,
    handoff_path: Path | None = None,
    agent_summary_path: Path | None = None,
) -> dict[str, str]:
    job_path = REPOSITORY_ROOT / "data/macro-runs" / macro_job_id / "macro-insight-job.json"
    job = json.loads(job_path.read_text(encoding="utf-8"))
    environment = os.environ.copy()
    pipeline_source = str(REPOSITORY_ROOT / "pipeline/src")
    existing_python_path = environment.get("PYTHONPATH")
    environment["PYTHONPATH"] = (
        pipeline_source
        if not existing_python_path
        else f"{pipeline_source}{os.pathsep}{existing_python_path}"
    )
    environment.update(
        {
            "UV_CACHE_DIR": str(REPOSITORY_ROOT / "data/owner/cache/uv"),
            "CID_INSIGHTS_WORKSPACE_ROOT": str(REPOSITORY_ROOT),
            "CID_INSIGHTS_MACRO_JOB_ID": macro_job_id,
            "CID_INSIGHTS_MACRO_JOB_PATH": str(job_path),
            "CID_INSIGHTS_MACRO_OUTPUT_DIRECTORY": str(REPOSITORY_ROOT / job["output_directory"]),
            "CID_INSIGHTS_MACRO_PROMPT": str(REPOSITORY_ROOT / "prompts/macro-insight.md"),
            "CID_INSIGHTS_ORCHESTRATION_PROMPT": str(MACRO_RUN_PROMPT_PATH),
            "CID_INSIGHTS_HANDOFF_PATH": str(handoff_path or MACRO_HANDOFF_PATH),
            "CID_INSIGHTS_AGENT_SUMMARY_PATH": str(agent_summary_path or MACRO_AGENT_SUMMARY_PATH),
            "CID_INSIGHTS_EXECUTION_SURFACE": execution_surface,
            "CID_INSIGHTS_AGENT_MODEL": MACRO_INSIGHT_MODEL_POLICY.model,
            "CID_INSIGHTS_REASONING_EFFORT": MACRO_INSIGHT_MODEL_POLICY.reasoning_effort,
            "CID_INSIGHTS_SERVICE_TIER": MACRO_INSIGHT_MODEL_POLICY.service_tier,
        }
    )
    return environment


def render_macro_handoff(*, macro_job_id: str, execution_surface: str) -> str:
    handoff = MACRO_RUN_PROMPT_PATH.read_text(encoding="utf-8")
    replacements = {
        "{{WORKSPACE_ROOT}}": REPOSITORY_ROOT.as_posix(),
        "{{MACRO_JOB_ID}}": macro_job_id,
        "{{EXECUTION_SURFACE}}": execution_surface,
    }
    for placeholder, value in replacements.items():
        handoff = handoff.replace(placeholder, value)
    if "{{" in handoff or "}}" in handoff:
        raise ControlPlaneError("Macro Insight Prompt contains an unresolved placeholder.")
    return handoff


def run_codex_macro_insight(
    *,
    environment: dict[str, str],
    handoff_path: Path,
    agent_summary_path: Path,
) -> None:
    executable = os.environ.get("CID_INSIGHTS_CODEX_EXECUTABLE") or shutil.which("codex")
    if executable is None:
        raise ControlPlaneError(
            f"Codex CLI is unavailable. The macro Prompt remains at {handoff_path}."
        )
    subprocess.run(
        [
            executable,
            "exec",
            "--cd",
            str(REPOSITORY_ROOT),
            "--model",
            MACRO_INSIGHT_MODEL_POLICY.model,
            "--config",
            f'model_reasoning_effort="{MACRO_INSIGHT_MODEL_POLICY.reasoning_effort}"',
            "--config",
            f'service_tier="{MACRO_INSIGHT_MODEL_POLICY.service_tier}"',
            "--config",
            'approval_policy="never"',
            "--sandbox",
            "workspace-write",
            "--output-last-message",
            str(agent_summary_path),
            "-",
        ],
        cwd=REPOSITORY_ROOT,
        input=handoff_path.read_text(encoding="utf-8"),
        text=True,
        encoding="utf-8",
        env=environment,
        check=True,
    )
    MACRO_AGENT_SUMMARY_PATH.parent.mkdir(parents=True, exist_ok=True)
    MACRO_AGENT_SUMMARY_PATH.write_text(
        agent_summary_path.read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    print(f"Macro Agent finished. Summary: {agent_summary_path}")
    print(f"Latest macro Agent summary alias: {MACRO_AGENT_SUMMARY_PATH}")
    print("Run MacroFinalize separately to validate and persist the local report artifact.")


def phase_macro_research(macro_job_id: str, execute_agent: bool) -> None:
    job_path = REPOSITORY_ROOT / "data/macro-runs" / macro_job_id / "macro-insight-job.json"
    if not job_path.is_file():
        raise ControlPlaneError(f"Macro Insight Job does not exist: {job_path}")
    execution_surface = "codex_cli" if execute_agent else "chatgpt_desktop_session"
    scoped_handoff_path = macro_handoff_path(macro_job_id)
    scoped_summary_path = macro_summary_path(macro_job_id)
    scoped_handoff_path.parent.mkdir(parents=True, exist_ok=True)
    rendered_handoff = render_macro_handoff(
        macro_job_id=macro_job_id,
        execution_surface=execution_surface,
    )
    scoped_handoff_path.write_text(rendered_handoff, encoding="utf-8")
    MACRO_HANDOFF_PATH.parent.mkdir(parents=True, exist_ok=True)
    MACRO_HANDOFF_PATH.write_text(rendered_handoff, encoding="utf-8")
    environment = macro_launch_environment(
        macro_job_id=macro_job_id,
        execution_surface=execution_surface,
        handoff_path=scoped_handoff_path,
        agent_summary_path=scoped_summary_path,
    )
    print(f"Macro Insight Prompt: {scoped_handoff_path.resolve()}")
    print(f"Latest macro Prompt alias: {MACRO_HANDOFF_PATH.resolve()}")
    print(
        "Configured Agent: "
        f"{MACRO_INSIGHT_MODEL_POLICY.model} / "
        f"{MACRO_INSIGHT_MODEL_POLICY.reasoning_effort} / "
        f"{MACRO_INSIGHT_MODEL_POLICY.service_tier}"
    )
    if execute_agent:
        run_codex_macro_insight(
            environment=environment,
            handoff_path=scoped_handoff_path,
            agent_summary_path=scoped_summary_path,
        )
    else:
        print(
            "Run again with --execute-agent, or ask ChatGPT Desktop to execute "
            f"{scoped_handoff_path.resolve()}."
        )


def phase_macro_finalize(macro_job_id: str) -> None:
    job_directory = REPOSITORY_ROOT / "data/macro-runs" / macro_job_id
    job_path = job_directory / "macro-insight-job.json"
    output_directory = job_directory / "output"
    if not job_path.is_file():
        raise ControlPlaneError(f"Macro Insight Job does not exist: {job_path}")
    run_pipeline(
        "promote-macro-insight",
        "--repository-root",
        ".",
        "--job",
        str(job_path.relative_to(REPOSITORY_ROOT)),
        "--output-directory",
        str(output_directory.relative_to(REPOSITORY_ROOT)),
        "--destination",
        "data/macro-insights",
    )


def _available_worker_memory_mib() -> int | None:
    if os.name != "nt":
        return None
    import ctypes

    class MemoryStatus(ctypes.Structure):
        _fields_ = [
            ("length", ctypes.c_uint32),
            ("load", ctypes.c_uint32),
            ("total_phys", ctypes.c_uint64),
            ("avail_phys", ctypes.c_uint64),
            ("total_page_file", ctypes.c_uint64),
            ("avail_page_file", ctypes.c_uint64),
            ("total_virtual", ctypes.c_uint64),
            ("avail_virtual", ctypes.c_uint64),
            ("avail_extended_virtual", ctypes.c_uint64),
        ]

    status = MemoryStatus()
    status.length = ctypes.sizeof(status)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
        return None
    return min(status.avail_phys, status.avail_page_file) // (1024 * 1024)


def incremental_refill_target(max_workers: int, active: int) -> int:
    """Budget only new workers; never interrupt a running job under pressure."""
    available = _available_worker_memory_mib()
    if available is None:
        return max_workers
    # Reserve 1.5 GiB for the desktop and 384 MiB per additional CLI/tool tree.
    extra = max(0, (available - 1536) // 384)
    return min(max_workers, max(1, active + extra))


def phase_research(run_id: str, limit: int, execute_agent: bool) -> None:
    deadline = incremental_research_deadline() if execute_agent else None
    if deadline is not None and time.time() >= deadline:
        raise ResearchDeadlineReached("Research window already closed")
    run_directory = REPOSITORY_ROOT / "data/runs" / run_id
    if not run_directory.is_dir():
        raise ControlPlaneError(f"Run directory does not exist: {run_directory}")
    pending_directory = run_directory / "jobs/pending"
    pending_jobs = sorted(
        (path for path in pending_directory.iterdir() if path.is_dir()),
        key=lambda path: path.name,
    )
    if not pending_jobs:
        raise ControlPlaneError(f"Run '{run_id}' has no pending Insight jobs.")
    classifications = load_classifications(REPOSITORY_ROOT / "data")
    if classifications:
        for directory in pending_jobs:
            job = AnalysisJob.model_validate_json((directory / "analysis-job.json").read_bytes())
            if job.project_id in classifications:
                raise ControlPlaneError("Classification-only Job: run Finalize instead of Research")

    owner_directory = REPOSITORY_ROOT / "data/owner"
    owner_directory.mkdir(parents=True, exist_ok=True)
    jobs_needing_research = [
        job_directory
        for job_directory in pending_jobs
        if incremental_research_job_needs_execution(job_directory)
    ]
    research_limit = min(limit, len(jobs_needing_research))
    execution_surface = "codex_cli" if execute_agent else "chatgpt_desktop_session"
    handoff = render_research_handoff(
        run_id=run_id,
        research_limit=research_limit,
        execution_surface=execution_surface,
    )
    scoped_handoff_path = research_handoff_path(run_id)
    scoped_summary_path = research_summary_path(run_id)
    scoped_handoff_path.write_text(handoff, encoding="utf-8")
    RESEARCH_HANDOFF_PATH.write_text(handoff, encoding="utf-8")
    print(f"Research Prompt: {scoped_handoff_path.resolve()}")
    print(f"Latest research Prompt alias: {RESEARCH_HANDOFF_PATH.resolve()}")
    print(f"Workspace root: {REPOSITORY_ROOT.resolve()}")
    print(f"Execution surface: {execution_surface}")
    print(
        "Configured Agent: "
        f"{PROJECT_INSIGHT_MODEL_POLICY.model} / "
        f"{PROJECT_INSIGHT_MODEL_POLICY.reasoning_effort} / "
        f"{PROJECT_INSIGHT_MODEL_POLICY.service_tier}"
    )
    print("The Agent will only research pending jobs; run Finalize separately afterward.")
    if execute_agent:
        if not jobs_needing_research:
            print("All pending Jobs already contain complete Worker bundles; run Finalize next.")
            return
        worker_cap = int(os.environ.get("CID_INSIGHTS_INCREMENTAL_WORKERS", "10"))
        if not 1 <= worker_cap <= MAX_PARALLEL_BACKFILL_RUNS:
            raise ControlPlaneError("CID_INSIGHTS_INCREMENTAL_WORKERS must be 1..20")
        # Probe fresh work before consuming another retry on an already interrupted job.
        jobs_needing_research.sort(key=lambda path: (path / "codex-process.json").exists())
        target_jobs = jobs_needing_research[:research_limit]
        worker_count = min(worker_cap, INCREMENTAL_RESEARCH_MAX_WORKERS, len(target_jobs))
        failures: list[str] = []
        started_count = 0
        failure_streak = 0
        interrupted_count = 0
        refill_stopped = False
        queued_jobs = iter(target_jobs)
        with ThreadPoolExecutor(
            max_workers=worker_count,
            thread_name_prefix="cid-incremental-research",
        ) as executor:
            futures = {}

            def refill() -> None:
                nonlocal started_count
                if refill_stopped:
                    return
                target = incremental_refill_target(worker_count, len(futures))
                if target < worker_count:
                    print(f"Memory-aware refill: {target}/{worker_count} incremental workers.")
                while len(futures) < target:
                    if deadline is not None and time.time() >= deadline:
                        return
                    job_directory = next(queued_jobs, None)
                    if job_directory is None:
                        return
                    futures[
                        executor.submit(
                            run_automated_incremental_research_job,
                            run_id=run_id,
                            job_directory=job_directory,
                        )
                    ] = job_directory
                    started_count += 1

            refill()
            while futures:
                completed, _ = wait(futures, return_when=FIRST_COMPLETED)
                for future in completed:
                    job_directory = futures.pop(future)
                    try:
                        future.result()
                    except ResearchDeadlineReached:
                        interrupted_count += 1
                        refill_stopped = True
                    except (ControlPlaneError, OSError, subprocess.SubprocessError) as error:
                        failures.append(f"{job_directory.name}: {error}")
                        print(f"Incremental research failed: {job_directory.name}: {error}")
                        failure_streak += 1
                        if failure_streak >= INCREMENTAL_RESEARCH_FAILURE_STREAK_LIMIT:
                            refill_stopped = True
                    else:
                        failure_streak = 0
                        print(f"Incremental research finished: {job_directory.name}")
                if refill_stopped and not interrupted_count:
                    print(
                        "Research refill stopped after repeated Worker failures; "
                        "draining active Workers."
                    )
                refill()
        successful = started_count - len(failures) - interrupted_count
        summary = (
            f"Program-managed incremental research finished: {successful} "
            f"succeeded, {len(failures)} failed, "
            f"{len(jobs_needing_research) - started_count} "
            "not started in this invocation."
        )
        stopped = interrupted_count > 0 or (deadline is not None and time.time() >= deadline)
        if stopped:
            summary += f" Deadline reached: {interrupted_count} interrupted."
        scoped_summary_path.write_text(summary + "\n", encoding="utf-8")
        AGENT_SUMMARY_PATH.write_text(summary + "\n", encoding="utf-8")
        print(summary)
        if stopped:
            raise ResearchDeadlineReached(summary)
        if failures:
            raise ControlPlaneError(
                "One or more incremental research Workers failed; completed Workers were "
                "preserved. " + " | ".join(failures)
            )
    else:
        print(
            "Run this phase again with --execute-agent to invoke 'codex exec', "
            f"or ask ChatGPT Desktop to execute {scoped_handoff_path.resolve()}."
        )


def phase_backfill(run_id: str, limit: int, selection_strategy: str) -> None:
    require_baseline(
        "Incremental baseline is missing. Bootstrap the baseline before "
        "preparing historical research."
    )
    inspection = inspect_runs()
    if inspection["selected_active_run_id"] is not None:
        raise ControlPlaneError(
            f"Finish active daily run '{inspection['selected_active_run_id']}' "
            "before preparing backfill."
        )
    maintenance_runs = [
        run for run in inspection["runs"] if run["run_kind"] in {"backfill", "manual_review"}
    ]
    blocking_maintenance_runs = [run for run in maintenance_runs if run["run_kind"] != "backfill"]
    if blocking_maintenance_runs:
        blocking_run = blocking_maintenance_runs[0]
        raise ControlPlaneError(
            f"Resume maintenance run '{blocking_run['run_id']}' before creating another backfill."
        )
    if len(maintenance_runs) >= MAX_PARALLEL_BACKFILL_RUNS:
        raise ControlPlaneError(
            f"At most {MAX_PARALLEL_BACKFILL_RUNS} active backfill runs may reserve "
            "projects concurrently."
        )
    coverage = inspect_coverage()
    if coverage["coverage_complete"]:
        print(
            "Formal Insight coverage is complete under model policy "
            f"{coverage['minimum_model_family']}."
        )
        return
    if coverage["remaining_unqueued_project_count"] == 0:
        print("Every remaining project is already reserved by an active analysis run.")
        return
    bounded_limit = min(limit, coverage["remaining_unqueued_project_count"])
    backfill_run_id = run_id if run_id.startswith("backfill-") else f"backfill-{run_id}"
    run_pipeline(
        "prepare-backfill",
        "--run-id",
        backfill_run_id,
        "--baseline",
        "data/current/source-snapshot.json",
        "--analysis-root",
        "data/analysis-artifacts",
        "--quality-policy",
        "config/quality/defaults.json",
        "--selection-strategy",
        selection_strategy,
        "--limit",
        str(bounded_limit),
        "--triggered-via",
        "owner_control",
    )


def phase_analyze(
    *,
    run_id: str,
    limit: int,
    project_ids: list[str],
    execute_agent: bool,
    selection_strategy: str,
) -> str | None:
    require_baseline(
        "Incremental baseline is missing. Bootstrap the baseline before requesting analysis."
    )
    if project_ids:
        effective_run_id = run_id if run_id.startswith("analysis-") else f"analysis-{run_id}"
        command_arguments = [
            "prepare-projects",
            "--run-id",
            effective_run_id,
            "--triggered-via",
            "owner_control",
        ]
        for project_id in project_ids:
            command_arguments.extend(["--project-id", project_id])
        run_pipeline(*command_arguments)
        summary_path = (
            REPOSITORY_ROOT / "data/runs" / effective_run_id / "manual-review-summary.json"
        )
    else:
        effective_run_id = run_id if run_id.startswith("backfill-") else f"backfill-{run_id}"
        phase_backfill(effective_run_id, limit, selection_strategy)
        summary_path = REPOSITORY_ROOT / "data/runs" / effective_run_id / "backfill-summary.json"
        if not summary_path.is_file():
            return None
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    if summary["analysis_job_count"] == 0:
        complete_empty_analysis_run(effective_run_id)
        print(
            "No Analysis Job was created. Every requested project already has a reusable analysis."
        )
        skipped = summary.get("skipped_analyzed_project_ids", [])
        if skipped:
            print("Skipped analyzed projects: " + ", ".join(skipped))
        return None
    phase_research(effective_run_id, limit, execute_agent)
    return effective_run_id


def complete_empty_analysis_run(run_id: str) -> None:
    """Close a duplicate-only analysis run without rebuilding unchanged public assets."""
    run_directory = f"data/runs/{run_id}"
    run_pipeline("process-run", "--run-directory", run_directory)


def phase_desktop_analyze(run_id: str, limit: int, batch_count: int) -> None:
    run_id_prefix = run_id.removeprefix("backfill-")
    DESKTOP_PROJECT_REQUEST_PATH.parent.mkdir(parents=True, exist_ok=True)
    DESKTOP_PROJECT_REQUEST_PATH.write_text(
        render_desktop_project_request(
            run_id_prefix=run_id_prefix,
            research_limit=limit,
            batch_count=batch_count,
        ),
        encoding="utf-8",
    )
    print(f"ChatGPT Desktop entry Prompt: {DESKTOP_PROJECT_REQUEST_PATH.resolve()}")
    print(
        "Start a ChatGPT Desktop Session and ask it to execute that file. "
        "The generated Prompt owns batching, per-item validation, and Finalize checkpoints."
    )


def phase_desktop_workers(
    *,
    run_id: str,
    worker_count: int,
    total_project_count: int | None,
    selection_strategy: str,
    campaign_type: str = "standard",
    execution_surface: str = "chatgpt_desktop_session",
) -> Path | None:
    """Start a rolling campaign backed by stable Desktop Worker Sessions."""
    if worker_count > MAX_PARALLEL_BACKFILL_RUNS:
        raise ControlPlaneError(
            f"DesktopWorkers supports at most {MAX_PARALLEL_BACKFILL_RUNS} workers per wave."
        )
    target_project_ids: list[str] = []
    refresh_targets: list[dict[str, str]] = []
    if campaign_type == "content_quality_refresh":
        refresh_targets = content_quality_refresh_campaign_targets()
        sync_content_refresh_inventory_progress(
            refresh_targets,
            phase="inventory_reconcile",
            status="running" if refresh_targets else "complete",
            campaign_id=run_id.removeprefix("backfill-"),
        )
        requested_count = total_project_count or len(refresh_targets)
        refresh_targets = refresh_targets[:requested_count]
        target_project_ids = [target["project_id"] for target in refresh_targets]
        total_project_count = len(target_project_ids)
        if not target_project_ids:
            print(
                "Every current formal Project Insight already uses "
                f"{PROJECT_INSIGHT_PROMPT_VERSION}."
            )
            return None
    elif total_project_count is None:
        total_project_count = worker_count
    run_id_prefix = run_id.removeprefix("backfill-")
    campaign_path = desktop_campaign_path(run_id_prefix)
    execution_contract_manifest = (
        content_refresh_execution_contract_manifest()
        if campaign_type == "content_quality_refresh"
        else None
    )
    campaign: dict[str, Any] = {
        "schema_version": "1.1" if campaign_type == "content_quality_refresh" else "1.0",
        "run_id_prefix": run_id_prefix,
        "worker_count": worker_count,
        "total_project_count": total_project_count,
        "campaign_type": campaign_type,
        "target_project_ids": target_project_ids,
        "refresh_targets": refresh_targets,
        "dispatched_count": 0,
        "selection_strategy": selection_strategy,
        "execution_surface": execution_surface,
        "prompt_version": PROJECT_INSIGHT_PROMPT_VERSION,
        "execution_contract_sha256": (
            content_refresh_execution_contract_fingerprint(execution_contract_manifest)
            if campaign_type == "content_quality_refresh"
            else None
        ),
        "execution_contract_manifest": execution_contract_manifest,
        "model": PROJECT_INSIGHT_MODEL_POLICY.model,
        "reasoning_effort": PROJECT_INSIGHT_MODEL_POLICY.reasoning_effort,
        "service_tier": PROJECT_INSIGHT_MODEL_POLICY.service_tier,
        "assignments": [],
        "retry_queue": [],
        "exhausted_project_failures": [],
    }
    create_desktop_campaign(campaign)
    worker_pool = (
        load_desktop_worker_pool() if execution_surface == "chatgpt_desktop_session" else {}
    )
    for worker_index in range(1, min(worker_count, total_project_count) + 1):
        assignment = dispatch_desktop_worker_assignment(
            campaign=campaign,
            worker_id=f"worker-{worker_index:02d}",
            worker_pool=worker_pool,
        )
        if assignment is None:
            break
        save_desktop_campaign(campaign)
    if not campaign["assignments"]:
        print("No unqueued project remains for Desktop Workers.")
        return None
    write_desktop_campaign_handoff(campaign)
    print(f"Worker campaign: {campaign_path.resolve()}")
    print(f"Worker manifest: {DESKTOP_WORKERS_MANIFEST_PATH.resolve()}")
    if execution_surface == "chatgpt_desktop_session":
        print(f"Desktop coordinator Prompt: {DESKTOP_WORKERS_REQUEST_PATH.resolve()}")
    print(
        f"Prepared {len(campaign['assignments'])} initial one-project Runs for a rolling "
        f"{total_project_count}-project campaign. Process each completion with "
        "DesktopWorkerAdvance; do not wait for a batch barrier."
    )
    return campaign_path


def content_refresh_retry_failure_reasons(run_id: str) -> list[str]:
    """Read deterministic rejection reasons from one isolated refresh Run."""
    run_directory = REPOSITORY_ROOT / "data/runs" / run_id
    reasons: list[str] = []
    for decision_path in sorted(
        (run_directory / "jobs/failed").glob("*/output/review-decision.json")
    ):
        decision = load_json_file(decision_path) or {}
        reasons.extend(
            str(reason).strip() for reason in decision.get("reasons", []) if str(reason).strip()
        )
    if not reasons:
        marker = load_json_file(run_directory / CAMPAIGN_SUPERSESSION_FILENAME) or {}
        detail = str(marker.get("detail", "")).strip()
        if detail:
            reasons.append(detail)
    return list(dict.fromkeys(reasons))


def write_content_refresh_retry_context(
    *,
    run_id: str,
    job_directory: Path,
    retry_of_run_id: str,
    attempt_number: int,
) -> None:
    """Give an isolated retry the previous deterministic failure without prior output."""
    reasons = content_refresh_retry_failure_reasons(retry_of_run_id)
    context_path = job_directory / "input/retry-context.json"
    payload = {
        "schema_version": "1.0",
        "retry_of_run_id": retry_of_run_id,
        "attempt_number": attempt_number,
        "deterministic_failure_reasons": reasons,
        "instructions": (
            "Correct every listed failure before reusing prior wording; do not read or copy "
            "the superseded Run output."
        ),
    }
    atomic_write_text(
        context_path,
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
    )
    request_path = research_handoff_path(run_id)
    request_text = request_path.read_text(encoding="utf-8")
    retry_section = (
        "\n## 本次自动重试的确定性上下文\n\n"
        f"本 Run 是 `{retry_of_run_id}` 的第 {attempt_number} 次项目尝试。开始写作前必须读取 "
        f"`{context_path.relative_to(REPOSITORY_ROOT).as_posix()}`，逐项修复其中的 "
        "`deterministic_failure_reasons`；不得复制被取代 Run 的输出，也不得忽略相同门禁再次提交。\n"
    )
    atomic_write_text(request_path, request_text.rstrip() + "\n" + retry_section)


def dispatch_desktop_worker_assignment(
    *,
    campaign: dict[str, Any],
    worker_id: str,
    worker_pool: dict[str, dict[str, str]],
) -> dict[str, Any] | None:
    """Reserve one unique project for an idle Worker and append it to the campaign."""
    retry_queue = campaign.setdefault("retry_queue", [])
    is_retry = campaign["dispatched_count"] >= campaign["total_project_count"]
    if is_retry and campaign.get("campaign_type") == "content_quality_refresh":
        promoted_project_ids = {
            entry.get("project_id") for entry in campaign.get("promotion_order", [])
        }
        retry_queue[:] = [
            item for item in retry_queue if item.get("project_id") not in promoted_project_ids
        ]
    if is_retry and not retry_queue:
        return None
    sequence = len(campaign["assignments"]) + 1
    item_run_id = f"{campaign['run_id_prefix']}-{worker_id}-item-{sequence:04d}"
    if campaign.get("campaign_type") == "content_quality_refresh":
        refresh_targets = campaign.get("refresh_targets", [])
        if is_retry:
            refresh_target = retry_queue.pop(0)
        else:
            target_index = campaign["dispatched_count"]
            refresh_target = (
                refresh_targets[target_index]
                if len(refresh_targets) > target_index
                else {"project_id": campaign["target_project_ids"][target_index]}
            )
        project_id = refresh_target["project_id"]
        baseline_path = refresh_target.get("refresh_baseline_directory")
        effective_run_id = phase_content_quality_refresh(
            run_id=item_run_id,
            project_id=project_id,
            refresh_baseline_directory=(
                REPOSITORY_ROOT / baseline_path if baseline_path is not None else None
            ),
            execution_surface=campaign.get("execution_surface", "chatgpt_desktop_session"),
        )
    else:
        effective_run_id = phase_analyze(
            run_id=item_run_id,
            limit=1,
            project_ids=[],
            execute_agent=False,
            selection_strategy=campaign["selection_strategy"],
        )
    if effective_run_id is None:
        return None
    pending_root = REPOSITORY_ROOT / "data/runs" / effective_run_id / "jobs/pending"
    job_directories = sorted(path for path in pending_root.iterdir() if path.is_dir())
    if len(job_directories) != 1:
        raise ControlPlaneError(
            f"Desktop Worker Run {effective_run_id} must contain exactly one pending Job."
        )
    if is_retry:
        write_content_refresh_retry_context(
            run_id=effective_run_id,
            job_directory=job_directories[0],
            retry_of_run_id=refresh_target["retry_of_run_id"],
            attempt_number=int(refresh_target.get("retry_attempt", 2)),
        )
    job = json.loads((job_directories[0] / "analysis-job.json").read_text(encoding="utf-8"))
    project_id = job["project_id"]
    if not is_retry and any(item["project_id"] == project_id for item in campaign["assignments"]):
        raise ControlPlaneError(f"Duplicate Desktop Worker project allocation: {project_id}")
    worker_binding = worker_pool.get(worker_id)
    program_managed = campaign.get("execution_surface") == "codex_cli"
    assignment = {
        "sequence": sequence,
        "worker_id": worker_id,
        "project_id": project_id,
        "run_id": effective_run_id,
        "job_id": job["job_id"],
        "request_path": f"data/runs/{effective_run_id}/agent-request.md",
        "session_action": (
            "program_managed"
            if program_managed
            else "reuse"
            if worker_binding
            else "create_and_register"
        ),
        "thread_id": (
            "isolated_per_project"
            if program_managed
            else worker_binding["thread_id"]
            if worker_binding
            else "待创建"
        ),
        "host_id": worker_binding["host_id"] if worker_binding else "local",
        "campaign_total": campaign["total_project_count"],
        "attempt_number": (
            int(refresh_target.get("retry_attempt", 1))
            if campaign.get("campaign_type") == "content_quality_refresh"
            else 1
        ),
        "retry_of_run_id": (
            refresh_target.get("retry_of_run_id")
            if campaign.get("campaign_type") == "content_quality_refresh"
            else None
        ),
    }
    campaign["assignments"].append(assignment)
    if not is_retry:
        campaign["dispatched_count"] += 1
    return assignment


def write_desktop_campaign_handoff(campaign: dict[str, Any]) -> None:
    active_assignments = [
        assignment
        for assignment in campaign["assignments"]
        if inspect_active_run(assignment["run_id"]) is not None
    ]
    manifest = {
        **campaign,
        "active_assignments": active_assignments,
        "remaining_dispatch_count": max(
            campaign["total_project_count"] - campaign["dispatched_count"], 0
        ),
    }
    DESKTOP_WORKERS_MANIFEST_PATH.parent.mkdir(parents=True, exist_ok=True)
    DESKTOP_WORKERS_MANIFEST_PATH.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    if campaign.get("execution_surface") == "chatgpt_desktop_session":
        DESKTOP_WORKERS_REQUEST_PATH.write_text(
            render_desktop_workers_request(
                run_id_prefix=campaign["run_id_prefix"],
                assignments=active_assignments or campaign["assignments"][-1:],
                campaign_type=campaign.get("campaign_type", "standard"),
            ),
            encoding="utf-8",
        )


def content_quality_refresh_inventory() -> list[str]:
    """Freeze current, source-aligned formal projects that need the new Prompt."""
    return [target["project_id"] for target in content_quality_refresh_campaign_targets()]


def content_refresh_execution_contract_manifest() -> dict[str, str]:
    """Return per-file hashes for every input that may change Worker results."""
    explicit_paths = {
        RESEARCH_RUN_PROMPT_PATH,
        REPOSITORY_ROOT / "prompts/project-insight.md",
        CONTENT_REFRESH_WORKER_PROMPT_PATH,
        REPOSITORY_ROOT / "config/quality/defaults.json",
        SCHEDULE_PATH,
        REPOSITORY_ROOT / "scripts/cid_insights.py",
        INSIGHT_REFRESH_SUPERVISOR_PATH,
    }
    discovered_paths = set((REPOSITORY_ROOT / "pipeline/src/cid_insights").rglob("*.py"))
    discovered_paths.update((REPOSITORY_ROOT / "config/taxonomy").rglob("*.json"))
    discovered_paths.update((REPOSITORY_ROOT / "packages/contracts/schema").glob("*.json"))
    manifest: dict[str, str] = {}
    for path in sorted(explicit_paths | discovered_paths):
        if not path.is_file():
            raise ControlPlaneError(f"Content refresh execution contract is missing: {path}")
        relative_path = path.relative_to(REPOSITORY_ROOT).as_posix()
        manifest[relative_path] = hashlib.sha256(path.read_bytes()).hexdigest()
    return manifest


def content_refresh_execution_contract_fingerprint(
    manifest: dict[str, str] | None = None,
) -> str:
    """Hash the stable per-file contract manifest."""
    manifest = manifest or content_refresh_execution_contract_manifest()
    digest = hashlib.sha256()
    for relative_path, file_sha256 in sorted(manifest.items()):
        digest.update(relative_path.encode("utf-8"))
        digest.update(b"\0")
        digest.update(file_sha256.encode())
        digest.update(b"\0")
    return digest.hexdigest()


def write_content_refresh_contract_drift(
    *,
    run_id_prefix: str,
    expected_manifest: dict[str, str],
    current_manifest: dict[str, str],
) -> Path:
    """Persist exact contract file changes so a stop is diagnosable."""
    changed_paths = sorted(
        path
        for path in set(expected_manifest) | set(current_manifest)
        if expected_manifest.get(path) != current_manifest.get(path)
    )
    payload = {
        "schema_version": "1.0",
        "campaign_id": run_id_prefix,
        "detected_at": _utc_timestamp(),
        "changed_files": [
            {
                "path": path,
                "expected_sha256": expected_manifest.get(path),
                "current_sha256": current_manifest.get(path),
            }
            for path in changed_paths
        ],
    }
    path = insight_refresh_contract_drift_path(run_id_prefix)
    atomic_write_text(path, json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
    return path


def repair_promoted_source_snapshot_corruption() -> int:
    """Recover hash-mismatched promoted snapshots from their immutable Run output."""
    analysis_root = REPOSITORY_ROOT / "data/analysis-artifacts"
    runs_root = REPOSITORY_ROOT / "data/runs"
    repaired: list[dict[str, str]] = []
    for manifest_path in sorted(analysis_root.glob("*/*/source-snapshots.json")):
        manifest = load_json_file(manifest_path) or {}
        snapshots = manifest.get("snapshots")
        if not isinstance(snapshots, list):
            continue
        analysis_directory = manifest_path.parent
        agent_run = load_json_file(analysis_directory / "agent-run.json") or {}
        job_id = agent_run.get("job_id")
        for snapshot in snapshots:
            if not isinstance(snapshot, dict):
                continue
            relative_path = snapshot.get("content_path")
            expected_hash = snapshot.get("content_sha256")
            expected_size = snapshot.get("byte_count")
            if not isinstance(relative_path, str) or not isinstance(expected_hash, str):
                continue
            destination = analysis_directory / relative_path
            if destination.is_file():
                content = destination.read_bytes()
                if (
                    len(content) == expected_size
                    and hashlib.sha256(content).hexdigest() == expected_hash
                ):
                    continue
            if not isinstance(job_id, str):
                raise ControlPlaneError(
                    f"Corrupt promoted snapshot has no recoverable Job identity: {destination}"
                )
            candidates = sorted(runs_root.glob(f"*/jobs/*/{job_id}/output/{relative_path}"))
            source = next(
                (
                    candidate
                    for candidate in candidates
                    if candidate.is_file()
                    and len(candidate.read_bytes()) == expected_size
                    and hashlib.sha256(candidate.read_bytes()).hexdigest() == expected_hash
                ),
                None,
            )
            if source is None:
                raise ControlPlaneError(
                    "Promoted source snapshot failed its frozen hash and no immutable Run output "
                    f"can restore it: {destination}"
                )
            content = source.read_bytes()
            atomic_write_bytes(destination, content)
            repaired.append(
                {
                    "analysis_directory": analysis_directory.relative_to(
                        REPOSITORY_ROOT
                    ).as_posix(),
                    "content_path": relative_path,
                    "source_path": source.relative_to(REPOSITORY_ROOT).as_posix(),
                    "content_sha256": expected_hash,
                }
            )
        if any(
            entry["analysis_directory"]
            == analysis_directory.relative_to(REPOSITORY_ROOT).as_posix()
            for entry in repaired
        ):
            load_analysis_bundle(analysis_directory)
    if repaired:
        recovery_path = REPOSITORY_ROOT / "data/owner/content-refresh-recovery.json"
        payload = {
            "schema_version": "1.0",
            "recovered_at": _utc_timestamp(),
            "reason": "promoted_source_snapshot_hash_mismatch",
            "files": repaired,
        }
        atomic_write_text(
            recovery_path,
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        )
    return len(repaired)


def content_quality_refresh_campaign_targets() -> list[dict[str, str]]:
    """Freeze refresh targets and stable prior paths with two corpus scans per campaign."""
    repair_promoted_source_snapshot_corruption()
    baseline_path = REPOSITORY_ROOT / "data/current/source-snapshot.json"
    if not baseline_path.is_file():
        raise ControlPlaneError("Content quality refresh requires the current source baseline.")
    baseline = ParsedSourceSnapshot.model_validate_json(baseline_path.read_text(encoding="utf-8"))
    records = representative_source_records(baseline)
    quality_policy = load_quality_policy(QUALITY_POLICY_PATH)
    analyses = load_latest_eligible_analysis_bundles(
        REPOSITORY_ROOT / "data/analysis-artifacts",
        quality_policy,
    )
    refresh_baselines = load_content_quality_refresh_baseline_directories(
        REPOSITORY_ROOT / "data/analysis-artifacts",
        quality_policy,
    )
    taxonomies: dict[str, Any] = {}
    missing: list[str] = []
    stale: list[str] = []
    missing_refresh_baseline: list[str] = []
    targets: list[dict[str, str]] = []
    for project_id, record in sorted(records.items()):
        bundle = analyses.get(project_id)
        if bundle is None:
            missing.append(project_id)
            continue
        expected_fingerprint = analysis_input_fingerprint(source_record_input(record))
        if bundle.run.source_fingerprint != expected_fingerprint:
            stale.append(project_id)
            continue
        current_contract_valid = False
        if bundle.run.prompt_version == PROJECT_INSIGHT_PROMPT_VERSION and bundle.job is not None:
            taxonomy = taxonomies.get(bundle.run.taxonomy_version)
            if taxonomy is None:
                taxonomy = load_taxonomy(
                    REPOSITORY_ROOT / "config/taxonomy" / f"{bundle.run.taxonomy_version}.json"
                )
                taxonomies[bundle.run.taxonomy_version] = taxonomy
            current_contract_valid = (
                review_analysis_bundle(
                    job=bundle.job,
                    bundle=bundle,
                    policy=quality_policy,
                    taxonomy=taxonomy,
                    enforce_current_refresh_contract=True,
                ).disposition
                is ReviewDisposition.APPROVED
            )
        if not current_contract_valid:
            refresh_baseline = refresh_baselines.get(project_id)
            if refresh_baseline is None:
                missing_refresh_baseline.append(project_id)
                continue
            baseline_bundle, baseline_directory = refresh_baseline
            if baseline_bundle.run.source_fingerprint != expected_fingerprint:
                stale.append(project_id)
                continue
            targets.append(
                {
                    "project_id": project_id,
                    "source_fingerprint": expected_fingerprint,
                    "refresh_baseline_analysis_id": baseline_bundle.analysis.analysis_id,
                    "refresh_baseline_directory": baseline_directory.relative_to(
                        REPOSITORY_ROOT
                    ).as_posix(),
                }
            )
    if missing or stale or missing_refresh_baseline:
        details = []
        if missing:
            details.append(f"missing={len(missing)}")
        if stale:
            details.append(f"stale={len(stale)}")
        if missing_refresh_baseline:
            details.append(f"missing_refresh_baseline={len(missing_refresh_baseline)}")
        raise ControlPlaneError(
            "Content refresh requires complete, source-aligned prior analyses; process normal "
            "incremental research first (" + ", ".join(details) + ")."
        )
    return targets


def _project_id_set_sha256(project_ids: set[str] | list[str]) -> str:
    normalized = "\n".join(sorted(project_ids))
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def sync_content_refresh_inventory_progress(
    targets: list[dict[str, str]],
    *,
    phase: str,
    status: str,
    campaign_id: str | None = None,
) -> dict[str, Any]:
    """Reconcile the durable global refresh cursor from authoritative current assets."""
    # Reading the previous marker before recomputing is intentional: every fresh
    # process resumes with its durable cursor, then verifies it against current
    # source/Analysis authority instead of trusting a session-local counter.
    previous = current_task_progress("content_quality_refresh", "global") or {}
    previous_checkpoint = previous.get("checkpoint", {})
    baseline_path = REPOSITORY_ROOT / "data/current/source-snapshot.json"
    baseline = ParsedSourceSnapshot.model_validate_json(baseline_path.read_text(encoding="utf-8"))
    project_ids = set(representative_source_records(baseline))
    remaining_ids = {target["project_id"] for target in targets}
    completed_ids = project_ids - remaining_ids
    pending_audit_ids = set(previous_checkpoint.get("pending_audit_project_ids", []))
    pending_audit_ids &= remaining_ids
    checkpoint = {
        "source_snapshot_sha256": hashlib.sha256(baseline_path.read_bytes()).hexdigest(),
        "execution_contract_sha256": content_refresh_execution_contract_fingerprint(),
        "total_project_count": len(project_ids),
        "completed_project_count": len(completed_ids),
        "completed_project_ids_sha256": _project_id_set_sha256(completed_ids),
        "completed_project_ids": sorted(completed_ids),
        "remaining_project_count": len(remaining_ids),
        "remaining_project_ids_sha256": _project_id_set_sha256(remaining_ids),
        "remaining_project_ids": sorted(remaining_ids),
        "pending_audit_project_count": len(pending_audit_ids),
        "pending_audit_project_ids": sorted(pending_audit_ids),
        "current_campaign_id": campaign_id or previous_checkpoint.get("current_campaign_id"),
        "reconciled_at": _utc_timestamp(),
        "resumed_from_marker_updated_at": previous.get("updated_at"),
    }
    return update_task_progress(
        task_type="content_quality_refresh",
        scope_id="global",
        phase=phase,
        status=status,
        checkpoint=checkpoint,
        message=(
            f"Global refresh cursor: {len(completed_ids)}/{len(project_ids)} complete; "
            f"{len(remaining_ids)} remaining."
        ),
    )


def record_content_refresh_campaign_status(
    campaign: dict[str, Any],
    *,
    phase: str,
    status: str,
    message: str | None = None,
) -> dict[str, Any]:
    campaign_id = campaign["run_id_prefix"]
    promoted_count = _campaign_promoted_count(campaign)
    live_campaign_id = active_content_refresh_campaign_id()

    def mutate(checkpoint: dict[str, Any]) -> dict[str, Any]:
        if live_campaign_id in {None, campaign_id}:
            checkpoint["current_campaign_id"] = campaign_id
            checkpoint["campaign_target_count"] = int(campaign.get("total_project_count", 0))
            checkpoint["campaign_dispatched_count"] = int(campaign.get("dispatched_count", 0))
            checkpoint["campaign_promoted_count"] = promoted_count
            checkpoint["campaign_semantic_audit_status"] = campaign.get(
                "semantic_audit_status", "not_required"
            )
            checkpoint["campaign_updated_at"] = _utc_timestamp()
        return checkpoint

    return update_task_progress(
        task_type="content_quality_refresh",
        scope_id="global",
        phase=phase,
        status=status,
        checkpoint_mutator=mutate,
        message=message,
    )


def _semantic_sample_rank(*, campaign_id: str, checkpoint: str, project_id: str) -> str:
    return hashlib.sha256(f"{campaign_id}\0{checkpoint}\0{project_id}".encode()).hexdigest()


def freeze_content_refresh_semantic_sample(
    campaign: dict[str, Any],
    *,
    checkpoint: str,
    window_start: int,
    window_end: int,
) -> dict[str, Any] | None:
    """Freeze a small cross-Worker sample without pausing promotion or refill."""
    samples = campaign.setdefault("semantic_review_samples", [])
    existing = next(
        (sample for sample in samples if sample.get("checkpoint") == checkpoint),
        None,
    )
    if existing is not None:
        return existing

    promotion_order = campaign.get("promotion_order", [])
    candidates = [
        entry
        for entry in promotion_order
        if window_start <= int(entry.get("position", 0)) <= window_end
    ]
    if not candidates:
        return None

    campaign_id = campaign["run_id_prefix"]

    def rank(entry: dict[str, Any]) -> str:
        return _semantic_sample_rank(
            campaign_id=campaign_id,
            checkpoint=checkpoint,
            project_id=entry["project_id"],
        )

    ranked = sorted(candidates, key=rank)
    selected: list[dict[str, Any]] = []
    selected_projects: set[str] = set()
    # Take one per Worker first so the bounded read is not accidentally dominated
    # by one fast slot, then fill the remaining positions by the frozen hash rank.
    for worker_id in sorted({entry["worker_id"] for entry in ranked}):
        worker_entry = next(entry for entry in ranked if entry["worker_id"] == worker_id)
        selected.append(worker_entry)
        selected_projects.add(worker_entry["project_id"])
        if len(selected) >= INSIGHT_REFRESH_SEMANTIC_SAMPLE_SIZE:
            break
    for entry in ranked:
        if len(selected) >= INSIGHT_REFRESH_SEMANTIC_SAMPLE_SIZE:
            break
        if entry["project_id"] not in selected_projects:
            selected.append(entry)
            selected_projects.add(entry["project_id"])

    sample = {
        "sample_id": f"{campaign_id}:{checkpoint}",
        "checkpoint": checkpoint,
        "window_start": window_start,
        "window_end": window_end,
        "selection": "stable_hash_cross_worker",
        "sample_size": len(selected),
        "status": "pending",
        "created_at": _utc_timestamp(),
        "items": [
            {
                "project_id": entry["project_id"],
                "worker_id": entry["worker_id"],
                "run_id": entry["run_id"],
                "job_id": entry["job_id"],
                "run_directory": f"data/runs/{entry['run_id']}",
            }
            for entry in selected
        ],
    }
    samples.append(sample)
    campaign["semantic_review_mode"] = "sampled_parallel"
    campaign["semantic_audit_status"] = "sample_pending"
    save_desktop_campaign(campaign)
    return sample


def record_content_refresh_project_promotion(
    campaign: dict[str, Any], project_id: str
) -> dict[str, Any]:
    audit_pending = (
        bool(campaign.get("semantic_audit_required"))
        and campaign.get("semantic_audit_status") != "passed"
    )

    def mutate(checkpoint: dict[str, Any]) -> dict[str, Any]:
        remaining = set(checkpoint.get("remaining_project_ids", []))
        completed = set(checkpoint.get("completed_project_ids", []))
        pending = set(checkpoint.get("pending_audit_project_ids", []))
        if audit_pending:
            pending.add(project_id)
        else:
            remaining.discard(project_id)
            completed.add(project_id)
            pending.discard(project_id)
        total = int(checkpoint.get("total_project_count", len(remaining)))
        checkpoint.update(
            {
                "remaining_project_count": len(remaining),
                "remaining_project_ids_sha256": _project_id_set_sha256(remaining),
                "remaining_project_ids": sorted(remaining),
                "completed_project_count": max(total - len(remaining), 0),
                "completed_project_ids_sha256": _project_id_set_sha256(completed),
                "completed_project_ids": sorted(completed),
                "pending_audit_project_count": len(pending),
                "pending_audit_project_ids": sorted(pending),
                "current_campaign_id": campaign["run_id_prefix"],
                "campaign_promoted_count": _campaign_promoted_count(campaign),
                "campaign_updated_at": _utc_timestamp(),
            }
        )
        return checkpoint

    progress = update_task_progress(
        task_type="content_quality_refresh",
        scope_id="global",
        phase="project_promotion",
        status="running",
        checkpoint_mutator=mutate,
        message=f"Recorded promoted project {project_id} in the durable refresh cursor.",
    )
    promotion_order = campaign.setdefault("promotion_order", [])
    campaign["retry_queue"] = [
        item for item in campaign.get("retry_queue", []) if item.get("project_id") != project_id
    ]
    campaign["exhausted_project_failures"] = [
        item
        for item in campaign.get("exhausted_project_failures", [])
        if item.get("project_id") != project_id
    ]
    if not any(entry.get("project_id") == project_id for entry in promotion_order):
        assignment = next(
            item
            for item in reversed(campaign.get("assignments", []))
            if item.get("project_id") == project_id
        )
        promotion_order.append(
            {
                "position": len(promotion_order) + 1,
                "project_id": project_id,
                "worker_id": assignment["worker_id"],
                "run_id": assignment["run_id"],
                "job_id": assignment["job_id"],
                "promoted_at": _utc_timestamp(),
            }
        )
    save_desktop_campaign(campaign)
    return progress


def isolate_content_refresh_assignment(
    campaign: dict[str, Any], assignment: dict[str, Any], *, reason: str
) -> bool:
    """Release one failed Run and enqueue a bounded retry without stalling its slot."""
    run_directory = REPOSITORY_ROOT / "data/runs" / assignment["run_id"]
    if _refresh_assignment_status(assignment) == "promoted":
        return False
    marker_path = run_directory / CAMPAIGN_SUPERSESSION_FILENAME
    if marker_path.is_file():
        return any(
            item.get("retry_of_run_id") == assignment["run_id"]
            for item in campaign.get("retry_queue", [])
        )
    attempt_number = int(assignment.get("attempt_number", 1))
    isolated_at = _utc_timestamp()
    marker = {
        "schema_version": "1.0",
        "campaign_id": campaign["run_id_prefix"],
        "run_id": assignment["run_id"],
        "project_id": assignment["project_id"],
        "reason": "isolated_worker_attempt",
        "detail": reason,
        "superseded_at": isolated_at,
    }
    atomic_write_text(marker_path, json.dumps(marker, ensure_ascii=False, indent=2) + "\n")
    assignment["isolated_at"] = isolated_at
    assignment["isolation_reason"] = reason

    retry_scheduled = attempt_number < INSIGHT_REFRESH_PROJECT_MAX_ATTEMPTS
    if retry_scheduled:
        target = next(
            item
            for item in campaign.get("refresh_targets", [])
            if item.get("project_id") == assignment["project_id"]
        )
        retry_queue = campaign.setdefault("retry_queue", [])
        retry_queue.append(
            {
                **target,
                "retry_attempt": attempt_number + 1,
                "retry_of_run_id": assignment["run_id"],
            }
        )
        assignment["isolated_status"] = "retry_queued"
    else:
        assignment["isolated_status"] = "retry_exhausted"
        campaign.setdefault("exhausted_project_failures", []).append(
            {
                "project_id": assignment["project_id"],
                "run_id": assignment["run_id"],
                "attempt_count": attempt_number,
                "reason": reason,
                "recorded_at": isolated_at,
            }
        )
    save_desktop_campaign(campaign)
    return retry_scheduled


def record_content_refresh_semantic_audit_checkpoint(
    campaign: dict[str, Any], *, passed: bool
) -> dict[str, Any]:
    project_ids = {assignment["project_id"] for assignment in campaign.get("assignments", [])}

    def mutate(checkpoint: dict[str, Any]) -> dict[str, Any]:
        remaining = set(checkpoint.get("remaining_project_ids", []))
        completed = set(checkpoint.get("completed_project_ids", []))
        pending = set(checkpoint.get("pending_audit_project_ids", []))
        pending -= project_ids
        if passed:
            remaining -= project_ids
            completed |= project_ids
        total = int(checkpoint.get("total_project_count", len(remaining) + len(completed)))
        checkpoint.update(
            {
                "remaining_project_count": len(remaining),
                "remaining_project_ids_sha256": _project_id_set_sha256(remaining),
                "remaining_project_ids": sorted(remaining),
                "completed_project_count": max(total - len(remaining), 0),
                "completed_project_ids_sha256": _project_id_set_sha256(completed),
                "completed_project_ids": sorted(completed),
                "pending_audit_project_count": len(pending),
                "pending_audit_project_ids": sorted(pending),
                "current_campaign_id": campaign["run_id_prefix"],
                "campaign_semantic_audit_status": "passed" if passed else "failed",
                "campaign_updated_at": _utc_timestamp(),
            }
        )
        return checkpoint

    return update_task_progress(
        task_type="content_quality_refresh",
        scope_id="global",
        phase="semantic_audit",
        status="running" if passed else "attention",
        checkpoint_mutator=mutate,
        message=(
            "Pilot semantic audit passed; candidate projects advanced in the global cursor."
            if passed
            else "Pilot semantic audit failed; candidates remain in the global remaining set."
        ),
    )


def phase_content_quality_refresh(
    *,
    run_id: str,
    project_id: str,
    refresh_baseline_directory: Path | None = None,
    execution_surface: str = "chatgpt_desktop_session",
) -> str | None:
    effective_run_id = run_id if run_id.startswith("analysis-") else f"analysis-{run_id}"
    command_arguments = [
        "prepare-content-quality-refresh",
        "--run-id",
        effective_run_id,
        "--project-id",
        project_id,
        "--triggered-via",
        "owner_control",
    ]
    if refresh_baseline_directory is not None:
        command_arguments.extend(["--refresh-baseline-directory", str(refresh_baseline_directory)])
    run_pipeline(*command_arguments)
    summary_path = REPOSITORY_ROOT / "data/runs" / effective_run_id / "manual-review-summary.json"
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    if summary["analysis_job_count"] == 0:
        complete_empty_analysis_run(effective_run_id)
        return None
    phase_research(effective_run_id, 1, False)
    if execution_surface == "codex_cli":
        research_handoff_path(effective_run_id).write_text(
            render_research_handoff(
                run_id=effective_run_id,
                research_limit=1,
                execution_surface="codex_cli",
            ),
            encoding="utf-8",
        )
    return effective_run_id


def phase_desktop_worker_next(*, run_id: str, worker_id: str, selection_strategy: str) -> None:
    """Refill one idle Worker without waiting for the rest of the campaign."""
    run_id_prefix = run_id.removeprefix("backfill-")
    with desktop_campaign_claim_lock(run_id_prefix):
        refill_desktop_worker(
            run_id_prefix=run_id_prefix,
            worker_id=worker_id,
            selection_strategy=selection_strategy,
        )


def phase_desktop_worker_advance(*, run_id: str, worker_id: str, selection_strategy: str) -> None:
    """Finalize one Worker's current Run and immediately refill that Worker."""
    run_id_prefix = run_id.removeprefix("backfill-")
    # Promotion changes the project-selection set. Keep promotion and refill in one
    # campaign transaction so another coordinator process cannot claim the same
    # project from a stale pre-promotion view.
    with desktop_campaign_claim_lock(run_id_prefix):
        campaign = load_desktop_campaign(run_id_prefix)
        worker_assignments = [
            assignment
            for assignment in campaign["assignments"]
            if assignment["worker_id"] == worker_id
        ]
        if not worker_assignments:
            raise ControlPlaneError(
                f"Worker {worker_id!r} has no assignment in campaign {run_id_prefix!r}."
            )
        current_assignment = worker_assignments[-1]
        phase_finalize(current_assignment["run_id"])
        if campaign.get("campaign_type") == "content_quality_refresh":
            assignment_status = _refresh_assignment_status(current_assignment)
            if assignment_status != "promoted":
                active_run = inspect_active_run(current_assignment["run_id"])
                action = (
                    active_run.get("recommended_action") if active_run is not None else "unknown"
                )
                raise ControlPlaneError(
                    f"Finalize did not promote {current_assignment['run_id']}; "
                    f"assignment status is {assignment_status!r} and run action is {action!r}."
                )
            record_content_refresh_project_promotion(
                campaign,
                current_assignment["project_id"],
            )
        refill_desktop_worker(
            run_id_prefix=run_id_prefix,
            worker_id=worker_id,
            selection_strategy=selection_strategy,
        )


def insight_refresh_supervisor_state_path(run_id_prefix: str) -> Path:
    return INSIGHT_REFRESH_SUPERVISOR_DIRECTORY / f"{run_id_prefix}.json"


def insight_refresh_supervisor_log_path(run_id_prefix: str) -> Path:
    return INSIGHT_REFRESH_SUPERVISOR_DIRECTORY / f"{run_id_prefix}.log"


def insight_refresh_supervisor_stop_path(run_id_prefix: str) -> Path:
    return INSIGHT_REFRESH_SUPERVISOR_DIRECTORY / f"{run_id_prefix}.stop"


def insight_refresh_contract_drift_path(run_id_prefix: str) -> Path:
    return INSIGHT_REFRESH_SUPERVISOR_DIRECTORY / f"{run_id_prefix}.contract-drift.json"


def save_insight_refresh_supervisor_state(
    run_id_prefix: str,
    *,
    status: str,
    worker_states: dict[str, dict[str, Any]] | None = None,
    message: str | None = None,
    pid: int | None = None,
) -> None:
    """Persist a compact heartbeat for Main Session supervision and recovery."""
    path = insight_refresh_supervisor_state_path(run_id_prefix)
    existing = load_json_file(path) or {}
    payload = {
        "schema_version": "1.0",
        "campaign_id": run_id_prefix,
        "status": status,
        "pid": pid if pid is not None else existing.get("pid"),
        "model": PROJECT_INSIGHT_MODEL_POLICY.model,
        "reasoning_effort": PROJECT_INSIGHT_MODEL_POLICY.reasoning_effort,
        "service_tier": PROJECT_INSIGHT_MODEL_POLICY.service_tier,
        "prompt_version": PROJECT_INSIGHT_PROMPT_VERSION,
        "updated_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "message": message,
        "workers": worker_states if worker_states is not None else existing.get("workers", {}),
    }
    atomic_write_text(path, json.dumps(payload, ensure_ascii=False, indent=2) + "\n")


def process_is_running(pid: int | None) -> bool:
    if not isinstance(pid, int) or pid <= 0:
        return False
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes

        process_query_limited_information = 0x1000
        still_active = 259
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        kernel32.OpenProcess.restype = wintypes.HANDLE
        kernel32.GetExitCodeProcess.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
        kernel32.GetExitCodeProcess.restype = wintypes.BOOL
        kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
        kernel32.CloseHandle.restype = wintypes.BOOL
        handle = kernel32.OpenProcess(process_query_limited_information, False, pid)
        if not handle:
            return False
        try:
            exit_code = wintypes.DWORD()
            if not kernel32.GetExitCodeProcess(handle, ctypes.byref(exit_code)):
                return False
            return exit_code.value == still_active
        finally:
            kernel32.CloseHandle(handle)
    try:
        os.kill(pid, 0)
    except (OSError, SystemError):
        return False
    return True


def save_managed_process_metadata(path: Path, **values: Any) -> dict[str, Any]:
    """Atomically persist ownership for a program-managed child process."""
    existing = load_json_file(path) or {}
    payload = {
        **existing,
        **values,
        "schema_version": "1.0",
        "updated_at": _utc_timestamp(),
    }
    atomic_write_text(path, json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
    return payload


def attach_process_to_parent_lifetime_job(process: subprocess.Popen[Any]) -> int | None:
    """On Windows, make the OS terminate a Worker tree when its supervisor exits."""
    if os.name != "nt":
        return None
    import ctypes
    from ctypes import wintypes

    class IoCounters(ctypes.Structure):
        _fields_ = [
            ("ReadOperationCount", ctypes.c_ulonglong),
            ("WriteOperationCount", ctypes.c_ulonglong),
            ("OtherOperationCount", ctypes.c_ulonglong),
            ("ReadTransferCount", ctypes.c_ulonglong),
            ("WriteTransferCount", ctypes.c_ulonglong),
            ("OtherTransferCount", ctypes.c_ulonglong),
        ]

    class BasicLimitInformation(ctypes.Structure):
        _fields_ = [
            ("PerProcessUserTimeLimit", ctypes.c_longlong),
            ("PerJobUserTimeLimit", ctypes.c_longlong),
            ("LimitFlags", wintypes.DWORD),
            ("MinimumWorkingSetSize", ctypes.c_size_t),
            ("MaximumWorkingSetSize", ctypes.c_size_t),
            ("ActiveProcessLimit", wintypes.DWORD),
            ("Affinity", ctypes.c_size_t),
            ("PriorityClass", wintypes.DWORD),
            ("SchedulingClass", wintypes.DWORD),
        ]

    class ExtendedLimitInformation(ctypes.Structure):
        _fields_ = [
            ("BasicLimitInformation", BasicLimitInformation),
            ("IoInfo", IoCounters),
            ("ProcessMemoryLimit", ctypes.c_size_t),
            ("JobMemoryLimit", ctypes.c_size_t),
            ("PeakProcessMemoryUsed", ctypes.c_size_t),
            ("PeakJobMemoryUsed", ctypes.c_size_t),
        ]

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
    kernel32.CreateJobObjectW.restype = wintypes.HANDLE
    kernel32.SetInformationJobObject.argtypes = [
        wintypes.HANDLE,
        ctypes.c_int,
        ctypes.c_void_p,
        wintypes.DWORD,
    ]
    kernel32.SetInformationJobObject.restype = wintypes.BOOL
    kernel32.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
    kernel32.AssignProcessToJobObject.restype = wintypes.BOOL
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel32.CloseHandle.restype = wintypes.BOOL
    job_handle = kernel32.CreateJobObjectW(None, None)
    if not job_handle:
        return None
    job_object_extended_limit_information = 9
    job_object_limit_kill_on_job_close = 0x00002000
    information = ExtendedLimitInformation()
    information.BasicLimitInformation.LimitFlags = job_object_limit_kill_on_job_close
    configured = kernel32.SetInformationJobObject(
        job_handle,
        job_object_extended_limit_information,
        ctypes.byref(information),
        ctypes.sizeof(information),
    )
    assigned = configured and kernel32.AssignProcessToJobObject(
        job_handle,
        wintypes.HANDLE(process._handle),  # noqa: SLF001 - required Win32 process handle
    )
    if not assigned:
        kernel32.CloseHandle(job_handle)
        return None
    return int(job_handle)


def close_windows_handle(handle: int | None) -> None:
    if handle is None or os.name != "nt":
        return
    import ctypes
    from ctypes import wintypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel32.CloseHandle.restype = wintypes.BOOL
    kernel32.CloseHandle(wintypes.HANDLE(handle))


def terminate_process_tree(pid: int) -> None:
    """Terminate one already-identified program-owned process tree."""
    if not process_is_running(pid):
        return
    if os.name == "nt":
        subprocess.run(
            ["taskkill", "/PID", str(pid), "/T", "/F"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
            timeout=30,
        )
        return
    with suppress(ProcessLookupError, PermissionError):
        os.killpg(pid, 15)
    deadline = time.monotonic() + 5
    while process_is_running(pid) and time.monotonic() < deadline:
        time.sleep(0.05)
    if process_is_running(pid):
        with suppress(ProcessLookupError, PermissionError):
            os.killpg(pid, 9)


def process_command_line(pid: int) -> str | None:
    """Read a process command line for PID-reuse-safe orphan cleanup."""
    if os.name == "nt":
        command = (
            f"$p=Get-CimInstance Win32_Process -Filter 'ProcessId = {pid}'; "
            "if ($null -ne $p) { $p.CommandLine }"
        )
        try:
            completed = subprocess.run(
                [
                    "powershell.exe",
                    "-NoLogo",
                    "-NoProfile",
                    "-NonInteractive",
                    "-Command",
                    command,
                ],
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
                check=False,
                timeout=10,
            )
        except (OSError, subprocess.TimeoutExpired):
            return None
        value = completed.stdout.strip()
        return value or None
    proc_path = Path("/proc") / str(pid) / "cmdline"
    if proc_path.is_file():
        with suppress(OSError):
            return proc_path.read_bytes().replace(b"\0", b" ").decode(errors="replace")
    try:
        completed = subprocess.run(
            ["ps", "-p", str(pid), "-o", "command="],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            check=False,
            timeout=10,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    value = completed.stdout.strip()
    return value or None


def managed_process_identity_matches(metadata: dict[str, Any]) -> bool:
    pid = metadata.get("pid")
    if not isinstance(pid, int) or not process_is_running(pid):
        return False
    command_line = process_command_line(pid)
    if not command_line:
        return False
    expected_fragments = metadata.get("expected_command_fragments", [])
    if not isinstance(expected_fragments, list) or not expected_fragments:
        return False
    normalized = command_line.casefold()
    return all(
        isinstance(fragment, str) and fragment.casefold() in normalized
        for fragment in expected_fragments
    )


def reap_orphaned_managed_processes(*, campaign_id: str | None = None) -> list[int]:
    """Reap verified Worker trees whose recorded owning supervisor is gone."""
    reaped: list[int] = []
    affected_campaigns: set[str] = set()
    runs_root = REPOSITORY_ROOT / "data/runs"
    if not runs_root.is_dir():
        return reaped
    for metadata_path in sorted(runs_root.glob("*/codex-process.json")):
        metadata = load_json_file(metadata_path) or {}
        if metadata.get("status") != "running":
            continue
        recorded_campaign = metadata.get("campaign_id")
        if campaign_id is not None and recorded_campaign != campaign_id:
            continue
        owner_pid = metadata.get("owner_pid")
        if process_is_running(owner_pid):
            continue
        pid = metadata.get("pid")
        if not isinstance(pid, int) or not process_is_running(pid):
            save_managed_process_metadata(
                metadata_path,
                status="exited_unobserved",
                finished_at=_utc_timestamp(),
                cleanup_reason="owning supervisor ended and Worker PID is absent",
            )
        elif managed_process_identity_matches(metadata):
            terminate_process_tree(pid)
            save_managed_process_metadata(
                metadata_path,
                status="reaped",
                finished_at=_utc_timestamp(),
                cleanup_reason="owning supervisor ended before Worker cleanup",
            )
            reaped.append(pid)
        else:
            save_managed_process_metadata(
                metadata_path,
                status="attention",
                cleanup_reason=(
                    "Worker PID still exists but its command line no longer matches the "
                    "recorded Codex Run; process was not terminated"
                ),
            )
        if isinstance(recorded_campaign, str):
            affected_campaigns.add(recorded_campaign)
    for affected_campaign in affected_campaigns:
        state_path = insight_refresh_supervisor_state_path(affected_campaign)
        state = load_json_file(state_path) or {}
        if state.get("status") in {"launching", "running", "stopping"} and not process_is_running(
            state.get("pid")
        ):
            save_insight_refresh_supervisor_state(
                affected_campaign,
                status="attention",
                pid=state.get("pid"),
                message=(
                    "Supervisor ended before its terminal heartbeat; program startup "
                    f"reconciled managed Workers and reaped {len(reaped)} verified orphan(s)."
                ),
            )
    return reaped


def refreeze_unstarted_content_refresh_contract(campaign: dict[str, Any]) -> None:
    """Refresh a failed-to-launch campaign only when no LLM Attempt has started."""
    expected = campaign.get("execution_contract_sha256")
    current_manifest = content_refresh_execution_contract_manifest()
    current = content_refresh_execution_contract_fingerprint(current_manifest)
    if expected == current:
        return
    for assignment in campaign.get("assignments", []):
        pending_root = REPOSITORY_ROOT / "data/runs" / assignment["run_id"] / "jobs/pending"
        if any(pending_root.glob("*/research-attempts.json")):
            raise ControlPlaneError(
                "Execution contract changed after at least one research Attempt started; "
                "the Campaign cannot be refrozen. Start a new Pilot."
            )
    campaign["execution_contract_sha256"] = current
    campaign["execution_contract_manifest"] = current_manifest
    campaign["prompt_version"] = PROJECT_INSIGHT_PROMPT_VERSION
    save_desktop_campaign(campaign)


def launch_insight_refresh_supervisor(run_id: str) -> None:
    """Launch the durable program-managed Worker pool and return immediately."""
    run_id_prefix = run_id.removeprefix("backfill-")
    campaign = load_desktop_campaign(run_id_prefix)
    if campaign.get("execution_surface") != "codex_cli":
        raise ControlPlaneError(
            "Only a program-managed codex_cli refresh campaign can use the supervisor."
        )
    reap_orphaned_managed_processes(campaign_id=run_id_prefix)
    refreeze_unstarted_content_refresh_contract(campaign)
    state_path = insight_refresh_supervisor_state_path(run_id_prefix)
    current_state = load_json_file(state_path) or {}
    if current_state.get("status") in {"launching", "running", "stopping"} and process_is_running(
        current_state.get("pid")
    ):
        raise ControlPlaneError(
            f"Insight refresh supervisor is already running with PID {current_state.get('pid')}."
        )
    stop_path = insight_refresh_supervisor_stop_path(run_id_prefix)
    if stop_path.exists():
        stop_path.unlink()
    log_path = insight_refresh_supervisor_log_path(run_id_prefix)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    save_insight_refresh_supervisor_state(
        run_id_prefix,
        status="launching",
        message=(
            f"Starting {campaign.get('worker_count', 0)}-slot automatic Codex Worker supervisor."
        ),
    )
    command = [sys.executable, str(INSIGHT_REFRESH_SUPERVISOR_PATH), "--run-id", run_id_prefix]
    popen_options: dict[str, Any] = {
        "cwd": REPOSITORY_ROOT,
        "stdin": subprocess.DEVNULL,
    }
    if os.name == "nt":
        popen_options["creationflags"] = (
            subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW
        )
    else:
        popen_options["start_new_session"] = True
    with log_path.open("a", encoding="utf-8") as log_file:
        process = subprocess.Popen(
            command,
            stdout=log_file,
            stderr=subprocess.STDOUT,
            **popen_options,
        )
    save_insight_refresh_supervisor_state(
        run_id_prefix,
        status="launching",
        pid=process.pid,
        message="Supervisor process launched; waiting for its first heartbeat.",
    )
    print(f"Automatic Insight refresh supervisor PID: {process.pid}")
    print(f"Supervisor state: {state_path.resolve()}")
    print(f"Supervisor log: {log_path.resolve()}")


def request_insight_refresh_supervisor_stop(run_id: str) -> None:
    """Ask the supervisor to finish active items without dispatching replacements."""
    run_id_prefix = run_id.removeprefix("backfill-")
    stop_path = insight_refresh_supervisor_stop_path(run_id_prefix)
    stop_path.parent.mkdir(parents=True, exist_ok=True)
    stop_path.write_text(
        datetime.now(timezone.utc).isoformat().replace("+00:00", "Z") + "\n",
        encoding="utf-8",
    )
    save_insight_refresh_supervisor_state(
        run_id_prefix,
        status="stopping",
        message="Stop requested; active project runs will finish without refill.",
    )
    campaign = load_desktop_campaign(run_id_prefix)
    record_content_refresh_campaign_status(
        campaign,
        phase="stop_requested",
        status="stopping",
        message="Graceful stop requested; durable assignments remain resumable.",
    )
    print(f"Graceful stop requested: {stop_path.resolve()}")


def supersede_stopped_insight_refresh_campaign(run_id: str) -> None:
    """Release unfinished project reservations after a stopped execution contract is replaced."""
    run_id_prefix = run_id.removeprefix("backfill-")
    campaign = load_desktop_campaign(run_id_prefix)
    if campaign.get("campaign_type") != "content_quality_refresh":
        raise ControlPlaneError("Only a content quality refresh Campaign can be superseded.")
    reap_orphaned_managed_processes(campaign_id=run_id_prefix)
    supervisor_state = load_json_file(insight_refresh_supervisor_state_path(run_id_prefix)) or {}
    supervisor_status = supervisor_state.get("status")
    supervisor_pid = supervisor_state.get("pid")
    if supervisor_status in {"launching", "running", "stopping"} and process_is_running(
        supervisor_pid
    ):
        raise ControlPlaneError(
            "Stop the Insight refresh supervisor and wait for it to exit before superseding."
        )
    if supervisor_status in {"launching", "running", "stopping"}:
        # The supervisor can disappear before persisting its terminal heartbeat (for
        # example after a desktop session restart or host shutdown).  A dead recorded
        # PID is authoritative evidence that this exact supervisor can no longer refill
        # slots.  Persist that interruption instead of requiring an operator to forge a
        # terminal JSON state by hand.
        supervisor_status = "attention"
        save_insight_refresh_supervisor_state(
            run_id_prefix,
            status=supervisor_status,
            message=(
                "Supervisor process ended before its terminal heartbeat; unfinished "
                "reservations may now be superseded after external worker-process "
                "inspection."
            ),
            pid=supervisor_pid,
        )
    if supervisor_state and supervisor_status not in {
        "stopped",
        "attention",
        "failed",
        "complete",
    }:
        raise ControlPlaneError(
            "Campaign supersession requires a terminal supervisor state; "
            f"current status is {supervisor_status!r}."
        )

    superseded_at = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    marked_count = 0
    orphan_count = 0
    skipped_completed_count = 0
    assignments_by_run_id = {
        assignment["run_id"]: assignment for assignment in campaign.get("assignments", [])
    }
    run_directories = {
        REPOSITORY_ROOT / "data/runs" / assignment_run_id
        for assignment_run_id in assignments_by_run_id
    }
    run_directories.update(
        (REPOSITORY_ROOT / "data/runs").glob(f"analysis-{run_id_prefix}-worker-*-item-*")
    )
    for run_directory in sorted(run_directories):
        assignment_run_id = run_directory.name
        state = load_json_file(run_directory / "run-state.json") or {}
        if state.get("phase") == "completed":
            skipped_completed_count += 1
            continue
        assignment = assignments_by_run_id.get(assignment_run_id)
        project_id = assignment.get("project_id") if assignment is not None else None
        if project_id is None:
            job_paths = sorted(run_directory.glob("jobs/*/*/analysis-job.json"))
            if not job_paths:
                continue
            job = load_json_file(job_paths[0])
            project_id = job.get("project_id") if isinstance(job, dict) else None
            if not isinstance(project_id, str):
                raise ControlPlaneError(
                    f"Cannot identify the project reserved by orphan Run {assignment_run_id}."
                )
            orphan_count += 1
        marker_path = run_directory / CAMPAIGN_SUPERSESSION_FILENAME
        payload = {
            "schema_version": "1.0",
            "campaign_id": run_id_prefix,
            "run_id": assignment_run_id,
            "project_id": project_id,
            "reason": "execution_contract_superseded",
            "superseded_at": superseded_at,
        }
        atomic_write_text(marker_path, json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
        marked_count += 1

    restored_prior_count = restore_superseded_pilot_prior_baselines(campaign, run_directories)
    campaign["superseded_at"] = superseded_at
    campaign["supersession_reason"] = "execution_contract_superseded"
    if "pilot" in run_id_prefix.casefold():
        # A Pilot candidate never becomes current merely because its immutable Run
        # completed.  Supersession preserves the output for audit while keeping it
        # behind the semantic gate unless that Pilot explicitly passed.
        campaign["semantic_audit_required"] = True
    save_desktop_campaign(campaign)
    record_content_refresh_campaign_status(
        campaign,
        phase="supersede",
        status="superseded",
        message=(
            f"Superseded Campaign; released {marked_count} unfinished reservations and "
            f"preserved {skipped_completed_count} completed Runs; restored "
            f"{restored_prior_count} frozen Pilot baselines."
        ),
    )
    print(
        f"Superseded Campaign {run_id_prefix}: released {marked_count} unfinished "
        f"reservations ({orphan_count} orphan Runs); preserved "
        f"{skipped_completed_count} completed Runs; restored "
        f"{restored_prior_count} frozen Pilot baselines."
    )


def restore_superseded_pilot_prior_baselines(
    campaign: dict[str, Any], run_directories: set[Path]
) -> int:
    """Restore a failed Pilot's verified frozen priors after Finalize pruned them."""
    campaign_id = str(campaign.get("run_id_prefix", ""))
    if "pilot" not in campaign_id.casefold() or campaign.get("semantic_audit_status") == "passed":
        return 0

    restored = 0
    analysis_root = REPOSITORY_ROOT / "data/analysis-artifacts"
    for run_directory in sorted(run_directories):
        for job_path in sorted(run_directory.glob("jobs/completed/*/analysis-job.json")):
            job = load_json_file(job_path) or {}
            prior = job.get("prior_analysis") or {}
            project_id = job.get("project_id")
            analysis_id = prior.get("analysis_id")
            expected_sha256 = prior.get("bundle_sha256")
            input_directory = prior.get("input_directory", "input/prior-analysis")
            if not all(
                isinstance(value, str) and value
                for value in (project_id, analysis_id, expected_sha256, input_directory)
            ):
                continue
            prior_directory = job_path.parent / input_directory
            if not prior_directory.is_dir():
                raise ControlPlaneError(
                    f"Superseded Pilot is missing its frozen prior bundle: {prior_directory}"
                )
            prior_bundle = load_analysis_bundle(prior_directory)
            actual_sha256 = analysis_bundle_sha256(prior_directory)
            if (
                prior_bundle.analysis.project_id != project_id
                or prior_bundle.analysis.analysis_id != analysis_id
                or prior_bundle.run.source_fingerprint != job.get("source_fingerprint")
                or actual_sha256 != expected_sha256
            ):
                raise ControlPlaneError(
                    f"Superseded Pilot prior bundle failed identity or hash verification: "
                    f"{prior_directory}"
                )
            destination = analysis_root / project_id / analysis_id
            current = destination.parent / "current"
            if current.is_dir() and analysis_bundle_sha256(current) == expected_sha256:
                continue
            if destination.exists():
                if analysis_bundle_sha256(destination) != expected_sha256:
                    raise ControlPlaneError(
                        f"Existing restored Pilot baseline has a different hash: {destination}"
                    )
                continue
            destination.parent.mkdir(parents=True, exist_ok=True)
            temporary_destination = destination.with_name(destination.name + ".restore-tmp")
            if temporary_destination.exists():
                raise ControlPlaneError(
                    f"Pilot baseline restore staging path already exists: {temporary_destination}"
                )
            shutil.copytree(prior_directory, temporary_destination)
            temporary_destination.replace(destination)
            restored += 1
    return restored


def record_insight_refresh_semantic_audit(*, run_id: str, outcome: str, note: str | None) -> None:
    """Record a Main Agent semantic decision without pretending to compute it."""
    if outcome not in {"success", "failed"}:
        raise ControlPlaneError("InsightRefreshAudit outcome must be success or failed.")
    run_id_prefix = run_id.removeprefix("backfill-")
    campaign = load_desktop_campaign(run_id_prefix)
    if campaign.get("semantic_review_mode") == "sampled_parallel":
        pending_samples = [
            sample
            for sample in campaign.get("semantic_review_samples", [])
            if sample.get("status") == "pending"
        ]
        if not pending_samples:
            raise ControlPlaneError(
                "This sampled Campaign has no pending frozen semantic sample to record."
            )
        sample = pending_samples[0]
        sample["status"] = "passed" if outcome == "success" else "failed"
        sample["audited_at"] = _utc_timestamp()
        sample["audit_note"] = note or ""
        remaining_pending = any(
            item.get("status") == "pending" for item in campaign.get("semantic_review_samples", [])
        )
        any_failed = any(
            item.get("status") == "failed" for item in campaign.get("semantic_review_samples", [])
        )
        campaign["semantic_audit_status"] = (
            "sample_failed"
            if any_failed
            else "sample_pending"
            if remaining_pending
            else "samples_passed"
        )
        blocking_pilot = bool(campaign.get("semantic_audit_required"))
        if blocking_pilot and not remaining_pending:
            campaign["semantic_audit_status"] = "failed" if any_failed else "passed"
            campaign["semantic_audited_at"] = _utc_timestamp()
            campaign["semantic_audit_note"] = note or ""
        save_desktop_campaign(campaign)
        if blocking_pilot and not remaining_pending:
            record_content_refresh_semantic_audit_checkpoint(
                campaign,
                passed=not any_failed,
            )
        checkpoint = str(sample.get("checkpoint", "sample"))
        phase_insight_refresh_progress(
            run_id=run_id_prefix,
            completed_step=f"SampleSemanticAudit{checkpoint}",
            outcome=outcome,
            progress_note=note,
        )
        print(
            f"Recorded sampled semantic audit for {run_id_prefix} at {checkpoint}: "
            f"{sample['status']}. Worker promotion and refill were not blocked."
        )
        return
    if not campaign.get("semantic_audit_required", "pilot" in run_id_prefix):
        raise ControlPlaneError("This Campaign is not configured as a semantic-audit Pilot.")
    if outcome == "success":
        supervisor = load_json_file(insight_refresh_supervisor_state_path(run_id_prefix)) or {}
        promoted_count = _campaign_promoted_count(campaign)
        if supervisor.get("status") != "complete" or promoted_count != campaign.get(
            "total_project_count"
        ):
            raise ControlPlaneError(
                "A passing semantic audit requires a complete Pilot with every target finalized."
            )
        audit_status = "passed"
    else:
        audit_status = "failed"
    campaign["semantic_audit_required"] = True
    campaign["semantic_audit_status"] = audit_status
    campaign["semantic_audited_at"] = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    campaign["semantic_audit_note"] = note or ""
    save_desktop_campaign(campaign)
    record_content_refresh_semantic_audit_checkpoint(
        campaign,
        passed=outcome == "success",
    )
    phase_insight_refresh_progress(
        run_id=run_id_prefix,
        completed_step="PilotSemanticAudit",
        outcome=outcome,
        progress_note=note,
    )
    if outcome == "success":
        quality_policy = load_quality_policy(QUALITY_POLICY_PATH)
        project_ids = {assignment["project_id"] for assignment in campaign["assignments"]}
        prune_project_analysis_directories(
            analysis_root=REPOSITORY_ROOT / "data/analysis-artifacts",
            quality_policy=quality_policy,
            project_ids=project_ids,
        )
        for assignment in campaign["assignments"]:
            run_directory = REPOSITORY_ROOT / "data/runs" / assignment["run_id"]
            shutil.rmtree(run_directory, ignore_errors=True)
    print(
        f"Recorded semantic audit for {run_id_prefix}: {audit_status}. "
        "The program records the Main Agent decision; it does not infer semantic quality."
    )


def _latest_worker_assignment(campaign: dict[str, Any], worker_id: str) -> dict[str, Any] | None:
    assignments = [
        assignment for assignment in campaign["assignments"] if assignment["worker_id"] == worker_id
    ]
    return assignments[-1] if assignments else None


def _replacement_worker_assignment(
    campaign: dict[str, Any], worker_id: str, previous_run_id: str | None
) -> dict[str, Any] | None:
    """Return only a genuinely new assignment after refill or isolation."""
    assignment = _latest_worker_assignment(campaign, worker_id)
    if assignment is None or assignment.get("run_id") == previous_run_id:
        return None
    return assignment


def _campaign_promoted_count(campaign: dict[str, Any]) -> int:
    promotion_order = campaign.get("promotion_order")
    promoted_project_ids = {
        entry["project_id"]
        for entry in promotion_order or []
        if isinstance(entry, dict) and isinstance(entry.get("project_id"), str)
    }
    promoted_project_ids.update(
        assignment["project_id"]
        for assignment in campaign["assignments"]
        if _refresh_assignment_status(assignment) == "promoted"
    )
    return len(promoted_project_ids)


def _worker_state(
    assignment: dict[str, Any] | None,
    *,
    status: str,
    message: str | None = None,
    retry_count: int = 0,
) -> dict[str, Any]:
    return {
        "status": status,
        "project_id": assignment.get("project_id") if assignment else None,
        "run_id": assignment.get("run_id") if assignment else None,
        "sequence": assignment.get("sequence") if assignment else None,
        "retry_count": retry_count,
        "message": message,
        "updated_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
    }


def run_automated_content_refresh_campaign(run_id: str) -> None:
    """Continuously refill the frozen Codex slots; Main Session supervises checkpoints."""
    run_id_prefix = run_id.removeprefix("backfill-")
    campaign = load_desktop_campaign(run_id_prefix)
    if campaign.get("campaign_type") != "content_quality_refresh":
        raise ControlPlaneError("The automated supervisor only accepts content refresh campaigns.")
    if campaign.get("execution_surface") != "codex_cli":
        raise ControlPlaneError("The campaign is not configured for program-managed Codex workers.")
    if campaign.get("prompt_version") != PROJECT_INSIGHT_PROMPT_VERSION:
        raise ControlPlaneError(
            "Campaign Prompt differs from the running control plane; start a new Pilot campaign."
        )
    expected_contract_sha256 = campaign.get("execution_contract_sha256")
    if not isinstance(expected_contract_sha256, str) or len(expected_contract_sha256) != 64:
        raise ControlPlaneError("Campaign is missing its frozen execution contract fingerprint.")
    expected_contract_manifest = campaign.get("execution_contract_manifest") or {}
    current_contract_manifest = content_refresh_execution_contract_manifest()
    if (
        content_refresh_execution_contract_fingerprint(current_contract_manifest)
        != expected_contract_sha256
    ):
        write_content_refresh_contract_drift(
            run_id_prefix=run_id_prefix,
            expected_manifest=expected_contract_manifest,
            current_manifest=current_contract_manifest,
        )
        raise ControlPlaneError(
            "Content refresh execution code, Prompt, Schema, Taxonomy, or policy changed after "
            "Campaign creation; create a new Pilot campaign."
        )

    worker_ids = [f"worker-{index:02d}" for index in range(1, campaign["worker_count"] + 1)]
    worker_states: dict[str, dict[str, Any]] = {}
    retries: dict[str, int] = {}
    stop_path = insight_refresh_supervisor_stop_path(run_id_prefix)
    last_checkpoint = (_campaign_promoted_count(campaign) // INSIGHT_REFRESH_CHECKPOINT_SIZE) * (
        INSIGHT_REFRESH_CHECKPOINT_SIZE
    )

    def update_state(status: str, message: str | None = None) -> None:
        save_insight_refresh_supervisor_state(
            run_id_prefix,
            status=status,
            worker_states=worker_states,
            message=message,
            pid=os.getpid(),
        )

    def execution_contract_changed() -> bool:
        current_manifest = content_refresh_execution_contract_manifest()
        changed = (
            content_refresh_execution_contract_fingerprint(current_manifest)
            != expected_contract_sha256
        )
        if changed:
            write_content_refresh_contract_drift(
                run_id_prefix=run_id_prefix,
                expected_manifest=expected_contract_manifest,
                current_manifest=current_manifest,
            )
        return changed

    def stop_for_contract_change() -> None:
        if not stop_path.exists():
            stop_path.parent.mkdir(parents=True, exist_ok=True)
            stop_path.write_text(
                "execution_contract_changed\n",
                encoding="utf-8",
            )

    def submit_assignment(
        executor: ThreadPoolExecutor,
        futures: dict[Future[None], dict[str, Any]],
        assignment: dict[str, Any],
    ) -> None:
        worker_id = assignment["worker_id"]
        worker_states[worker_id] = _worker_state(
            assignment,
            status="running",
            retry_count=retries.get(assignment["run_id"], 0),
        )
        managed_assignment = {**assignment, "_campaign_id": run_id_prefix}
        future = executor.submit(run_automated_codex_assignment, managed_assignment)
        futures[future] = assignment

    def refill_finished_worker(
        worker_id: str, previous_run_id: str | None = None
    ) -> dict[str, Any] | None:
        nonlocal campaign
        with desktop_campaign_claim_lock(run_id_prefix):
            refill_desktop_worker(
                run_id_prefix=run_id_prefix,
                worker_id=worker_id,
                selection_strategy=campaign["selection_strategy"],
            )
        campaign = load_desktop_campaign(run_id_prefix)
        return _replacement_worker_assignment(campaign, worker_id, previous_run_id)

    def isolate_and_refill_worker(
        worker_id: str, assignment: dict[str, Any], reason: str
    ) -> tuple[dict[str, Any] | None, bool]:
        nonlocal campaign
        with desktop_campaign_claim_lock(run_id_prefix):
            campaign = load_desktop_campaign(run_id_prefix)
            retry_scheduled = isolate_content_refresh_assignment(
                campaign,
                assignment,
                reason=reason,
            )
            refill_desktop_worker(
                run_id_prefix=run_id_prefix,
                worker_id=worker_id,
                selection_strategy=campaign["selection_strategy"],
            )
        campaign = load_desktop_campaign(run_id_prefix)
        return (
            _replacement_worker_assignment(campaign, worker_id, assignment["run_id"]),
            retry_scheduled,
        )

    update_state("running", "Automatic Worker pool is starting.")
    with ThreadPoolExecutor(
        max_workers=campaign["worker_count"],
        thread_name_prefix="cid-insight-refresh",
    ) as executor:
        futures: dict[Future[None], dict[str, Any]] = {}
        for worker_id in worker_ids:
            assignment = _latest_worker_assignment(campaign, worker_id)
            if assignment is None:
                if stop_path.exists():
                    worker_states[worker_id] = _worker_state(None, status="stopped")
                    continue
                try:
                    assignment = refill_finished_worker(worker_id)
                except (ControlPlaneError, OSError, subprocess.CalledProcessError) as error:
                    worker_states[worker_id] = _worker_state(
                        None,
                        status="attention",
                        message=f"Initial refill stopped: {error}",
                    )
                    continue
                if assignment is None:
                    worker_states[worker_id] = _worker_state(None, status="complete")
                    continue
            run = inspect_active_run(assignment["run_id"])
            if run is None:
                assignment = refill_finished_worker(worker_id, assignment["run_id"])
                if assignment is None:
                    worker_states[worker_id] = _worker_state(None, status="complete")
                    continue
                run = inspect_active_run(assignment["run_id"])
            action = run["recommended_action"] if run is not None else "complete"
            if action == "research":
                submit_assignment(executor, futures, assignment)
            elif action == "publish":
                phase_desktop_worker_advance(
                    run_id=run_id_prefix,
                    worker_id=worker_id,
                    selection_strategy=campaign["selection_strategy"],
                )
                campaign = load_desktop_campaign(run_id_prefix)
                next_assignment = _latest_worker_assignment(campaign, worker_id)
                if (
                    next_assignment is not None
                    and next_assignment["run_id"] != assignment["run_id"]
                ):
                    submit_assignment(executor, futures, next_assignment)
                else:
                    worker_states[worker_id] = _worker_state(None, status="complete")
            else:
                reason = f"Run requires {action!r} before automatic execution can continue."
                try:
                    next_assignment, _ = isolate_and_refill_worker(worker_id, assignment, reason)
                except (
                    ControlPlaneError,
                    OSError,
                    StopIteration,
                    subprocess.CalledProcessError,
                ) as error:
                    worker_states[worker_id] = _worker_state(
                        assignment,
                        status="attention",
                        message=f"Isolation/refill stopped: {error}",
                    )
                else:
                    if next_assignment is not None:
                        submit_assignment(executor, futures, next_assignment)
                    else:
                        worker_states[worker_id] = _worker_state(None, status="complete")

        while futures:
            completed, _ = wait(
                futures,
                timeout=INSIGHT_REFRESH_HEARTBEAT_SECONDS,
                return_when=FIRST_COMPLETED,
            )
            if not completed:
                update_state(
                    "stopping" if stop_path.exists() else "running",
                    "Workers are active; no completion in this heartbeat.",
                )
                continue
            for future in completed:
                assignment = futures.pop(future)
                worker_id = assignment["worker_id"]
                try:
                    future.result()
                except (
                    ControlPlaneError,
                    OSError,
                    subprocess.CalledProcessError,
                    subprocess.TimeoutExpired,
                ) as error:
                    retry_count = retries.get(assignment["run_id"], 0) + 1
                    retries[assignment["run_id"]] = retry_count
                    run = inspect_active_run(assignment["run_id"])
                    action = run["recommended_action"] if run is not None else "complete"
                    if action == "research" and retry_count <= 2 and not stop_path.exists():
                        worker_states[worker_id] = _worker_state(
                            assignment,
                            status="retrying",
                            message=f"Codex process failed: {error}",
                            retry_count=retry_count,
                        )
                        submit_assignment(executor, futures, assignment)
                    else:
                        reason = f"Codex process failed; run action is {action!r}: {error}"
                        if not stop_path.exists():
                            try:
                                next_assignment, _ = isolate_and_refill_worker(
                                    worker_id, assignment, reason
                                )
                            except (
                                ControlPlaneError,
                                OSError,
                                StopIteration,
                                subprocess.CalledProcessError,
                            ) as refill_error:
                                worker_states[worker_id] = _worker_state(
                                    assignment,
                                    status="attention",
                                    message=f"Isolation/refill stopped: {refill_error}",
                                    retry_count=retry_count,
                                )
                            else:
                                if next_assignment is not None:
                                    submit_assignment(executor, futures, next_assignment)
                                else:
                                    worker_states[worker_id] = _worker_state(
                                        None, status="complete"
                                    )
                        else:
                            worker_states[worker_id] = _worker_state(
                                assignment,
                                status="attention",
                                message=reason,
                                retry_count=retry_count,
                            )
                    continue

                post_execution_run = inspect_active_run(assignment["run_id"])
                post_execution_action = (
                    post_execution_run["recommended_action"]
                    if post_execution_run is not None
                    else "complete"
                )
                if post_execution_action == "research":
                    retry_count = retries.get(assignment["run_id"], 0) + 1
                    retries[assignment["run_id"]] = retry_count
                    if retry_count <= 2 and not stop_path.exists():
                        worker_states[worker_id] = _worker_state(
                            assignment,
                            status="retrying",
                            message=(
                                "Codex exited without a validation-ready bundle; retrying the "
                                "same isolated Run within its existing Attempt policy."
                            ),
                            retry_count=retry_count,
                        )
                        submit_assignment(executor, futures, assignment)
                    else:
                        reason = (
                            "Codex exited without a validation-ready bundle; automatic "
                            f"same-Run retry stopped after {retry_count} retry decision(s)."
                        )
                        if not stop_path.exists():
                            try:
                                next_assignment, _ = isolate_and_refill_worker(
                                    worker_id, assignment, reason
                                )
                            except (
                                ControlPlaneError,
                                OSError,
                                StopIteration,
                                subprocess.CalledProcessError,
                            ) as error:
                                worker_states[worker_id] = _worker_state(
                                    assignment,
                                    status="attention",
                                    message=f"Isolation/refill stopped: {error}",
                                    retry_count=retry_count,
                                )
                            else:
                                if next_assignment is not None:
                                    submit_assignment(executor, futures, next_assignment)
                                else:
                                    worker_states[worker_id] = _worker_state(
                                        None, status="complete"
                                    )
                        else:
                            worker_states[worker_id] = _worker_state(
                                assignment,
                                status="attention",
                                message=reason,
                                retry_count=retry_count,
                            )
                    continue

                try:
                    contract_changed = execution_contract_changed()
                    if contract_changed:
                        stop_for_contract_change()
                    if stop_path.exists():
                        phase_finalize(assignment["run_id"])
                        assignment_status = _refresh_assignment_status(assignment)
                        if assignment_status != "promoted":
                            active_run = inspect_active_run(assignment["run_id"])
                            action = (
                                active_run.get("recommended_action")
                                if active_run is not None
                                else "unknown"
                            )
                            raise ControlPlaneError(
                                f"Finalize did not promote {assignment['run_id']}; assignment "
                                f"status is {assignment_status!r} and run action is {action!r}."
                            )
                        record_content_refresh_project_promotion(
                            campaign,
                            assignment["project_id"],
                        )
                    else:
                        phase_desktop_worker_advance(
                            run_id=run_id_prefix,
                            worker_id=worker_id,
                            selection_strategy=campaign["selection_strategy"],
                        )
                except (ControlPlaneError, subprocess.CalledProcessError, ValueError) as error:
                    reason = f"Finalize/refill failed: {error}"
                    if not stop_path.exists():
                        try:
                            next_assignment, _ = isolate_and_refill_worker(
                                worker_id, assignment, reason
                            )
                        except (
                            ControlPlaneError,
                            OSError,
                            StopIteration,
                            subprocess.CalledProcessError,
                        ) as refill_error:
                            worker_states[worker_id] = _worker_state(
                                assignment,
                                status="attention",
                                message=f"Isolation/refill stopped: {refill_error}",
                            )
                        else:
                            if next_assignment is not None:
                                submit_assignment(executor, futures, next_assignment)
                            else:
                                worker_states[worker_id] = _worker_state(None, status="complete")
                    else:
                        worker_states[worker_id] = _worker_state(
                            assignment,
                            status="attention",
                            message=reason,
                        )
                    continue

                campaign = load_desktop_campaign(run_id_prefix)
                promoted_count = _campaign_promoted_count(campaign)
                checkpoint = (
                    promoted_count // INSIGHT_REFRESH_CHECKPOINT_SIZE
                ) * INSIGHT_REFRESH_CHECKPOINT_SIZE
                if checkpoint > last_checkpoint:
                    last_checkpoint = checkpoint
                    freeze_content_refresh_semantic_sample(
                        campaign,
                        checkpoint=str(checkpoint),
                        window_start=max(checkpoint - INSIGHT_REFRESH_CHECKPOINT_SIZE + 1, 1),
                        window_end=checkpoint,
                    )
                    phase_insight_refresh_progress(
                        run_id=run_id_prefix,
                        completed_step=f"AutomatedCheckpoint{checkpoint}",
                        outcome="success",
                        progress_note=(
                            f"程序 Worker 已自动晋级 {promoted_count} 项；继续完成即补位。"
                        ),
                    )

                next_assignment = _latest_worker_assignment(campaign, worker_id)
                if contract_changed:
                    worker_states[worker_id] = _worker_state(
                        next_assignment,
                        status="attention",
                        message=(
                            "Execution contract changed; refill stopped before mixing versions."
                        ),
                    )
                elif stop_path.exists():
                    worker_states[worker_id] = _worker_state(
                        next_assignment,
                        status="stopped",
                        message="Graceful stop requested; no replacement dispatched.",
                    )
                elif (
                    next_assignment is not None
                    and next_assignment["run_id"] != assignment["run_id"]
                ):
                    submit_assignment(executor, futures, next_assignment)
                else:
                    worker_states[worker_id] = _worker_state(None, status="complete")
            update_state(
                "stopping" if stop_path.exists() else "running",
                "Completion events processed; idle slots were refilled immediately.",
            )

    campaign = load_desktop_campaign(run_id_prefix)
    promoted_count = _campaign_promoted_count(campaign)
    attention_count = max(
        sum(state["status"] == "attention" for state in worker_states.values()),
        len(campaign.get("exhausted_project_failures", [])),
    )
    stop_reason = stop_path.read_text(encoding="utf-8") if stop_path.exists() else ""
    if "execution_contract_changed" in stop_reason:
        final_status = "attention"
        note = (
            f"Execution contract changed after {promoted_count} promoted projects; "
            "refill stopped before mixing versions."
        )
        outcome = "partial"
    elif stop_path.exists():
        final_status = "stopped"
        note = f"Gracefully stopped after {promoted_count} promoted projects."
        outcome = "partial"
    elif promoted_count == campaign["total_project_count"]:
        final_status = "complete"
        note = f"Automatic campaign completed {promoted_count}/{campaign['total_project_count']}."
        outcome = "success"
    else:
        final_status = "attention"
        note = (
            f"Automatic campaign paused with {promoted_count} promoted projects and "
            f"{attention_count} Worker slots requiring attention."
        )
        outcome = "partial"
    campaign = load_desktop_campaign(run_id_prefix)
    if (
        final_status in {"complete", "attention"}
        and promoted_count > 0
        and campaign.get("semantic_review_mode") == "sampled_parallel"
    ):
        if "pilot" in run_id_prefix.lower():
            sample_checkpoint = f"pilot-{promoted_count}"
            sample_window_start = 1
        elif promoted_count % INSIGHT_REFRESH_CHECKPOINT_SIZE:
            sample_checkpoint = f"final-{promoted_count}"
            sample_window_start = (
                promoted_count // INSIGHT_REFRESH_CHECKPOINT_SIZE
            ) * INSIGHT_REFRESH_CHECKPOINT_SIZE + 1
        else:
            sample_checkpoint = None
            sample_window_start = 0
        if sample_checkpoint is not None:
            freeze_content_refresh_semantic_sample(
                campaign,
                checkpoint=sample_checkpoint,
                window_start=sample_window_start,
                window_end=promoted_count,
            )
        campaign = load_desktop_campaign(run_id_prefix)
    update_state(final_status, note)
    record_content_refresh_campaign_status(
        campaign,
        phase="supervisor_terminal",
        status=final_status,
        message=note,
    )
    phase_insight_refresh_progress(
        run_id=run_id_prefix,
        completed_step="AutomatedWorkerRun",
        outcome=outcome,
        progress_note=note,
    )


def phase_insight_refresh(
    *,
    run_id: str,
    worker_count: int,
    total_project_count: int | None,
) -> None:
    """Create a frozen refresh campaign and launch its automatic Worker supervisor."""
    if worker_count not in INSIGHT_REFRESH_WORKER_COUNTS:
        allowed = ", ".join(str(value) for value in sorted(INSIGHT_REFRESH_WORKER_COUNTS))
        raise ControlPlaneError(f"InsightRefresh worker count must be one of: {allowed}.")
    run_id_prefix = run_id.removeprefix("backfill-")
    existing_path = desktop_campaign_path(run_id_prefix)
    if existing_path.is_file():
        campaign = load_desktop_campaign(run_id_prefix)
        if campaign.get("campaign_type") != "content_quality_refresh":
            raise ControlPlaneError(
                f"Existing Campaign {run_id_prefix!r} is not a content quality refresh."
            )
        if campaign.get("worker_count") != worker_count:
            raise ControlPlaneError(
                "Resuming InsightRefresh requires the frozen worker count "
                f"{campaign.get('worker_count')}; received {worker_count}."
            )
        if total_project_count is not None and campaign.get("total_project_count") != min(
            total_project_count,
            len(campaign.get("target_project_ids", [])),
        ):
            raise ControlPlaneError(
                "Resuming InsightRefresh requires the original frozen project limit."
            )
        supervisor = load_json_file(insight_refresh_supervisor_state_path(run_id_prefix)) or {}
        promoted_count = _campaign_promoted_count(campaign)
        if promoted_count == campaign.get("total_project_count"):
            record_content_refresh_campaign_status(
                campaign,
                phase="resume_check",
                status="complete",
                message="Existing Campaign is already complete; no Worker was relaunched.",
            )
            phase_insight_refresh_progress(
                run_id=run_id_prefix,
                completed_step="AutomaticWorkerAlreadyComplete",
                outcome="success",
                progress_note="持久进度标记显示该 Campaign 已完成；未重复启动 Worker。",
            )
            return
        if supervisor.get("status") in {"launching", "running", "stopping"} and process_is_running(
            supervisor.get("pid")
        ):
            record_content_refresh_campaign_status(
                campaign,
                phase="resume_check",
                status=supervisor.get("status", "running"),
                message="Existing Campaign supervisor is still active; no duplicate was launched.",
            )
            print(
                f"Insight refresh Campaign {run_id_prefix} is already active with PID "
                f"{supervisor.get('pid')}; continuing from its durable marker."
            )
            return
        launch_insight_refresh_supervisor(run_id_prefix)
        record_content_refresh_campaign_status(
            campaign,
            phase="resume",
            status="running",
            message="Relaunched the existing Campaign from its durable assignments and Runs.",
        )
        return
    if (
        "pilot" in run_id_prefix.casefold()
        and total_project_count != INSIGHT_REFRESH_PILOT_PROJECT_COUNT
    ):
        raise ControlPlaneError(
            "InsightRefresh Pilot must use exactly "
            f"{INSIGHT_REFRESH_PILOT_PROJECT_COUNT} projects; start the real full Campaign "
            "without a Pilot run ID or project limit after its sampled audit passes."
        )
    campaign_path = phase_desktop_workers(
        run_id=run_id,
        worker_count=worker_count,
        total_project_count=total_project_count,
        selection_strategy="stable_sample",
        campaign_type="content_quality_refresh",
        execution_surface="codex_cli",
    )
    if campaign_path is None:
        print("No automatic supervisor was started because the refresh inventory is empty.")
        return
    campaign = load_desktop_campaign(run_id.removeprefix("backfill-"))
    # New Campaigns use bounded, non-blocking semantic samples. Deterministic
    # validation still gates each promotion, while Main Session reading runs in
    # parallel and only a systemic finding triggers a graceful stop.
    campaign["semantic_review_mode"] = "sampled_parallel"
    campaign["semantic_audit_required"] = "pilot" in run_id.casefold()
    campaign["semantic_audit_status"] = "sampling_active"
    campaign["semantic_review_samples"] = []
    campaign["promotion_order"] = []
    save_desktop_campaign(campaign)
    launch_insight_refresh_supervisor(run_id)
    record_content_refresh_campaign_status(
        campaign,
        phase="campaign_start",
        status="running",
        message="Started a new Campaign from the reconciled durable global cursor.",
    )
    phase_insight_refresh_progress(
        run_id=run_id,
        completed_step="AutomatedWorkerStart",
        outcome="success",
        progress_note=(
            f"已启动 {worker_count} 槽程序 Worker；单项目独立 Codex 上下文，完成后自动 "
            "Finalize 并立即补位。"
        ),
    )


def refill_desktop_worker(*, run_id_prefix: str, worker_id: str, selection_strategy: str) -> None:
    campaign = load_desktop_campaign(run_id_prefix)
    valid_workers = {f"worker-{index:02d}" for index in range(1, campaign["worker_count"] + 1)}
    if worker_id not in valid_workers:
        raise ControlPlaneError(
            f"Worker {worker_id!r} is outside this campaign's pool: {sorted(valid_workers)}"
        )
    worker_assignments = [
        assignment for assignment in campaign["assignments"] if assignment["worker_id"] == worker_id
    ]
    if worker_assignments:
        current_run_id = worker_assignments[-1]["run_id"]
        current_run_directory = REPOSITORY_ROOT / "data/runs" / current_run_id
        released_by_campaign = (current_run_directory / CAMPAIGN_SUPERSESSION_FILENAME).is_file()
        if inspect_active_run(current_run_id) is not None and not released_by_campaign:
            raise ControlPlaneError(
                f"Worker {worker_id} still owns active Run {current_run_id}. "
                "Finalize or resolve it before requesting another project."
            )
    campaign["selection_strategy"] = selection_strategy
    assignment = dispatch_desktop_worker_assignment(
        campaign=campaign,
        worker_id=worker_id,
        worker_pool=load_desktop_worker_pool(),
    )
    save_desktop_campaign(campaign)
    write_desktop_campaign_handoff(campaign)
    if assignment is None:
        print("Campaign dispatch budget is exhausted or no unqueued project remains.")
        return
    print(json.dumps(assignment, ensure_ascii=False, indent=2))
    print(
        f"Worker {worker_id} may immediately execute {assignment['request_path']}; "
        "no other Worker needs to finish first."
    )


def phase_analyze_loop(
    *,
    run_id: str,
    limit: int,
    batch_count: int,
    selection_strategy: str,
) -> None:
    """Run bounded Codex CLI batches with a deterministic Finalize checkpoint after each."""
    for batch_index in range(1, batch_count + 1):
        coverage = inspect_coverage()
        if coverage["coverage_complete"] or coverage["remaining_unqueued_project_count"] == 0:
            print("No unqueued project remains under the current analysis policy.")
            return
        batch_run_id = f"{run_id}-{batch_index:03d}"
        effective_run_id = phase_analyze(
            run_id=batch_run_id,
            limit=limit,
            project_ids=[],
            execute_agent=True,
            selection_strategy=selection_strategy,
        )
        if effective_run_id is None:
            return
        phase_finalize(effective_run_id)
        remaining_run = inspect_active_run(effective_run_id)
        if remaining_run is not None:
            raise ControlPlaneError(
                f"Batch {effective_run_id} remains active with action "
                f"'{remaining_run['recommended_action']}'. Resolve it before continuing."
            )


def find_run(inspection: dict[str, Any], run_id: str) -> dict[str, Any] | None:
    return next((run for run in inspection["runs"] if run["run_id"] == run_id), None)


def publish_run(run: dict[str, Any], run_directory: str) -> None:
    command = (
        "promote-approved" if run["run_kind"] in {"manual_review", "backfill"} else "promote-run"
    )
    run_pipeline(command, "--run-directory", run_directory)


def _analysis_value_at_path(payload: Any, path: str) -> Any:
    value = payload
    for segment in path.split("."):
        if "[" in segment:
            key, _, index_text = segment.partition("[")
            if key:
                value = value[key]
            value = value[int(index_text.removesuffix("]"))]
        else:
            value = value[segment]
    return value


def repair_exact_prior_anchor_resolutions(run_id: str) -> int:
    """Fill only mechanically provable same-path prior-anchor omissions."""
    run_directory = REPOSITORY_ROOT / "data/runs" / run_id
    job_paths = sorted(run_directory.glob("jobs/*/*/analysis-job.json"))
    if len(job_paths) != 1:
        return 0
    job_directory = job_paths[0].parent
    job = load_json_file(job_paths[0]) or {}
    anchors = job.get("prior_semantic_anchors")
    if job.get("schema_version") != "1.7" or not isinstance(anchors, list):
        return 0
    prior_path = job_directory / "input/prior-analysis/project-analysis.json"
    new_path = job_directory / "output/project-analysis.json"
    review_path = job_directory / "output/content-quality-self-review.json"
    if not all(path.is_file() for path in (prior_path, new_path, review_path)):
        return 0
    prior = load_json_file(prior_path)
    new = load_json_file(new_path)
    review = load_json_file(review_path)
    if not isinstance(prior, dict) or not isinstance(new, dict) or not isinstance(review, dict):
        return 0
    resolutions = review.get("prior_anchor_resolutions")
    if not isinstance(resolutions, list):
        return 0
    resolved_ids = {
        resolution.get("anchor_id") for resolution in resolutions if isinstance(resolution, dict)
    }
    additions: list[dict[str, Any]] = []
    for anchor in anchors:
        if not isinstance(anchor, dict) or anchor.get("anchor_id") in resolved_ids:
            continue
        path = anchor.get("prior_path")
        expected_hash = anchor.get("statement_sha256")
        if not isinstance(path, str) or not isinstance(expected_hash, str):
            continue
        try:
            prior_value = _analysis_value_at_path(prior, path)
            new_value = _analysis_value_at_path(new, path)
        except (KeyError, IndexError, TypeError, ValueError):
            continue
        canonical = json.dumps(
            prior_value, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        )
        if hashlib.sha256(canonical.encode()).hexdigest() != expected_hash:
            continue
        if new_value != prior_value:
            continue
        additions.append(
            {
                "anchor_id": anchor["anchor_id"],
                "disposition": "preserved",
                "new_paths": [path],
            }
        )
    if not additions:
        return 0
    review["prior_anchor_resolutions"] = [*resolutions, *additions]
    atomic_write_text(review_path, json.dumps(review, ensure_ascii=False, indent=2) + "\n")
    return len(additions)


def phase_finalize(run_id: str) -> None:
    run_directory = f"data/runs/{run_id}"
    if not (REPOSITORY_ROOT / run_directory).is_dir():
        raise ControlPlaneError(f"Run directory does not exist: {run_directory}")
    repaired_anchor_count = repair_exact_prior_anchor_resolutions(run_id)
    if repaired_anchor_count:
        print(
            f"Deterministically restored {repaired_anchor_count} unchanged prior-anchor "
            f"resolution(s) in {run_id}."
        )
    initial_run = inspect_active_run(run_id)
    if initial_run is not None:
        action = initial_run["recommended_action"]
        if action == "wait":
            print(
                f"Run {run_id} has an active research attempt. Finalize did not "
                "process files while the Agent may still be writing."
            )
            return
        if action == "review":
            raise ControlPlaneError(
                f"Run {run_id} requires human review. Inspect "
                f"data/runs/{run_id}/review-queue before processing or publishing."
            )
        if action == "repair":
            raise ControlPlaneError(f"Run {run_id} requires operator repair. Run Inspect first.")

    run_pipeline("process-run", "--run-directory", run_directory)
    run = inspect_active_run(run_id)
    if run is None:
        print(f"Run {run_id} is already complete.")
    else:
        action = run["recommended_action"]
        if action == "publish":
            publish_run(run, run_directory)
        elif action == "research":
            if (
                run["run_kind"] in {"manual_review", "backfill"}
                and run["actual_job_counts"]["approved"] > 0
            ):
                run_pipeline("promote-approved", "--run-directory", run_directory)
            print(
                f"Run {run_id} still has pending research jobs. "
                "The next local ChatGPT task should continue this run."
            )
        elif action == "wait":
            print(
                f"Run {run_id} has an active research attempt. Finalize stopped without publishing."
            )
        elif action == "review":
            raise ControlPlaneError(
                f"Run {run_id} requires human review. Inspect "
                f"data/runs/{run_id}/review-queue before publishing."
            )
        elif action == "repair":
            raise ControlPlaneError(
                f"Run {run_id} requires operator repair. Run Inspect for the issues."
            )
        else:
            raise ControlPlaneError(f"Run {run_id} cannot be finalized from action '{action}'.")


def phase_resume_review(run_id: str, job_id: str, review_note: str) -> None:
    """Return one reviewed or rejected Job to deterministic validation."""
    run_directory = REPOSITORY_ROOT / "data/runs" / run_id
    if not run_directory.is_dir():
        raise ControlPlaneError(f"Run directory does not exist: data/runs/{run_id}")
    run_pipeline(
        "resume-review",
        "--run-directory",
        str(run_directory.relative_to(REPOSITORY_ROOT)),
        "--job-id",
        job_id,
        "--note",
        review_note,
    )


def phase_compile() -> None:
    require_baseline("Incremental baseline is missing. Bootstrap or complete a daily run first.")
    serving_arguments = [
        "build-serving",
        "--parsed-snapshot",
        "data/current/source-snapshot.json",
        "--analysis-root",
        "data/analysis-artifacts",
        "--output",
        "data/serving",
        "--taxonomy-version",
        "2026.2",
        "--quality-policy",
        "config/quality/defaults.json",
    ]
    if (REPOSITORY_ROOT / "data/current/link-health.json").is_file():
        serving_arguments.extend(["--link-health-snapshot", "data/current/link-health.json"])
    if (REPOSITORY_ROOT / "data/current/identity-review.json").is_file():
        serving_arguments.extend(["--identity-review", "data/current/identity-review.json"])
    run_pipeline(*serving_arguments)
    pointer = json.loads(
        (REPOSITORY_ROOT / "data/serving/current.json").read_text(encoding="utf-8")
    )
    manifest_path = f"data/serving/{pointer['manifest_path']}"
    run_pipeline(
        "build-analytical",
        "--serving-manifest",
        manifest_path,
        "--output",
        "data/analytical",
    )
    run_pipeline(
        "publish-web-data",
        "--serving-manifest",
        manifest_path,
        "--output",
        "apps/web/public/data",
    )
    print(
        f"Compiled formal analyses to {manifest_path}, DuckDB/Parquet, browser data, "
        "and local Web data. Public summaries and screenshots are unchanged."
    )


def require_online_submission_environment() -> None:
    load_local_production_environment()
    if not os.environ.get("CID_API_BASE_URL", "").strip():
        raise ControlPlaneError("CID_API_BASE_URL is required for online submission.")
    if not os.environ.get("CID_API_WRITE_TOKEN", "").strip():
        raise ControlPlaneError("CID_API_WRITE_TOKEN is required for online submission.")


def selected_production_targets(target: str) -> tuple[str, ...]:
    if target != "cn":
        raise ControlPlaneError("Only the CN production origin is enabled.")
    return ("cn",)


def phase_ecs_smoke(target: str | None = None, release_id: str | None = None) -> None:
    """Exercise the deployed read product and unauthenticated write boundary."""
    if target is None:
        load_local_production_environment()
        base_url = (
            os.environ.get("VITE_CID_API_BASE_URL", "").strip()
            or os.environ.get("CID_API_BASE_URL", "").strip()
        )
        if not base_url:
            raise ControlPlaneError(
                "VITE_CID_API_BASE_URL or CID_API_BASE_URL is required for deployed smoke tests."
            )
        os.environ["CID_WEB_BASE_URL"] = base_url.rstrip("/")
        run_command(
            "npm",
            "--prefix",
            "apps/web",
            "run",
            "test:e2e:deployed",
            "--",
            "--retries=2",
        )
        return
    for selected_target in selected_production_targets(target):
        run_deployment("smoke", selected_target, release_id)
        with production_target_environment(selected_target):
            base_url = (
                os.environ.get("VITE_CID_API_BASE_URL", "").strip()
                or os.environ.get("CID_API_BASE_URL", "").strip()
            )
            if not base_url:
                raise ControlPlaneError(
                    "VITE_CID_API_BASE_URL or CID_API_BASE_URL is required "
                    "for deployed smoke tests."
                )
            browser_env = {
                key: os.environ[key]
                for key in ("CID_WEB_ORIGIN_IP", "CID_WEB_LCP_BUDGET_MS", "VITE_CID_ICP_NUMBER")
                if key in os.environ
            }
            browser_env["CID_WEB_BASE_URL"] = base_url.rstrip("/")
            if release_id and not browser_env.get("CID_WEB_ORIGIN_IP"):
                raise ControlPlaneError("Release smoke requires CID_WEB_ORIGIN_IP.")
        # Keep the deployment DSNs, tokens and Jenkins file bindings out of npm.
        browser_env.update(
            {k: v for k, v in os.environ.items() if not k.startswith(("CID_", "VITE_"))}
        )
        npm = shutil.which("npm")
        if npm is None:
            raise ControlPlaneError("Required command is unavailable: npm")
        subprocess.run(
            [npm, "--prefix", "apps/web", "run", "test:e2e:deployed", "--", "--retries=2"],
            cwd=REPOSITORY_ROOT,
            env=browser_env,
            check=True,
        )


def current_raw_snapshot_manifest() -> Path:
    normalized_path = REPOSITORY_ROOT / "data/current/source-snapshot.json"
    if not normalized_path.is_file():
        raise ControlPlaneError("Compile input is missing: data/current/source-snapshot.json")
    normalized = json.loads(normalized_path.read_text(encoding="utf-8"))
    snapshot_id = normalized["source_snapshot_id"]
    manifest_path = REPOSITORY_ROOT / "data/current/source/snapshot.json"
    if not manifest_path.is_file():
        raise ControlPlaneError(f"Raw snapshot manifest is missing for {snapshot_id}.")
    payload = json.loads(manifest_path.read_text(encoding="utf-8"))
    if payload.get("snapshot_id") != snapshot_id:
        raise ControlPlaneError("Raw and normalized current source snapshots do not match.")
    return manifest_path


def phase_submit_current_once() -> None:
    """Load the current local data layers through the authenticated API."""
    require_online_submission_environment()
    ledger = load_submission_ledger()
    normalized_path = REPOSITORY_ROOT / "data/current/source-snapshot.json"
    normalized = json.loads(normalized_path.read_text(encoding="utf-8"))
    snapshot_id = normalized["source_snapshot_id"]
    raw_manifest_path = current_raw_snapshot_manifest()
    raw_uploaded = submit_if_unconfirmed(
        submission_kind="raw",
        resource_path=raw_manifest_path,
        idempotency_key=snapshot_id,
        content_fingerprint=hashlib.sha256(raw_manifest_path.read_bytes()).hexdigest(),
        ledger=ledger,
    )
    normalized_uploaded = submit_if_unconfirmed(
        submission_kind="normalized",
        resource_path=normalized_path,
        idempotency_key=f"{snapshot_id}-normalized",
        content_fingerprint=hashlib.sha256(normalized_path.read_bytes()).hexdigest(),
        ledger=ledger,
    )
    submitted_count = int(raw_uploaded) + int(normalized_uploaded)
    confirmed_asset_count = 2 - submitted_count
    current_project_ids = {record["project_id"] for record in normalized["records"]}
    quality_policy = load_quality_policy(QUALITY_POLICY_PATH)
    analyses: list[tuple[Any, Path, str]] = []
    skipped_analysis_count = 0
    for analysis_path in iter_analysis_paths(REPOSITORY_ROOT / "data/analysis-artifacts"):
        bundle = load_analysis_bundle(analysis_path.parent)
        if bundle.analysis.project_id not in current_project_ids:
            continue
        if not analysis_bundle_meets_publication_policy(
            bundle.run,
            bundle.analysis.schema_version,
            quality_policy.analysis_provenance,
        ):
            skipped_analysis_count += 1
            continue
        bundle_fingerprint = analysis_bundle_sha256(analysis_path.parent)
        if bundle_fingerprint is None:
            raise ControlPlaneError(f"Cannot fingerprint analysis bundle: {analysis_path.parent}")
        analyses.append((bundle.analysis, analysis_path, bundle_fingerprint))
    analyses.sort(
        key=lambda item: (
            item[0].project_id,
            item[0].analyzed_at,
            item[0].analysis_id,
        )
    )
    uploaded_analysis_count, confirmed_analysis_count = submit_project_insights_concurrently(
        analyses,
        ledger=ledger,
    )
    submitted_count += uploaded_analysis_count
    confirmed_asset_count += confirmed_analysis_count
    print(
        f"Submitted {submitted_count} changed assets; skipped {confirmed_asset_count} locally "
        f"confirmed assets, including {confirmed_analysis_count} project insight versions; "
        f"considered {len(analyses)} eligible versions and "
        f"skipped {skipped_analysis_count} below the publication policy. "
        "Analytics, reports, and the Web Release were not published."
    )


@contextmanager
def submission_transport(flag: str):
    if os.environ.get(flag) == "1":
        from deployment import private_submission_channel

        with private_submission_channel(dict(os.environ)):
            yield
    else:
        yield


def phase_submit_current(target: str | None = None) -> None:
    if target is None:
        phase_submit_current_once()
        return
    for selected_target in selected_production_targets(target):
        with production_target_environment(selected_target):
            print(f"target={selected_target} phase=SubmitCurrent")
            with submission_transport("CID_SUBMIT_CURRENT_VIA_SSH"):
                phase_submit_current_once()


def phase_publish_online_once() -> None:
    """Submit analytics and validated reports, then switch the Web projection."""
    require_online_submission_environment()
    manifest_path = current_serving_manifest_path()
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    data_version = manifest["data_version"]
    analytics_payload = json.loads(
        manifest_path.parent.joinpath("analytics.json").read_text(encoding="utf-8")
    )
    research_run_id = analytics_payload.get("research", {}).get("run", {}).get("analytics_run_id")
    generated_date = datetime.fromisoformat(manifest["generated_at"].replace("Z", "+00:00")).date()
    analytics_run_id = analytics_submission_run_id(
        data_version=data_version,
        research_run_id=research_run_id,
        run_type="current",
        period_start=generated_date,
        period_end=generated_date,
    )
    run_command(
        "uv",
        "run",
        "cid-insights-upload",
        "analytics",
        str(manifest_path),
        "--idempotency-key",
        analytics_run_id,
    )

    validated_reports: list[tuple[dict[str, Any], Path]] = []
    macro_root = REPOSITORY_ROOT / "data/macro-insights"
    if macro_root.is_dir():
        for report_path in macro_root.glob("*/macro-insight.json"):
            report = json.loads(report_path.read_text(encoding="utf-8"))
            if (
                report.get("data_version") == data_version
                and report.get("validation_status") == "validated"
            ):
                validated_reports.append((report, report_path.parent))
    report_bindings: list[tuple[str, str]] = []
    for report, report_directory in validated_reports:
        report_id = report["report_id"]
        periodic_analytics_run_id = analytics_submission_run_id(
            data_version=data_version,
            research_run_id=research_run_id,
            run_type=report["report_type"],
            period_start=datetime.fromisoformat(report["period_start"]).date(),
            period_end=datetime.fromisoformat(report["period_end"]).date(),
        )
        run_command(
            "uv",
            "run",
            "cid-insights-upload",
            "analytics",
            str(manifest_path),
            "--run-type",
            report["report_type"],
            "--period-start",
            report["period_start"],
            "--period-end",
            report["period_end"],
            "--idempotency-key",
            periodic_analytics_run_id,
        )
        run_command(
            "uv",
            "run",
            "cid-insights-upload",
            "report",
            str(report_directory),
            "--analytics-run-id",
            periodic_analytics_run_id,
            "--idempotency-key",
            report_id,
        )
        report_bindings.append((report_id, periodic_analytics_run_id))

    browser_pointer_path = REPOSITORY_ROOT / "apps/web/public/data/current.json"
    if not browser_pointer_path.is_file():
        raise ControlPlaneError("Browser Projection is missing; execute Compile first.")
    browser_pointer = json.loads(browser_pointer_path.read_text(encoding="utf-8"))
    if browser_pointer.get("data_version") != data_version:
        raise ControlPlaneError(
            "Browser Projection does not match the current Serving data version; execute Compile."
        )
    browser_manifest_path = (
        browser_pointer_path.parent / browser_pointer["manifest_path"]
    ).resolve()
    if not browser_manifest_path.is_file():
        raise ControlPlaneError("Browser Projection manifest is missing; execute Compile first.")

    release_arguments = [
        "run",
        "cid-insights-upload",
        "web-release",
        str(browser_manifest_path),
        "--analytics-run-id",
        analytics_run_id,
    ]
    for report_id, _ in report_bindings:
        release_arguments.extend(["--report-id", report_id])
    run_command("uv", *release_arguments)
    print(
        f"Published {data_version}: analytics + {len(report_bindings)} validated reports "
        "+ current Web projection."
    )


def phase_publish_online(target: str | None = None) -> None:
    if target is None:
        phase_publish_online_once()
        return
    for selected_target in selected_production_targets(target):
        with production_target_environment(selected_target):
            print(f"target={selected_target} phase=PublishOnline")
            with submission_transport("CID_PUBLISH_ONLINE_VIA_SSH"):
                phase_publish_online_once()


def assert_generated_contracts_current() -> None:
    committed_root = REPOSITORY_ROOT / "packages/contracts/schema"
    with tempfile.TemporaryDirectory(prefix="cid-insights-contracts-") as directory:
        temporary_root = Path(directory)
        run_pipeline("export-schemas", "--output", str(temporary_root))
        generated = {path.name: path for path in temporary_root.iterdir() if path.is_file()}
        committed = {path.name: path for path in committed_root.iterdir() if path.is_file()}
        if generated.keys() != committed.keys():
            raise ControlPlaneError("Generated contracts differ from packages/contracts/schema.")
        for name, generated_path in generated.items():
            generated_hash = hashlib.sha256(generated_path.read_bytes()).digest()
            committed_hash = hashlib.sha256(committed[name].read_bytes()).digest()
            if generated_hash != committed_hash:
                raise ControlPlaneError(
                    f"Generated contract is stale: packages/contracts/schema/{name}"
                )


def phase_analysis_verify() -> None:
    assert_generated_contracts_current()
    run_pipeline("render-readme-summary", "--check")
    run_pipeline("render-owner-status", "--check")
    run_pipeline("check-semantic-regression")
    run_command(
        "uv",
        "run",
        "ruff",
        "check",
        "pipeline/src",
        "pipeline/tests",
        "scripts/cid_insights.py",
    )
    run_command(
        "uv",
        "run",
        "ruff",
        "format",
        "--check",
        "pipeline/src",
        "pipeline/tests",
        "scripts/cid_insights.py",
    )
    run_command("uv", "run", "python", "-m", "pytest", "-q", "pipeline/tests")


def phase_api_verify() -> None:
    run_command(
        "uv",
        "run",
        "ruff",
        "check",
        "apps/api/src",
        "apps/api/tests",
        "tests/product",
        "scripts/deployment.py",
        "scripts/cicd",
    )
    run_command(
        "uv",
        "run",
        "ruff",
        "format",
        "--check",
        "apps/api/src",
        "apps/api/tests",
        "tests/product",
        "scripts/deployment.py",
        "scripts/cicd",
    )
    run_command(
        "uv",
        "run",
        "python",
        "-m",
        "pytest",
        "-q",
        "apps/api/tests",
        "tests/product",
    )


def phase_ci_verify() -> None:
    """The Git checkout has no private Serving projection or local preview dataset."""
    phase_api_verify()
    run_command("npm", "--prefix", "apps/web", "test")
    # npm run build includes vue-tsc. The image build also compiles the HTML renderer.
    run_command("npm", "--prefix", "apps/web", "run", "build")


def phase_web_verify() -> None:
    run_command("npm", "--prefix", "apps/web", "test")
    run_command("npm", "--prefix", "apps/web", "run", "test:previews")
    run_command("npm", "--prefix", "apps/web", "run", "typecheck")
    run_command("npm", "--prefix", "apps/web", "run", "build")
    run_command("npm", "--prefix", "apps/web", "run", "test:e2e")


def phase_product_verify() -> None:
    phase_api_verify()
    phase_web_verify()


def phase_verify() -> None:
    phase_analysis_verify()
    phase_product_verify()


def create_argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run an Owner-facing CID Insights production phase."
    )
    parser.add_argument(
        "phase",
        type=str.lower,
        choices=["steps", *control_step_ids()],
    )
    parser.add_argument("--step", type=str.lower)
    parser.add_argument("--layer", choices=("analysis", "product"))
    parser.add_argument("--target", choices=PRODUCTION_TARGETS, default="cn")
    parser.add_argument("--json", action="store_true", dest="json_output")
    parser.add_argument("--run-id", default=None)
    parser.add_argument("--release-id")
    parser.add_argument("--job-id")
    parser.add_argument("--limit", type=int, choices=range(1, 10_001))
    parser.add_argument("--batch-count", type=int, choices=range(1, 101), default=1)
    parser.add_argument(
        "--worker-count",
        type=int,
        choices=range(1, MAX_PARALLEL_BACKFILL_RUNS + 1),
        default=1,
    )
    parser.add_argument("--worker-id")
    parser.add_argument("--worker-session", action="append", default=[])
    parser.add_argument("--execute-agent", action="store_true")
    parser.add_argument("--project-id", action="append", default=[])
    parser.add_argument(
        "--report-type",
        choices=("weekly", "monthly", "trend", "quarterly", "topic"),
        default="weekly",
    )
    parser.add_argument("--period-start")
    parser.add_argument("--period-end")
    parser.add_argument("--topic")
    parser.add_argument("--review-note")
    parser.add_argument("--completed-step", default="manual_check")
    parser.add_argument(
        "--outcome",
        choices=("success", "partial", "blocked", "failed"),
        default="success",
    )
    parser.add_argument("--progress-note")
    storage_mode = parser.add_mutually_exclusive_group()
    storage_mode.add_argument("--apply", action="store_true")
    storage_mode.add_argument("--migrate-only", action="store_true")
    return parser


def control_task_type(phase: str) -> str:
    groups = {
        "source_research": {"prepare", "research", "finalize"},
        "project_insight": {
            "backfill",
            "analyze",
            "analyzeloop",
            "desktopanalyze",
            "desktopworkers",
            "desktopworkernext",
            "desktopworkeradvance",
            "desktopworkerpool",
            "review",
            "resumereview",
        },
        "content_quality_refresh": {
            "insightrefresh",
            "insightrefreshresume",
            "insightrefreshstop",
            "insightrefreshsupersede",
            "insightrefreshaudit",
            "insightrefreshprogress",
        },
        "macro_insight": {"macroprepare", "macroresearch", "macrofinalize"},
        "online_delivery": {
            "databasemigrate",
            "databasestatus",
            "submitcurrent",
            "publishonline",
        },
        "ecs_deployment": {
            "ecspreflight",
            "ecsbootstrap",
            "ecstlsconfigure",
            "ecsbuildapi",
            "ecsbuildweb",
            "ecspackage",
            "ecscheck",
            "ecsactivate",
            "ecsbuild",
            "ecsstage",
            "ecsdeploy",
            "ecsdatabasemigrate",
            "ecsstatus",
            "ecssmoke",
        },
        "inspection": {
            "steps",
            "preflight",
            "inspect",
            "status",
            "progress",
            "datacompact",
            "analysisverify",
            "apiverify",
            "civerify",
            "webverify",
            "productverify",
            "verify",
            "preview",
        },
    }
    for task_type, phases in groups.items():
        if phase in phases:
            return f"control.{task_type}"
    return f"control.{phase}"


def control_task_parameters(arguments: argparse.Namespace, run_id: str) -> dict[str, Any]:
    """Return a non-sensitive, stable task identity payload for durable continuation."""
    return {
        "phase": arguments.phase,
        "run_id": run_id,
        "limit": arguments.limit,
        "project_ids": sorted(arguments.project_id or []),
        "worker_count": (
            int(os.environ.get("CID_INSIGHTS_INCREMENTAL_WORKERS", "10"))
            if arguments.phase == "research" and arguments.execute_agent
            else arguments.worker_count
        ),
        "research_deadline": (
            os.environ.get("CID_INSIGHTS_RESEARCH_DEADLINE")
            if arguments.phase == "research"
            else None
        ),
        "batch_count": arguments.batch_count,
        "report_type": arguments.report_type,
        "period_start": arguments.period_start,
        "period_end": arguments.period_end,
        "topic": arguments.topic,
        "target": arguments.target,
        "execute_agent": bool(arguments.execute_agent),
        "apply": bool(arguments.apply),
        "migrate_only": bool(arguments.migrate_only),
    }


def control_task_terminal_status(phase: str, outcome: str) -> str:
    if phase in {"insightrefresh", "insightrefreshresume", "preview"}:
        return "running"
    if phase == "insightrefreshstop":
        return "stopping"
    if phase == "insightrefreshsupersede":
        return "superseded"
    if phase == "insightrefreshaudit" and outcome == "failed":
        return "attention"
    return "complete"


def control_phase_checkpoint_mutator(
    phase: str,
    *,
    outcome: str,
) -> Callable[[dict[str, Any]], dict[str, Any]]:
    """Build the generic phase cursor persisted for every control task type."""

    def mutate(checkpoint: dict[str, Any]) -> dict[str, Any]:
        completed = checkpoint.get("completed_phases", [])
        if not isinstance(completed, list):
            completed = []
        if outcome == "success" and phase not in completed:
            completed.append(phase)
        checkpoint["completed_phases"] = completed
        checkpoint["last_phase"] = phase
        checkpoint["last_outcome"] = outcome
        checkpoint["last_checkpoint_at"] = _utc_timestamp()
        return checkpoint

    return mutate


def main() -> int:
    arguments = create_argument_parser().parse_args()
    # Every control-plane startup reconciles program-owned children before doing
    # anything else. This makes crash/reboot recovery a program invariant instead
    # of an operator or Agent memory requirement.
    reap_orphaned_managed_processes()
    release_actions = {
        "ecsbuildapi": "build-api",
        "ecsbuildweb": "build-web",
        "ecspackage": "package",
        "ecscheck": "check",
        "ecsactivate": "activate",
        "ecsbuild": "build",
        "ecsstage": "stage",
    }
    if arguments.release_id is not None and arguments.phase not in {*release_actions, "ecssmoke"}:
        raise ControlPlaneError("--release-id requires a release phase. Use EcsActivate.")
    if arguments.phase in release_actions or arguments.release_id is not None:
        if arguments.release_id is None and arguments.phase == "ecsbuild":
            arguments.release_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ-cn")
        if arguments.release_id is None and arguments.phase != "ecsstage":
            raise ControlPlaneError("This release phase requires --release-id.")
        if arguments.release_id is not None:
            if arguments.run_id or not re.fullmatch(
                r"[A-Za-z0-9][A-Za-z0-9_-]{0,60}-cn", arguments.release_id
            ):
                raise ControlPlaneError("Use a valid --release-id ending in -cn without --run-id.")
            arguments.run_id = arguments.release_id
    if arguments.phase == "steps":
        task_type = control_task_type(arguments.phase)
        update_task_progress(
            task_type=task_type,
            scope_id=arguments.step or "catalog",
            phase="steps",
            status="running",
            parameters={
                "step": arguments.step,
                "layer": arguments.layer,
                "json": bool(arguments.json_output),
            },
            message="Loaded the durable control task marker before inspecting steps.",
        )
        phase_steps(arguments.step, arguments.json_output, arguments.layer)
        update_task_progress(
            task_type=task_type,
            scope_id=arguments.step or "catalog",
            phase="steps",
            status="complete",
            message="Control step inspection completed.",
        )
        return 0
    if arguments.step is not None or arguments.layer is not None or arguments.json_output:
        raise ControlPlaneError("--step, --layer, and --json are only valid with the Steps phase.")

    run_id = resumable_control_run_id(arguments)
    if arguments.phase in {"macroresearch", "macrofinalize"} and run_id is None:
        raise ControlPlaneError("MacroResearch and MacroFinalize require --run-id.")
    if run_id is None:
        from datetime import date

        run_id = date.today().isoformat()
    if (
        arguments.phase
        in {
            "insightrefreshresume",
            "insightrefreshstop",
            "insightrefreshsupersede",
            "insightrefreshaudit",
        }
        and not arguments.run_id
    ):
        raise ControlPlaneError(
            "InsightRefreshResume, InsightRefreshStop, InsightRefreshSupersede, and "
            "InsightRefreshAudit require "
            "--run-id."
        )
    if arguments.execute_agent and arguments.phase not in {
        "research",
        "analyze",
        "analyzeloop",
        "macroresearch",
    }:
        raise ControlPlaneError(
            "--execute-agent is only valid with Research, Analyze, AnalyzeLoop, or MacroResearch."
        )
    if arguments.phase == "analyzeloop" and not arguments.execute_agent:
        raise ControlPlaneError(
            "AnalyzeLoop requires --execute-agent; use DesktopAnalyze for ChatGPT Desktop."
        )
    if arguments.project_id and arguments.phase != "analyze":
        raise ControlPlaneError("--project-id is only valid with the Analyze phase.")
    if arguments.job_id is not None and arguments.phase != "resumereview":
        raise ControlPlaneError("--job-id is only valid with ResumeReview.")
    if arguments.phase == "resumereview" and (
        arguments.job_id is None or arguments.review_note is None
    ):
        raise ControlPlaneError("ResumeReview requires --job-id and --review-note.")
    if arguments.batch_count != 1 and arguments.phase not in {
        "analyzeloop",
        "desktopanalyze",
    }:
        raise ControlPlaneError("--batch-count is only valid with AnalyzeLoop or DesktopAnalyze.")
    if arguments.worker_count != 1 and arguments.phase not in {
        "desktopworkers",
        "insightrefresh",
    }:
        raise ControlPlaneError(
            "--worker-count is only valid with DesktopWorkers or InsightRefresh."
        )
    desktop_worker_phases = {"desktopworkeradvance", "desktopworkernext"}
    if arguments.worker_id is not None and arguments.phase not in desktop_worker_phases:
        raise ControlPlaneError(
            "--worker-id is only valid with DesktopWorkerAdvance or DesktopWorkerNext."
        )
    if arguments.phase in desktop_worker_phases and arguments.worker_id is None:
        raise ControlPlaneError("DesktopWorkerAdvance and DesktopWorkerNext require --worker-id.")
    if arguments.worker_session and arguments.phase != "desktopworkerpool":
        raise ControlPlaneError("--worker-session is only valid with DesktopWorkerPool.")
    if arguments.apply and arguments.phase != "datacompact":
        raise ControlPlaneError("--apply is only valid with DataCompact.")
    if arguments.migrate_only and arguments.phase != "datacompact":
        raise ControlPlaneError("--migrate-only is only valid with DataCompact.")
    progress_arguments_used = (
        arguments.completed_step != "manual_check"
        or arguments.outcome != "success"
        or arguments.progress_note is not None
    )
    if progress_arguments_used and arguments.phase not in {
        "progress",
        "insightrefreshprogress",
        "insightrefreshaudit",
    }:
        raise ControlPlaneError(
            "--completed-step, --outcome, and --progress-note are only valid with "
            "Progress, InsightRefreshProgress, or InsightRefreshAudit."
        )

    schedule = json.loads(SCHEDULE_PATH.read_text(encoding="utf-8"))
    validate_scheduled_model_policies(schedule)
    configured_limit = schedule["research_budget_per_cycle"]
    if not isinstance(configured_limit, int) or configured_limit < 1:
        raise ControlPlaneError(
            "config/schedules/daily.json must define a positive research_budget_per_cycle."
        )
    selection_strategy = schedule["automatic_backfill"]["selection_strategy"]
    if selection_strategy not in {"recent_first", "stable_sample", "trend_balanced"}:
        raise ControlPlaneError(
            "config/schedules/daily.json defines an unsupported automatic "
            "backfill selection strategy."
        )
    limit = arguments.limit or configured_limit

    phases = {
        "preflight": lambda: run_pipeline("inspect-production-readiness"),
        "inspect": lambda: run_pipeline("inspect-runs", "--active-only"),
        "status": phase_status,
        "datacompact": lambda: phase_data_compact(
            apply=arguments.apply, migrate_only=arguments.migrate_only
        ),
        "progress": lambda: phase_progress(
            completed_step=arguments.completed_step,
            run_id=arguments.run_id,
            outcome=arguments.outcome,
            progress_note=arguments.progress_note,
        ),
        "insightrefreshprogress": lambda: phase_insight_refresh_progress(
            run_id=arguments.run_id,
            completed_step=arguments.completed_step,
            outcome=arguments.outcome,
            progress_note=arguments.progress_note,
        ),
        "review": phase_review,
        "resumereview": lambda: phase_resume_review(
            run_id, arguments.job_id, arguments.review_note
        ),
        "prepare": lambda: phase_prepare(run_id),
        "research": lambda: phase_research(run_id, limit, arguments.execute_agent),
        "backfill": lambda: phase_backfill(run_id, limit, selection_strategy),
        "analyze": lambda: phase_analyze(
            run_id=run_id,
            limit=limit,
            project_ids=arguments.project_id,
            execute_agent=arguments.execute_agent,
            selection_strategy=selection_strategy,
        ),
        "analyzeloop": lambda: phase_analyze_loop(
            run_id=run_id,
            limit=limit,
            batch_count=arguments.batch_count,
            selection_strategy=selection_strategy,
        ),
        "desktopanalyze": lambda: phase_desktop_analyze(
            run_id=run_id,
            limit=limit,
            batch_count=arguments.batch_count,
        ),
        "desktopworkers": lambda: phase_desktop_workers(
            run_id=run_id,
            worker_count=arguments.worker_count,
            total_project_count=(
                arguments.limit if arguments.limit is not None else arguments.worker_count
            ),
            selection_strategy=selection_strategy,
        ),
        "insightrefresh": lambda: phase_insight_refresh(
            run_id=run_id,
            worker_count=arguments.worker_count,
            total_project_count=arguments.limit,
        ),
        "insightrefreshresume": lambda: launch_insight_refresh_supervisor(run_id),
        "insightrefreshstop": lambda: request_insight_refresh_supervisor_stop(run_id),
        "insightrefreshsupersede": lambda: supersede_stopped_insight_refresh_campaign(run_id),
        "insightrefreshaudit": lambda: record_insight_refresh_semantic_audit(
            run_id=run_id,
            outcome=arguments.outcome,
            note=arguments.progress_note,
        ),
        "desktopworkernext": lambda: phase_desktop_worker_next(
            run_id=run_id,
            worker_id=arguments.worker_id,
            selection_strategy=selection_strategy,
        ),
        "desktopworkeradvance": lambda: phase_desktop_worker_advance(
            run_id=run_id,
            worker_id=arguments.worker_id,
            selection_strategy=selection_strategy,
        ),
        "desktopworkerpool": lambda: phase_desktop_worker_pool(arguments.worker_session),
        "finalize": lambda: phase_finalize(run_id),
        "compile": phase_compile,
        "macroprepare": lambda: phase_macro_prepare(
            report_type=arguments.report_type,
            period_start=arguments.period_start,
            period_end=arguments.period_end,
            topic=arguments.topic,
        ),
        "macroresearch": lambda: phase_macro_research(
            run_id,
            arguments.execute_agent,
        ),
        "macrofinalize": lambda: phase_macro_finalize(run_id),
        "databasemigrate": lambda: run_deployment("migrate", arguments.target),
        "databasestatus": lambda: run_deployment("database-status", arguments.target),
        "submitcurrent": lambda: phase_submit_current(arguments.target),
        "publishonline": lambda: phase_publish_online(arguments.target),
        "ecspreflight": lambda: run_deployment("preflight", arguments.target),
        "ecsbootstrap": lambda: run_deployment("bootstrap", arguments.target),
        "ecstlsconfigure": lambda: run_deployment("configure-tls", arguments.target),
        **{
            name: lambda action=action: run_deployment(
                action, arguments.target, arguments.release_id
            )
            for name, action in release_actions.items()
        },
        "ecsdeploy": lambda: run_deployment("deploy", arguments.target),
        "ecsdatabasemigrate": lambda: run_deployment("migrate", arguments.target),
        "ecsstatus": lambda: run_deployment("status", arguments.target),
        "ecssmoke": lambda: phase_ecs_smoke(arguments.target, arguments.release_id),
        "analysisverify": phase_analysis_verify,
        "apiverify": phase_api_verify,
        "civerify": phase_ci_verify,
        "webverify": phase_web_verify,
        "productverify": phase_product_verify,
        "verify": phase_verify,
        "preview": lambda: run_command(
            "npm",
            "--prefix",
            "apps/web",
            "run",
            "dev",
            "--",
            "--host",
            "127.0.0.1",
        ),
    }
    catalog_step_ids = set(control_step_ids())
    implemented_step_ids = set(phases)
    if catalog_step_ids != implemented_step_ids:
        missing_implementations = sorted(catalog_step_ids - implemented_step_ids)
        undocumented_implementations = sorted(implemented_step_ids - catalog_step_ids)
        raise ControlPlaneError(
            "Control step catalog and implementations differ. "
            f"Missing implementations: {missing_implementations}; "
            f"undocumented implementations: {undocumented_implementations}."
        )
    task_type = control_task_type(arguments.phase)
    scope_id = run_id
    task_parameters = control_task_parameters(arguments, run_id)
    update_task_progress(
        task_type=task_type,
        scope_id=scope_id,
        phase=arguments.phase,
        status="running",
        parameters=task_parameters,
        message="Loaded durable task progress before executing the control phase.",
    )
    try:
        phases[arguments.phase]()
    except ResearchDeadlineReached as error:
        update_task_progress(
            task_type=task_type,
            scope_id=scope_id,
            phase=arguments.phase,
            status="stopped",
            parameters=task_parameters,
            checkpoint_mutator=control_phase_checkpoint_mutator(arguments.phase, outcome="stopped"),
            message=str(error),
        )
        raise
    except Exception as error:
        update_task_progress(
            task_type=task_type,
            scope_id=scope_id,
            phase=arguments.phase,
            status="attention",
            parameters=task_parameters,
            checkpoint_mutator=control_phase_checkpoint_mutator(
                arguments.phase,
                outcome="failed",
            ),
            message=str(error)[:500],
        )
        raise
    update_task_progress(
        task_type=task_type,
        scope_id=scope_id,
        phase=arguments.phase,
        status=control_task_terminal_status(arguments.phase, arguments.outcome),
        parameters=task_parameters,
        checkpoint_mutator=control_phase_checkpoint_mutator(
            arguments.phase,
            outcome=arguments.outcome,
        ),
        message="Control phase returned successfully; durable progress was preserved.",
    )
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (
        ControlPlaneError,
        subprocess.CalledProcessError,
        json.JSONDecodeError,
    ) as error:
        print(f"CID Insights control error: {error}", file=sys.stderr)
        raise SystemExit(1) from error

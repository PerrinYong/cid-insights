"""Cross-platform owner control plane for CID Insights."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import FIRST_COMPLETED, Future, ThreadPoolExecutor, wait
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPOSITORY_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPOSITORY_ROOT / "pipeline/src"))

from cid_insights.analysis_catalog import (  # noqa: E402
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
from cid_insights.contracts.files import analysis_bundle_sha256, load_analysis_bundle  # noqa: E402
from cid_insights.contracts.source import ParsedSourceSnapshot  # noqa: E402
from cid_insights.model_policy import (  # noqa: E402
    MACRO_INSIGHT_MODEL_POLICY,
    PROJECT_INSIGHT_MODEL_POLICY,
)
from cid_insights.quality import load_quality_policy  # noqa: E402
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
CAMPAIGN_SUPERSESSION_FILENAME = "campaign-supersession.json"
AGENT_SUMMARY_PATH = REPOSITORY_ROOT / "data/owner/agent-last-message.md"
MACRO_AGENT_SUMMARY_PATH = REPOSITORY_ROOT / "data/owner/macro-agent-last-message.md"
DEPLOYMENT_CONTROL_PATH = REPOSITORY_ROOT / "scripts/deployment.py"
LOCAL_PRODUCTION_ENV_PATH = REPOSITORY_ROOT / ".local/production.env"
QUALITY_POLICY_PATH = REPOSITORY_ROOT / "config/quality/defaults.json"
MAX_PARALLEL_BACKFILL_RUNS = 20
INSIGHT_REFRESH_CHECKPOINT_SIZE = 200
INSIGHT_REFRESH_HEARTBEAT_SECONDS = 30
INSIGHT_REFRESH_CODEX_TIMEOUT_SECONDS = 130 * 60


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
        "--limit": "-Limit",
        "--topic": "-Topic",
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


def phase_steps(step_id: str | None, json_output: bool) -> None:
    catalog = load_control_steps()
    selected = catalog["steps"]
    if step_id is not None:
        selected = [step for step in selected if step["id"] == step_id]
        if not selected:
            raise ControlPlaneError(f"Unknown control step: {step_id}")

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
        print("CID Insights control steps:")
        for step in selected:
            print(f"- {step['id']:<16} [{step['execution']}] {step['purpose']}")
        print("\nUse Steps -Step <id> for the command and Prompt path.")
        return

    step = selected[0]
    print(f"Step: {step['id']}")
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
    path.parent.mkdir(parents=True, exist_ok=True)
    ledger["updated_at"] = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    temporary_path = path.with_suffix(path.suffix + ".tmp")
    temporary_path.write_text(
        json.dumps(ledger, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    temporary_path.replace(path)


def submit_if_unconfirmed(
    *,
    submission_kind: str,
    resource_path: Path,
    idempotency_key: str,
    content_fingerprint: str,
    ledger: dict[str, Any],
) -> bool:
    """Submit one exact asset unless this API target already acknowledged it."""
    api_target = os.environ["CID_API_BASE_URL"].rstrip("/")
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


def run_deployment(action: str) -> None:
    run_command("uv", "run", "python", str(DEPLOYMENT_CONTROL_PATH), action)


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


def run_pipeline(*arguments: str) -> None:
    run_command("uv", "run", "python", "-m", "cid_insights", *arguments)


def read_pipeline_json(*arguments: str) -> dict[str, Any]:
    return read_command_json("uv", "run", "python", "-m", "cid_insights", *arguments)


def read_pipeline_text(*arguments: str) -> str:
    return read_command_text("uv", "run", "python", "-m", "cid_insights", *arguments)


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


def collect_macro_progress() -> dict[str, Any]:
    jobs = []
    for job_path in sorted((REPOSITORY_ROOT / "data/macro-runs").glob("*/macro-insight-job.json")):
        job = load_json_file(job_path)
        if job is not None:
            jobs.append(job)

    reports = []
    for report_path in sorted(
        (REPOSITORY_ROOT / "data/macro-insights").glob("*/macro-insight.json")
    ):
        report = load_json_file(report_path)
        if report is None:
            continue
        reports.append(
            {
                "report_id": report.get("report_id"),
                "report_type": report.get("report_type"),
                "period_start": report.get("period_start"),
                "period_end": report.get("period_end"),
                "data_version": report.get("data_version"),
                "generated_at": report.get("generated_at"),
                "validation_status": report.get("validation_status", "legacy_unvalidated"),
            }
        )

    promoted_report_ids = {report.get("report_id") for report in reports}
    pending_validation_count = 0
    for output_path in sorted(
        (REPOSITORY_ROOT / "data/macro-runs").glob("*/output/macro-insight.json")
    ):
        output = load_json_file(output_path)
        if (
            output is not None
            and output.get("validation_status") == "pending_validation"
            and output.get("report_id") not in promoted_report_ids
        ):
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
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {"schema_version": "1.0", "events": events[-10:]}
    temporary_path = path.with_suffix(path.suffix + ".tmp")
    temporary_path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    temporary_path.replace(path)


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


def phase_insight_refresh_progress(
    *,
    run_id: str | None,
    completed_step: str,
    outcome: str,
    progress_note: str | None,
) -> None:
    """Write a fixed-length progress document for the current refresh campaign."""
    campaign_path = desktop_campaign_path(run_id.removeprefix("backfill-")) if run_id else None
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
    remaining_dispatch_count = max(campaign_total - dispatched_count, 0)
    active_count = sum(
        count
        for status, count in status_counts.items()
        if status not in {"promoted", "review", "failed", "unknown"}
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
        f"- Worker 配置：{campaign.get('worker_count', 0) if campaign else 0} / 20",
        f"- 执行面：`{execution_surface}`",
        f"- 自动监督进程：{supervisor_status}（PID {supervisor_pid}）",
        f"- Pilot 语义审计：`{semantic_audit_status}`",
        f"- Campaign 目标：{campaign_total:,}",
        f"- 已分配：{dispatched_count:,}",
        f"- 已晋级：{promoted_count:,}",
        f"- 活动中：{active_count:,}",
        f"- 待分配：{remaining_dispatch_count:,}",
        f"- Review：{status_counts.get('review', 0):,}",
        f"- Failed：{status_counts.get('failed', 0):,}",
        "",
        "## 执行原则",
        "",
        "- 固定运行 20 个程序 Worker 槽；任一项目完成后立即 Finalize 并补位。",
        "- Campaign 启动时一次冻结项目和 pre-refresh baseline；单项补位只检查本项目正式目录。",
        "- Campaign/Run ID 只用于恢复和审计；当前方案、程序类型和字段不编码试跑轮次。",
        (
            "- 每 200 个晋级结果执行 Status 与 Main Session 语义抽读；循环中不 Compile、"
            "不发布、不部署。"
        ),
        (
            "- 程序校验格式、ID、Evidence、Taxonomy 与关系；自然语言具体性、真实性和表达"
            "质量由 Prompt、Worker 自检及 Main Session 阅读负责。"
        ),
        (
            "- Pilot 在 Main Session 语义审计通过前保持当前目录隔离；程序只记录审计决定，"
            "不自行判断语义。"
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
                "- Pilot 必须 40/40 晋级，并由 Main Session 逐项确认语言、项目信息、"
                "证据边界和句式多样性。"
            ),
            "- 逐项与跨项目审计通过后必须执行 InsightRefreshAudit，才解除 Pilot 当前目录隔离。",
            "- 任一系统性缺陷先更新 Prompt/流程并重跑 Pilot；不得带缺陷进入全量 Campaign。",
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
        projects.append(
            {
                "project_id": project_id,
                "project_name": record.project_name,
                "developer_name": record.developer_name,
                "analysis_status": "approved" if current_bundle is not None else "pending",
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
    print(f"Pending Insight: {len(projects) - approved_count}")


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


def phase_data_compact(*, apply: bool) -> None:
    arguments = [
        "compact-data",
        "--repository-root",
        ".",
        "--quality-policy",
        "config/quality/defaults.json",
    ]
    if apply:
        arguments.append("--apply")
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
        raise ControlPlaneError(
            "A new daily run is not safe. Run Inspect and resolve the active run or operator issue."
        )
    run_pipeline(
        "prepare-run",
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
    path.parent.mkdir(parents=True, exist_ok=True)
    campaign["updated_at"] = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    temporary_path = path.with_suffix(path.suffix + ".tmp")
    temporary_path.write_text(
        json.dumps(campaign, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    temporary_path.replace(path)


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
) -> None:
    executable = shutil.which("codex")
    if executable is None:
        raise ControlPlaneError(
            "Codex CLI is unavailable. Install or expose 'codex', then retry; "
            f"the generated shared research Prompt remains at {handoff_path}."
        )
    arguments = [
        executable,
        "exec",
        "--cd",
        str(REPOSITORY_ROOT),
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
    if ephemeral:
        arguments.append("--ephemeral")
    if events_path is not None:
        arguments.append("--json")
    arguments.append("-")
    run_options: dict[str, Any] = {
        "cwd": REPOSITORY_ROOT,
        "input": handoff_path.read_text(encoding="utf-8"),
        "text": True,
        "encoding": "utf-8",
        "env": environment,
        "check": True,
    }
    output_file = None
    error_file = None
    try:
        if events_path is not None:
            events_path.parent.mkdir(parents=True, exist_ok=True)
            output_file = events_path.open("w", encoding="utf-8")
            run_options["stdout"] = output_file
            run_options["timeout"] = INSIGHT_REFRESH_CODEX_TIMEOUT_SECONDS
        if error_log_path is not None:
            error_log_path.parent.mkdir(parents=True, exist_ok=True)
            error_file = error_log_path.open("w", encoding="utf-8")
            run_options["stderr"] = error_file
        subprocess.run(arguments, **run_options)
    finally:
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
    pending_jobs = [path for path in pending_directory.iterdir() if path.is_dir()]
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
    run_codex_research(
        handoff_path,
        environment=environment,
        agent_summary_path=summary_path,
        events_path=run_directory / "codex-events.jsonl",
        error_log_path=run_directory / "codex-stderr.log",
        ephemeral=True,
        update_latest_alias=False,
        announce_manual_finalize=False,
    )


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
    executable = shutil.which("codex")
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


def phase_research(run_id: str, limit: int, execute_agent: bool) -> None:
    run_directory = REPOSITORY_ROOT / "data/runs" / run_id
    if not run_directory.is_dir():
        raise ControlPlaneError(f"Run directory does not exist: {run_directory}")
    pending_directory = run_directory / "jobs/pending"
    pending_jobs = [path for path in pending_directory.iterdir() if path.is_dir()]
    if not pending_jobs:
        raise ControlPlaneError(f"Run '{run_id}' has no pending Insight jobs.")

    owner_directory = REPOSITORY_ROOT / "data/owner"
    owner_directory.mkdir(parents=True, exist_ok=True)
    research_limit = min(limit, len(pending_jobs))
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
    environment = research_launch_environment(
        run_id=run_id,
        research_limit=research_limit,
        execution_surface=execution_surface,
        handoff_path=scoped_handoff_path,
        agent_summary_path=scoped_summary_path,
    )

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
        run_codex_research(
            scoped_handoff_path,
            environment=environment,
            agent_summary_path=scoped_summary_path,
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
            content_refresh_execution_contract_fingerprint()
            if campaign_type == "content_quality_refresh"
            else None
        ),
        "model": PROJECT_INSIGHT_MODEL_POLICY.model,
        "reasoning_effort": PROJECT_INSIGHT_MODEL_POLICY.reasoning_effort,
        "service_tier": PROJECT_INSIGHT_MODEL_POLICY.service_tier,
        "assignments": [],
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


def dispatch_desktop_worker_assignment(
    *,
    campaign: dict[str, Any],
    worker_id: str,
    worker_pool: dict[str, dict[str, str]],
) -> dict[str, Any] | None:
    """Reserve one unique project for an idle Worker and append it to the campaign."""
    if campaign["dispatched_count"] >= campaign["total_project_count"]:
        return None
    sequence = campaign["dispatched_count"] + 1
    item_run_id = f"{campaign['run_id_prefix']}-{worker_id}-item-{sequence:04d}"
    if campaign.get("campaign_type") == "content_quality_refresh":
        refresh_targets = campaign.get("refresh_targets", [])
        refresh_target = (
            refresh_targets[sequence - 1]
            if len(refresh_targets) >= sequence
            else {
                "project_id": campaign["target_project_ids"][sequence - 1],
            }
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
    job = json.loads((job_directories[0] / "analysis-job.json").read_text(encoding="utf-8"))
    project_id = job["project_id"]
    if any(item["project_id"] == project_id for item in campaign["assignments"]):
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
    }
    campaign["assignments"].append(assignment)
    campaign["dispatched_count"] = sequence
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


def content_refresh_execution_contract_fingerprint() -> str:
    """Hash every executable or declarative input that may change Worker results."""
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
    digest = hashlib.sha256()
    for path in sorted(explicit_paths | discovered_paths):
        if not path.is_file():
            raise ControlPlaneError(f"Content refresh execution contract is missing: {path}")
        relative_path = path.relative_to(REPOSITORY_ROOT).as_posix()
        digest.update(relative_path.encode("utf-8"))
        digest.update(b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()


def content_quality_refresh_campaign_targets() -> list[dict[str, str]]:
    """Freeze refresh targets and stable prior paths with two corpus scans per campaign."""
    baseline_path = REPOSITORY_ROOT / "data/current/source-snapshot.json"
    if not baseline_path.is_file():
        raise ControlPlaneError("Content quality refresh requires the current source baseline.")
    baseline = ParsedSourceSnapshot.model_validate_json(baseline_path.read_text(encoding="utf-8"))
    records = representative_source_records(baseline)
    analyses = load_latest_eligible_analysis_bundles(
        REPOSITORY_ROOT / "data/analysis-artifacts",
        load_quality_policy(QUALITY_POLICY_PATH),
    )
    refresh_baselines = load_content_quality_refresh_baseline_directories(
        REPOSITORY_ROOT / "data/analysis-artifacts",
        load_quality_policy(QUALITY_POLICY_PATH),
    )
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
        if bundle.run.prompt_version != PROJECT_INSIGHT_PROMPT_VERSION:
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
        phase_finalize(worker_assignments[-1]["run_id"])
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
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = path.with_suffix(path.suffix + ".tmp")
    temporary_path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    temporary_path.replace(path)


def process_is_running(pid: int | None) -> bool:
    if not isinstance(pid, int) or pid <= 0:
        return False
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    return True


def refreeze_unstarted_content_refresh_contract(campaign: dict[str, Any]) -> None:
    """Refresh a failed-to-launch campaign only when no LLM Attempt has started."""
    expected = campaign.get("execution_contract_sha256")
    current = content_refresh_execution_contract_fingerprint()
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
        message="Starting 20-slot automatic Codex Worker supervisor.",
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
    print(f"Graceful stop requested: {stop_path.resolve()}")


def supersede_stopped_insight_refresh_campaign(run_id: str) -> None:
    """Release unfinished project reservations after a stopped execution contract is replaced."""
    run_id_prefix = run_id.removeprefix("backfill-")
    campaign = load_desktop_campaign(run_id_prefix)
    if campaign.get("campaign_type") != "content_quality_refresh":
        raise ControlPlaneError("Only a content quality refresh Campaign can be superseded.")
    supervisor_state = load_json_file(insight_refresh_supervisor_state_path(run_id_prefix)) or {}
    supervisor_status = supervisor_state.get("status")
    supervisor_pid = supervisor_state.get("pid")
    if supervisor_status in {"launching", "running", "stopping"} and process_is_running(
        supervisor_pid
    ):
        raise ControlPlaneError(
            "Stop the Insight refresh supervisor and wait for it to exit before superseding."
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
        temporary_path = marker_path.with_suffix(".tmp")
        temporary_path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        temporary_path.replace(marker_path)
        marked_count += 1

    campaign["superseded_at"] = superseded_at
    campaign["supersession_reason"] = "execution_contract_superseded"
    save_desktop_campaign(campaign)
    print(
        f"Superseded Campaign {run_id_prefix}: released {marked_count} unfinished "
        f"reservations ({orphan_count} orphan Runs); preserved "
        f"{skipped_completed_count} completed Runs."
    )


def record_insight_refresh_semantic_audit(*, run_id: str, outcome: str, note: str | None) -> None:
    """Record the Main Agent's semantic Pilot audit without pretending to compute it."""
    if outcome not in {"success", "failed"}:
        raise ControlPlaneError("InsightRefreshAudit outcome must be success or failed.")
    run_id_prefix = run_id.removeprefix("backfill-")
    campaign = load_desktop_campaign(run_id_prefix)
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


def _campaign_promoted_count(campaign: dict[str, Any]) -> int:
    return sum(
        _refresh_assignment_status(assignment) == "promoted"
        for assignment in campaign["assignments"]
    )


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
    """Continuously refill 20 Codex slots; Main Session only supervises checkpoints."""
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
    if content_refresh_execution_contract_fingerprint() != expected_contract_sha256:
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
        return content_refresh_execution_contract_fingerprint() != expected_contract_sha256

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
        future = executor.submit(run_automated_codex_assignment, assignment)
        futures[future] = assignment

    def refill_finished_worker(worker_id: str) -> dict[str, Any] | None:
        nonlocal campaign
        with desktop_campaign_claim_lock(run_id_prefix):
            refill_desktop_worker(
                run_id_prefix=run_id_prefix,
                worker_id=worker_id,
                selection_strategy=campaign["selection_strategy"],
            )
        campaign = load_desktop_campaign(run_id_prefix)
        return _latest_worker_assignment(campaign, worker_id)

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
                except (ControlPlaneError, OSError) as error:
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
                assignment = refill_finished_worker(worker_id)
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
                worker_states[worker_id] = _worker_state(
                    assignment,
                    status="attention",
                    message=f"Run requires {action!r} before automatic execution can continue.",
                )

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
                        worker_states[worker_id] = _worker_state(
                            assignment,
                            status="attention",
                            message=f"Codex process failed; run action is {action!r}: {error}",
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
                        worker_states[worker_id] = _worker_state(
                            assignment,
                            status="attention",
                            message=(
                                "Codex exited without a validation-ready bundle; automatic "
                                f"retry stopped after {retry_count} retry decision(s)."
                            ),
                            retry_count=retry_count,
                        )
                    continue

                try:
                    contract_changed = execution_contract_changed()
                    if contract_changed:
                        stop_for_contract_change()
                    if stop_path.exists():
                        phase_finalize(assignment["run_id"])
                    else:
                        phase_desktop_worker_advance(
                            run_id=run_id_prefix,
                            worker_id=worker_id,
                            selection_strategy=campaign["selection_strategy"],
                        )
                except (ControlPlaneError, subprocess.CalledProcessError, ValueError) as error:
                    worker_states[worker_id] = _worker_state(
                        assignment,
                        status="attention",
                        message=f"Finalize/refill stopped: {error}",
                    )
                    continue

                campaign = load_desktop_campaign(run_id_prefix)
                promoted_count = _campaign_promoted_count(campaign)
                checkpoint = (
                    promoted_count // INSIGHT_REFRESH_CHECKPOINT_SIZE
                ) * INSIGHT_REFRESH_CHECKPOINT_SIZE
                if checkpoint > last_checkpoint:
                    last_checkpoint = checkpoint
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
    attention_count = sum(state["status"] == "attention" for state in worker_states.values())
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
    update_state(final_status, note)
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
    if worker_count != MAX_PARALLEL_BACKFILL_RUNS:
        raise ControlPlaneError("InsightRefresh requires exactly 20 automatic Worker slots.")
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
    campaign["semantic_audit_required"] = bool(
        total_project_count == 40 and "pilot" in run_id.lower()
    )
    campaign["semantic_audit_status"] = (
        "pending" if campaign["semantic_audit_required"] else "not_required"
    )
    save_desktop_campaign(campaign)
    launch_insight_refresh_supervisor(run_id)
    phase_insight_refresh_progress(
        run_id=run_id,
        completed_step="AutomatedWorkerStart",
        outcome="success",
        progress_note=(
            "已启动 20 槽程序 Worker；单项目独立 Codex 上下文，完成后自动 Finalize 并立即补位。"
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
        if inspect_active_run(current_run_id) is not None:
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


def phase_finalize(run_id: str) -> None:
    run_directory = f"data/runs/{run_id}"
    if not (REPOSITORY_ROOT / run_directory).is_dir():
        raise ControlPlaneError(f"Run directory does not exist: {run_directory}")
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


def phase_ecs_smoke() -> None:
    """Exercise the deployed read product and unauthenticated write boundary."""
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
    run_command("npm", "--prefix", "apps/web", "run", "test:e2e:deployed")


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


def phase_submit_current() -> None:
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
    analyses: list[tuple[Any, Path]] = []
    skipped_analysis_count = 0
    for analysis_path in (REPOSITORY_ROOT / "data/analysis-artifacts").glob(
        "*/*/project-analysis.json"
    ):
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
        analyses.append((bundle.analysis, analysis_path))
    analyses.sort(
        key=lambda item: (
            item[0].project_id,
            item[0].analyzed_at,
            item[0].analysis_id,
        )
    )
    confirmed_analysis_count = 0
    for analysis, analysis_path in analyses:
        bundle_fingerprint = analysis_bundle_sha256(analysis_path.parent)
        if bundle_fingerprint is None:
            raise ControlPlaneError(f"Cannot fingerprint analysis bundle: {analysis_path.parent}")
        uploaded = submit_if_unconfirmed(
            submission_kind="project-insight",
            resource_path=analysis_path.parent,
            idempotency_key=analysis.analysis_id,
            content_fingerprint=bundle_fingerprint,
            ledger=ledger,
        )
        submitted_count += int(uploaded)
        confirmed_asset_count += int(not uploaded)
        confirmed_analysis_count += int(not uploaded)
    print(
        f"Submitted {submitted_count} changed assets; skipped {confirmed_asset_count} locally "
        f"confirmed assets, including {confirmed_analysis_count} project insight versions; "
        f"considered {len(analyses)} eligible versions and "
        f"skipped {skipped_analysis_count} below the publication policy. "
        "Analytics, reports, and the Web Release were not published."
    )


def phase_publish_online() -> None:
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


def phase_verify() -> None:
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
        "apps/api/src",
        "apps/api/tests",
        "scripts/cid_insights.py",
        "scripts/deployment.py",
    )
    run_command(
        "uv",
        "run",
        "ruff",
        "format",
        "--check",
        "pipeline/src",
        "pipeline/tests",
        "apps/api/src",
        "apps/api/tests",
        "scripts/cid_insights.py",
        "scripts/deployment.py",
    )
    run_command("uv", "run", "python", "-m", "pytest", "-q")
    run_command("npm", "--prefix", "apps/web", "test")
    run_command("npm", "--prefix", "apps/web", "run", "test:previews")
    run_command("npm", "--prefix", "apps/web", "run", "typecheck")
    run_command("npm", "--prefix", "apps/web", "run", "build")
    run_command("npm", "--prefix", "apps/web", "run", "test:e2e")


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
    parser.add_argument("--json", action="store_true", dest="json_output")
    parser.add_argument("--run-id", default=None)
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
    parser.add_argument("--apply", action="store_true")
    return parser


def main() -> int:
    arguments = create_argument_parser().parse_args()
    if arguments.phase == "steps":
        phase_steps(arguments.step, arguments.json_output)
        return 0
    if arguments.step is not None or arguments.json_output:
        raise ControlPlaneError("--step and --json are only valid with the Steps phase.")

    run_id = arguments.run_id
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
        "datacompact": lambda: phase_data_compact(apply=arguments.apply),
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
        "databasemigrate": lambda: run_deployment("migrate"),
        "databasestatus": lambda: run_deployment("database-status"),
        "submitcurrent": phase_submit_current,
        "publishonline": phase_publish_online,
        "ecspreflight": lambda: run_deployment("preflight"),
        "ecsbootstrap": lambda: run_deployment("bootstrap"),
        "ecsstage": lambda: run_deployment("stage"),
        "ecsdeploy": lambda: run_deployment("deploy"),
        "ecsdatabasemigrate": lambda: run_deployment("migrate"),
        "ecsstatus": lambda: run_deployment("status"),
        "ecssmoke": phase_ecs_smoke,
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
    phases[arguments.phase]()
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

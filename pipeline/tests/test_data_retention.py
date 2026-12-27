from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest
from cid_insights.data_retention import (
    _add_deletion,
    _completed_macro_workspaces,
    _completed_run,
    _pending_campaign_closure,
    compact_repository_data,
)


def _write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload), encoding="utf-8")


def test_superseded_campaign_is_not_protected_by_stale_pending_audit(
    tmp_path: Path,
) -> None:
    campaign_id = "content-quality-refresh-pilot-old"
    _write_json(
        tmp_path / "data/owner/desktop-worker-campaigns" / f"{campaign_id}.json",
        {
            "semantic_audit_required": True,
            "semantic_audit_status": "pending",
            "assignments": [
                {
                    "run_id": "missing-run-that-must-not-be-protected",
                    "project_id": "project-old",
                }
            ],
        },
    )
    _write_json(
        tmp_path / "data/owner/task-progress.json",
        {"tasks": {f"control.content_quality_refresh:{campaign_id}": {"status": "superseded"}}},
    )

    assert _pending_campaign_closure(tmp_path) == (set(), set(), set())


def test_only_finished_runs_without_pending_work_are_reclaimable(tmp_path: Path) -> None:
    run = tmp_path / "incremental"
    assert not _completed_run(run)
    for phase in ("prepared", "partial", "review_pending", "failed", "completed"):
        _write_json(run / "run-state.json", {"run_id": run.name, "phase": phase})
        assert _completed_run(run) == (phase == "completed")
    (run / "jobs/pending/unfinished").mkdir(parents=True)
    assert not _completed_run(run)


def test_macro_compaction_requires_success_and_preserves_only_pack(tmp_path: Path) -> None:
    workspaces = tmp_path / "macro-runs"
    job = workspaces / "macro-job-123"
    current = tmp_path / "reports/monthly"
    meta = {
        "macro_job_id": job.name,
        "report_type": "monthly",
        "period_start": "2026-07-01",
        "period_end": "2026-07-31",
    }
    _write_json(job / "macro-insight-job.json", meta)
    _write_json(current / "macro-insight.json", meta)
    _write_json(
        current / "macro-insight-job.json",
        {
            **meta,
            "input_documents": [
                {"document_type": "analytics", "sha256": hashlib.sha256(b"{}").hexdigest()}
            ],
        },
    )
    tasks = {
        f"control.macro_insight:{job.name}": {
            "status": "complete",
            "phase": "macrofinalize",
            "checkpoint": {"last_outcome": "success"},
        }
    }
    assert not _completed_macro_workspaces(workspaces, tasks, {current})
    _write_json(current / "research-pack.json", {})
    assert not _completed_macro_workspaces(workspaces, {}, {current})
    assert _completed_macro_workspaces(workspaces, tasks, {current}) == {job.resolve()}
    _write_json(job / "macro-insight-job.json", {**meta, "report_type": "weekly"})
    assert not _completed_macro_workspaces(workspaces, tasks, {current})
    _write_json(current / "research-pack.json", {"changed": True})
    with pytest.raises(ValueError, match="inconsistent research pack"):
        _completed_macro_workspaces(workspaces, tasks, {current})


def test_migration_cannot_be_combined_with_delete(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="separate operations"):
        compact_repository_data(
            repository_root=tmp_path, quality_policy_path=tmp_path, apply=True, migrate_only=True
        )


def test_compaction_refuses_redirected_workspace(tmp_path: Path, monkeypatch) -> None:
    workspace = tmp_path / "runs/old"
    current = tmp_path / "analysis-artifacts/project-example/current"
    monkeypatch.setattr(Path, "resolve", lambda self: current)
    plan = {"completed_runs": []}
    with pytest.raises(ValueError, match="redirected directory"):
        _add_deletion(plan, "completed_runs", [workspace])
    assert not plan["completed_runs"]

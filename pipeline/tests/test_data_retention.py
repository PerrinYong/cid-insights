from __future__ import annotations

import json
from pathlib import Path

from cid_insights.data_retention import _pending_campaign_closure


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

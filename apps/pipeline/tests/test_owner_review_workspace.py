import json
import shutil
from datetime import datetime, timezone
from pathlib import Path

from cid_insights.contracts.analysis import AnalysisJob, SourceRecordInput
from cid_insights.owner_review_workspace import (
    collect_owner_review_items,
    render_owner_review_workspace,
    write_owner_review_workspace,
)
from cid_insights.workflows.daily import DailyPhase, DailyRunState, create_daily_run_workspace

ANALYSIS_BUNDLE_FIXTURE = Path("tests/fixtures/analysis-bundle")


def _write_review_job(
    *,
    run_directory: Path,
    location: Path,
    job_id: str,
    review_reason: str | None = None,
) -> Path:
    job_directory = location / job_id
    output_directory = job_directory / "output"
    shutil.copytree(ANALYSIS_BUNDLE_FIXTURE, output_directory)
    job = AnalysisJob(
        job_id=job_id,
        run_id=run_directory.name,
        project_id="project-demo",
        source_fingerprint="a" * 64,
        reason="manual_review",
        source_record=SourceRecordInput(
            name="示例项目",
            description="用于验证本地 Owner 复核工作台的合成项目。",
            developer="示例开发者",
            project_url="https://example.com",
            source_board="general",
        ),
        research_targets=["upstream_record"],
        taxonomy_version="2026.1",
        output_directory=output_directory.as_posix(),
    )
    (job_directory / "analysis-job.json").write_text(
        job.model_dump_json(indent=2) + "\n",
        encoding="utf-8",
    )
    if review_reason is not None:
        decision = {
            "schema_version": "1.0",
            "job_id": job_id,
            "run_id": run_directory.name,
            "project_id": "project-demo",
            "disposition": "review_required",
            "created_at": "2026-07-29T00:31:00Z",
            "checks": [
                {
                    "check_id": "synthetic_review",
                    "status": "review",
                    "message": "需要人工复核",
                }
            ],
            "reasons": [review_reason],
        }
        (output_directory / "review-decision.json").write_text(
            json.dumps(decision, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
    return job_directory


def test_owner_review_workspace_renders_real_queue_metadata_and_escapes_content(
    tmp_path: Path,
) -> None:
    runs_root = tmp_path / "runs"
    run_directory = create_daily_run_workspace(runs_root, "quality-repair")
    (run_directory / "manual-review-summary.json").write_text("{}\n", encoding="utf-8")
    state = DailyRunState(
        run_id="quality-repair",
        phase=DailyPhase.REVIEW_PENDING,
        job_counts={
            "pending": 0,
            "approved": 0,
            "review_required": 1,
            "rejected": 1,
        },
    )
    (run_directory / "run-state.json").write_text(
        state.model_dump_json(indent=2) + "\n",
        encoding="utf-8",
    )
    unsafe_reason = "<script>alert('unsafe')</script>"
    _write_review_job(
        run_directory=run_directory,
        location=run_directory / "review-queue",
        job_id="review-job",
        review_reason=unsafe_reason,
    )
    _write_review_job(
        run_directory=run_directory,
        location=run_directory / "jobs" / "failed",
        job_id="rejected-job",
    )

    items = collect_owner_review_items(runs_root)
    rendered = render_owner_review_workspace(
        runs_root,
        generated_at=datetime(2026, 7, 29, 8, 0, tzinfo=timezone.utc),
    )

    assert [item.state for item in items] == ["review_required", "rejected"]
    assert "待人工复核" in rendered
    assert "校验未通过" in rendered
    assert "示例项目" in rendered
    assert "codex · gpt-5.6" in rendered
    assert "resume-review" in rendered
    assert "&lt;script&gt;alert(&#x27;unsafe&#x27;)&lt;/script&gt;" in rendered
    assert unsafe_reason not in rendered
    assert "这是用于契约测试的合成来源。" not in rendered
    assert "default-src &#x27;none&#x27;" not in rendered
    assert "default-src 'none'" in rendered


def test_owner_review_workspace_keeps_pending_research_out_of_review_queue(
    tmp_path: Path,
) -> None:
    runs_root = tmp_path / "runs"
    run_directory = create_daily_run_workspace(runs_root, "backfill-test")
    (run_directory / "backfill-summary.json").write_text("{}\n", encoding="utf-8")
    state = DailyRunState(
        run_id="backfill-test",
        phase=DailyPhase.RESEARCHING,
        job_counts={
            "pending": 1,
            "approved": 0,
            "review_required": 0,
            "rejected": 0,
        },
    )
    (run_directory / "run-state.json").write_text(
        state.model_dump_json(indent=2) + "\n",
        encoding="utf-8",
    )
    _write_review_job(
        run_directory=run_directory,
        location=run_directory / "jobs" / "pending",
        job_id="pending-job",
    )

    rendered = render_owner_review_workspace(
        runs_root,
        generated_at=datetime(2026, 7, 29, 8, 0, tzinfo=timezone.utc),
    )

    assert collect_owner_review_items(runs_root) == []
    assert "当前没有待人工复核或 rejected 项。" in rendered
    assert "未研究的 pending Job 不会被误列为人工复核任务。" in rendered
    assert "<td>1</td><td>0</td><td>0</td><td>0</td>" in rendered


def test_write_owner_review_workspace_is_deterministic_and_atomic(tmp_path: Path) -> None:
    output_path = tmp_path / "owner" / "review-workspace.html"
    generated_at = datetime(2026, 7, 29, 8, 0, tzinfo=timezone.utc)

    first_path = write_owner_review_workspace(
        runs_root=tmp_path / "missing-runs",
        output_path=output_path,
        generated_at=generated_at,
    )
    first_content = output_path.read_bytes()
    second_path = write_owner_review_workspace(
        runs_root=tmp_path / "missing-runs",
        output_path=output_path,
        generated_at=generated_at,
    )

    assert first_path == second_path == output_path
    assert output_path.read_bytes() == first_content
    assert not (output_path.parent / ".review-workspace.html.tmp").exists()

import hashlib
import json
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from cid_insights.contracts.analysis import AnalysisJob, SourceRecordInput
from cid_insights.contracts.files import ANALYSIS_BUNDLE_FILENAMES
from cid_insights.research_attempts import (
    ResearchAttemptOutcome,
    archive_failed_research_output,
    authorize_additional_research_attempts,
    begin_research_attempt,
    finish_research_attempt,
    load_research_attempt_ledger,
    research_output_is_ready_for_processing,
)
from cid_insights.worker_data import import_worker_data

ANALYSIS_BUNDLE_FIXTURE = Path("tests/fixtures/analysis-bundle")
QUALITY_POLICY_PATH = Path(__file__).resolve().parents[2] / "config/quality/defaults.json"


def _job_directory(tmp_path: Path, *, schema_version: str = "1.1") -> Path:
    job_directory = tmp_path / "runs" / "daily" / "jobs" / "pending" / "job-demo"
    output_directory = job_directory / "output"
    output_directory.mkdir(parents=True)
    job = AnalysisJob(
        schema_version=schema_version,
        job_id="job-demo",
        run_id="daily",
        project_id="project-demo",
        source_fingerprint="a" * 64,
        reason="project_added",
        source_record=SourceRecordInput(
            name="Demo",
            description="Research attempt fixture",
            developer="Example",
            project_url="https://example.com",
            source_board="general",
        ),
        research_targets=["upstream_record"],
        taxonomy_version="2026.1",
        output_directory=output_directory.as_posix(),
        trigger_mode="specified_projects" if schema_version == "1.2" else None,
        triggered_via="owner_control" if schema_version == "1.2" else None,
        requested_at=(
            datetime(2026, 7, 29, tzinfo=timezone.utc) if schema_version == "1.2" else None
        ),
    )
    (job_directory / "analysis-job.json").write_text(
        job.model_dump_json(indent=2) + "\n",
        encoding="utf-8",
    )
    return job_directory


def test_worker_data_import_is_scoped_and_hashes_actual_evidence(tmp_path):
    job = _job_directory(tmp_path)
    data = {
        "source-snapshots.json": {"snapshots": [{"content_path": "source-snapshots/doc.txt"}]},
        "source-snapshots/doc.txt": "原文",
        "project-brief.md": "项目说明",
        "project-analysis.json": {"version": 1},
    }
    with pytest.raises(ValueError, match="active research"):
        import_worker_data(job, data)
    begin_research_attempt(job_directory=job, schedule_path=_schedule(tmp_path))
    for bad in ("../analysis-job.json", "source-snapshots/../x", "agent-run.json:other"):
        with pytest.raises(ValueError, match="unexpected research"):
            import_worker_data(job, {bad: "bad"})
    import_worker_data(job, data)
    output = job / "output"
    assert (output / "project-brief.md").read_text(encoding="utf-8") == "项目说明"
    manifest = json.loads((output / "source-snapshots.json").read_bytes())
    entry = manifest["snapshots"][0]
    assert entry["content_sha256"] == hashlib.sha256("原文".encode()).hexdigest()
    assert entry["byte_count"] == len("原文".encode())
    assert load_research_attempt_ledger(job).has_active_attempt


def _schedule(tmp_path: Path) -> Path:
    schedule_path = tmp_path / "daily.json"
    schedule_path.write_text(
        json.dumps(
            {
                "research_retry_policy": {
                    "max_attempts_per_job": 3,
                    "attempt_timeout_minutes": 120,
                }
            }
        )
        + "\n",
        encoding="utf-8",
    )
    return schedule_path


def _write_complete_output(job_directory: Path) -> None:
    for filename in ANALYSIS_BUNDLE_FILENAMES:
        content = "# Demo\n" if filename.endswith(".md") else "{}\n"
        (job_directory / "output" / filename).write_text(content, encoding="utf-8")


def test_begin_is_idempotent_while_an_attempt_is_active(tmp_path: Path) -> None:
    job_directory = _job_directory(tmp_path)
    schedule_path = _schedule(tmp_path)
    started_at = datetime(2026, 7, 29, tzinfo=timezone.utc)

    first = begin_research_attempt(
        job_directory=job_directory,
        schedule_path=schedule_path,
        now=started_at,
    )
    repeated = begin_research_attempt(
        job_directory=job_directory,
        schedule_path=schedule_path,
        now=started_at + timedelta(minutes=5),
    )

    assert first.started_new_attempt
    assert first.attempt_number == 1
    assert not repeated.started_new_attempt
    assert repeated.attempt_number == 1
    assert load_research_attempt_ledger(job_directory).attempts[0].started_at == started_at


def test_begin_rejects_a_job_when_the_exact_analysis_is_already_published(
    tmp_path: Path,
) -> None:
    job_directory = _job_directory(tmp_path)
    analysis_root = tmp_path / "analysis-artifacts"
    shutil.copytree(
        ANALYSIS_BUNDLE_FIXTURE,
        analysis_root / "project-demo" / "analysis-existing",
    )

    with pytest.raises(ValueError, match="analysis already completed"):
        begin_research_attempt(
            job_directory=job_directory,
            schedule_path=_schedule(tmp_path),
            analysis_root=analysis_root,
            quality_policy_path=QUALITY_POLICY_PATH,
        )

    assert not (job_directory / "research-attempts.json").exists()


def test_begin_allows_content_quality_refresh_when_prior_analysis_is_published(
    tmp_path: Path,
) -> None:
    job_directory = _job_directory(tmp_path)
    job_path = job_directory / "analysis-job.json"
    payload = json.loads(job_path.read_text(encoding="utf-8"))
    payload.update(
        {
            "schema_version": "1.6",
            "required_analysis_id": "analysis-project-demo-refresh",
            "reason": "content_quality_refresh",
            "trigger_mode": "content_quality_refresh",
            "triggered_via": "owner_control",
            "requested_at": "2026-07-29T00:00:00Z",
            "required_model": "gpt-5.6-terra",
            "required_reasoning_effort": "medium",
            "required_service_tier": "standard",
            "analysis_mode": "content_quality_refresh",
            "prior_analysis": {
                "analysis_id": "analysis-existing",
                "schema_version": "2.2",
                "bundle_sha256": "b" * 64,
                "input_directory": "input/prior-analysis",
            },
        }
    )
    job_path.write_text(json.dumps(payload), encoding="utf-8")
    analysis_root = tmp_path / "analysis-artifacts"
    shutil.copytree(
        ANALYSIS_BUNDLE_FIXTURE,
        analysis_root / "project-demo" / "analysis-existing",
    )

    result = begin_research_attempt(
        job_directory=job_directory,
        schedule_path=_schedule(tmp_path),
        analysis_root=analysis_root,
        quality_policy_path=QUALITY_POLICY_PATH,
    )

    assert result.started_new_attempt
    assert result.attempt_number == 1


def test_begin_content_quality_refresh_does_not_scan_completed_analysis_catalog(
    tmp_path: Path,
) -> None:
    job_directory = _job_directory(tmp_path)
    job_path = job_directory / "analysis-job.json"
    payload = json.loads(job_path.read_text(encoding="utf-8"))
    payload.update(
        {
            "schema_version": "1.6",
            "required_analysis_id": "analysis-project-demo-refresh",
            "reason": "content_quality_refresh",
            "trigger_mode": "content_quality_refresh",
            "triggered_via": "owner_control",
            "requested_at": "2026-07-29T00:00:00Z",
            "required_model": "gpt-5.6-terra",
            "required_reasoning_effort": "medium",
            "required_service_tier": "standard",
            "analysis_mode": "content_quality_refresh",
            "prior_analysis": {
                "analysis_id": "analysis-existing",
                "schema_version": "2.2",
                "bundle_sha256": "b" * 64,
                "input_directory": "input/prior-analysis",
            },
        }
    )
    job_path.write_text(json.dumps(payload), encoding="utf-8")
    invalid_candidate = (
        tmp_path
        / "analysis-artifacts"
        / "project-demo"
        / "analysis-invalid"
        / "project-analysis.json"
    )
    invalid_candidate.parent.mkdir(parents=True)
    invalid_candidate.write_text('{"invalid": true}\n', encoding="utf-8")

    result = begin_research_attempt(
        job_directory=job_directory,
        schedule_path=_schedule(tmp_path),
        analysis_root=tmp_path / "analysis-artifacts",
        quality_policy_path=QUALITY_POLICY_PATH,
    )

    assert result.started_new_attempt
    assert result.attempt_number == 1


@pytest.mark.parametrize("mode", ["worker", "supervisor", "interrupted", "locked"])
def test_failed_attempt_output_is_archived_before_retry(tmp_path: Path, mode, monkeypatch) -> None:
    job_directory = _job_directory(tmp_path)
    schedule_path = _schedule(tmp_path)
    started_at = datetime(2026, 7, 29, tzinfo=timezone.utc)

    begin_research_attempt(
        job_directory=job_directory,
        schedule_path=schedule_path,
        now=started_at,
    )
    partial_output = job_directory / "output" / "project-analysis.json"
    partial_output.write_text('{"partial": true}\n', encoding="utf-8")
    finish_research_attempt(
        job_directory=job_directory,
        outcome="failed",
        failure_code="source_unavailable",
        failure_message="The required official source could not be accessed.",
        now=started_at + timedelta(minutes=10),
    )

    archive = job_directory / "attempt-history/attempt-001-output"
    if mode == "interrupted":
        archive.parent.mkdir()
        partial_output.parent.rename(archive)
    if mode == "locked":
        with monkeypatch.context() as patch:

            def deny_rename(*args):
                raise PermissionError("locked")

            patch.setattr(Path, "rename", deny_rename)
            with pytest.raises(PermissionError, match="locked"):
                archive_failed_research_output(job_directory)
        assert partial_output.is_file()
        assert not archive.exists()
    if mode != "worker":
        archive_failed_research_output(job_directory)
        archive_failed_research_output(job_directory)
        assert partial_output.parent.is_dir() and not partial_output.exists()
        assert len(load_research_attempt_ledger(job_directory).attempts) == 1
    retry = begin_research_attempt(
        job_directory=job_directory,
        schedule_path=schedule_path,
        now=started_at + timedelta(minutes=20),
    )
    ledger = load_research_attempt_ledger(job_directory)

    assert retry.attempt_number == 2
    assert not partial_output.exists()
    assert (
        job_directory / "attempt-history" / "attempt-001-output" / "project-analysis.json"
    ).is_file()
    assert ledger.attempts[0].archived_output_directory == ("attempt-history/attempt-001-output")


def test_review_resolution_authorizes_repair_attempt_without_archiving_bundle(
    tmp_path: Path,
) -> None:
    job_directory = _job_directory(tmp_path)
    schedule_path = _schedule(tmp_path)
    started_at = datetime(2026, 7, 29, tzinfo=timezone.utc)

    begin_research_attempt(
        job_directory=job_directory,
        schedule_path=schedule_path,
        now=started_at,
    )
    _write_complete_output(job_directory)
    finish_research_attempt(
        job_directory=job_directory,
        outcome="success",
        now=started_at + timedelta(minutes=10),
    )
    (job_directory / "review-resolution.json").write_text(
        json.dumps(
            {
                "schema_version": "1.0",
                "job_id": "job-demo",
                "run_id": "daily",
                "project_id": "project-demo",
                "resolution": "requeue_after_review",
                "reviewer_note": "Repair the reviewed bundle without discarding its evidence.",
                "initial_disposition": "review_required",
                "initial_reasons": ["Analysis confidence is below the review threshold."],
                "initial_bundle_sha256": "a" * 64,
                "resolved_bundle_sha256": "a" * 64,
                "content_changed": False,
                "resolved_at": (started_at + timedelta(minutes=15)).isoformat(),
            }
        ),
        encoding="utf-8",
    )

    repair = begin_research_attempt(
        job_directory=job_directory,
        schedule_path=schedule_path,
        now=started_at + timedelta(minutes=20),
    )

    assert repair.started_new_attempt
    assert repair.attempt_number == 2
    assert (job_directory / "output" / "project-analysis.json").is_file()
    assert not (job_directory / "attempt-history").exists()

    finish_research_attempt(
        job_directory=job_directory,
        outcome="success",
        now=started_at + timedelta(minutes=30),
    )
    with pytest.raises(ValueError, match="successful research attempt cannot be started again"):
        begin_research_attempt(
            job_directory=job_directory,
            schedule_path=schedule_path,
            now=started_at + timedelta(minutes=40),
        )


def test_retry_limit_requires_explicit_additional_authorization(tmp_path: Path) -> None:
    job_directory = _job_directory(tmp_path)
    schedule_path = _schedule(tmp_path)
    started_at = datetime(2026, 7, 29, tzinfo=timezone.utc)

    for index in range(3):
        begin_research_attempt(
            job_directory=job_directory,
            schedule_path=schedule_path,
            now=started_at + timedelta(minutes=index * 20),
        )
        finish_research_attempt(
            job_directory=job_directory,
            outcome="failed",
            failure_code="research_failed",
            failure_message=f"Research attempt {index + 1} failed safely.",
            now=started_at + timedelta(minutes=index * 20 + 10),
        )

    with pytest.raises(ValueError, match="research retry limit reached"):
        begin_research_attempt(
            job_directory=job_directory,
            schedule_path=schedule_path,
            now=started_at + timedelta(hours=2),
        )

    authorize_additional_research_attempts(
        job_directory=job_directory,
        additional_attempts=1,
        note="Owner approved one diagnostic retry after reviewing all failures.",
        now=started_at + timedelta(hours=2, minutes=1),
    )
    authorized_retry = begin_research_attempt(
        job_directory=job_directory,
        schedule_path=schedule_path,
        now=started_at + timedelta(hours=2, minutes=2),
    )

    assert authorized_retry.attempt_number == 4
    assert authorized_retry.allowed_attempt_count == 4


def test_additional_attempt_cannot_be_pre_authorized(tmp_path: Path) -> None:
    job_directory = _job_directory(tmp_path)
    begin_research_attempt(
        job_directory=job_directory,
        schedule_path=_schedule(tmp_path),
    )

    with pytest.raises(ValueError, match="only be authorized after"):
        authorize_additional_research_attempts(
            job_directory=job_directory,
            additional_attempts=1,
            note="This authorization is intentionally premature.",
        )


def test_stale_attempt_is_interrupted_and_replaced(tmp_path: Path) -> None:
    job_directory = _job_directory(tmp_path)
    schedule_path = _schedule(tmp_path)
    started_at = datetime(2026, 7, 29, tzinfo=timezone.utc)

    begin_research_attempt(
        job_directory=job_directory,
        schedule_path=schedule_path,
        now=started_at,
    )
    (job_directory / "output" / "notes.md").write_text("partial\n", encoding="utf-8")

    replacement = begin_research_attempt(
        job_directory=job_directory,
        schedule_path=schedule_path,
        now=started_at + timedelta(minutes=121),
    )
    ledger = load_research_attempt_ledger(job_directory)

    assert replacement.started_new_attempt
    assert replacement.attempt_number == 2
    assert ledger.attempts[0].outcome is ResearchAttemptOutcome.INTERRUPTED
    assert ledger.attempts[0].failure_code == "attempt_timeout"
    assert ledger.attempts[1].outcome is ResearchAttemptOutcome.IN_PROGRESS
    assert (job_directory / "attempt-history" / "attempt-001-output" / "notes.md").is_file()


def test_stale_final_attempt_is_persisted_before_retry_limit_error(
    tmp_path: Path,
) -> None:
    job_directory = _job_directory(tmp_path)
    schedule_path = _schedule(tmp_path)
    started_at = datetime(2026, 7, 29, tzinfo=timezone.utc)

    for index in range(2):
        begin_research_attempt(
            job_directory=job_directory,
            schedule_path=schedule_path,
            now=started_at + timedelta(minutes=index * 20),
        )
        finish_research_attempt(
            job_directory=job_directory,
            outcome="failed",
            failure_code="research_failed",
            failure_message=f"Research attempt {index + 1} failed safely.",
            now=started_at + timedelta(minutes=index * 20 + 10),
        )
    begin_research_attempt(
        job_directory=job_directory,
        schedule_path=schedule_path,
        now=started_at + timedelta(minutes=40),
    )

    with pytest.raises(ValueError, match="research retry limit reached"):
        begin_research_attempt(
            job_directory=job_directory,
            schedule_path=schedule_path,
            now=started_at + timedelta(minutes=161),
        )

    ledger = load_research_attempt_ledger(job_directory)
    assert ledger.retry_limit_reached
    assert ledger.attempts[-1].outcome is ResearchAttemptOutcome.INTERRUPTED
    assert ledger.attempts[-1].completed_at == started_at + timedelta(minutes=161)


def test_success_requires_complete_output_and_is_idempotent(tmp_path: Path) -> None:
    job_directory = _job_directory(tmp_path)
    schedule_path = _schedule(tmp_path)
    started_at = datetime(2026, 7, 29, tzinfo=timezone.utc)

    begin_research_attempt(
        job_directory=job_directory,
        schedule_path=schedule_path,
        now=started_at,
    )
    with pytest.raises(ValueError, match="requires a complete analysis output"):
        finish_research_attempt(
            job_directory=job_directory,
            outcome="success",
            now=started_at + timedelta(minutes=10),
        )

    _write_complete_output(job_directory)
    first_path = finish_research_attempt(
        job_directory=job_directory,
        outcome="success",
        now=started_at + timedelta(minutes=20),
    )
    repeated_path = finish_research_attempt(
        job_directory=job_directory,
        outcome="success",
        now=started_at + timedelta(minutes=30),
    )

    assert first_path == repeated_path
    assert load_research_attempt_ledger(job_directory).succeeded


def test_complete_output_recovers_an_unfinished_success_transition(
    tmp_path: Path,
) -> None:
    job_directory = _job_directory(tmp_path)
    begin_research_attempt(
        job_directory=job_directory,
        schedule_path=_schedule(tmp_path),
    )
    _write_complete_output(job_directory)

    assert research_output_is_ready_for_processing(job_directory)

    assert load_research_attempt_ledger(job_directory).succeeded


def test_failed_attempt_output_is_not_ready_for_processing(tmp_path: Path) -> None:
    job_directory = _job_directory(tmp_path)
    begin_research_attempt(
        job_directory=job_directory,
        schedule_path=_schedule(tmp_path),
    )
    _write_complete_output(job_directory)
    finish_research_attempt(
        job_directory=job_directory,
        outcome="failed",
        failure_code="quality_failure",
        failure_message="The completed files did not pass the Agent's own quality check.",
    )

    assert not research_output_is_ready_for_processing(job_directory)


def test_new_jobs_cannot_be_processed_without_a_program_opened_attempt(
    tmp_path: Path,
) -> None:
    job_directory = _job_directory(tmp_path, schema_version="1.2")
    _write_complete_output(job_directory)

    with pytest.raises(ValueError, match="program-opened research attempt"):
        research_output_is_ready_for_processing(job_directory)

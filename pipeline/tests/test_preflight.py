import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

from cid_insights.contracts.source import ParsedSourceSnapshot
from cid_insights.workflows.preflight import inspect_production_readiness

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def _initialize_repository(repository_root: Path) -> None:
    subprocess.run(["git", "init"], cwd=repository_root, check=True, capture_output=True)
    subprocess.run(
        ["git", "config", "user.email", "preflight@example.com"],
        cwd=repository_root,
        check=True,
    )
    subprocess.run(
        ["git", "config", "user.name", "Preflight Test"],
        cwd=repository_root,
        check=True,
    )
    (repository_root / "README.md").write_text("clean\n", encoding="utf-8")
    (repository_root / ".gitignore").write_text("current/\n", encoding="utf-8")
    subprocess.run(["git", "add", "README.md", ".gitignore"], cwd=repository_root, check=True)
    subprocess.run(
        ["git", "commit", "-m", "test baseline"],
        cwd=repository_root,
        check=True,
        capture_output=True,
    )


def _write_source_baseline(path: Path) -> None:
    snapshot = ParsedSourceSnapshot(
        source_snapshot_id="source-preflight",
        source_revision="a" * 40,
        parsed_at=datetime.now(timezone.utc),
        detected_project_entry_count=0,
        records=[],
    )
    path.parent.mkdir(parents=True)
    path.write_text(snapshot.model_dump_json(indent=2) + "\n", encoding="utf-8")


def _write_local_automation(
    path: Path,
    *,
    repository_root: Path,
    model: str = "gpt-5.6-terra",
    rrule: str = "RRULE:FREQ=WEEKLY;BYHOUR=1;BYMINUTE=0;BYDAY=SU,MO,TU,WE,TH,FR,SA",
) -> None:
    path.write_text(
        "\n".join(
            [
                "version = 1",
                'id = "cid-insights"',
                'kind = "cron"',
                'status = "ACTIVE"',
                ('prompt = "Read and execute prompts/daily-production.md."'),
                f"rrule = {json.dumps(rrule)}",
                f"model = {json.dumps(model)}",
                'reasoning_effort = "medium"',
                'service_tier = "standard"',
                'notification_policy = "failed_runs_only"',
                'execution_environment = "local"',
                'target = { type = "project", project_id = "test-project" }',
                f"cwds = [{json.dumps(str(repository_root.resolve()))}]",
                "",
            ]
        ),
        encoding="utf-8",
    )


def _inspect(
    repository_root: Path,
    baseline_path: Path,
    *,
    automation_path: Path | None = None,
    automation_enabled: bool = True,
):
    if automation_path is None:
        automation_path = repository_root.parent / f"{repository_root.name}-automation.toml"
        _write_local_automation(automation_path, repository_root=repository_root)
    schedule_path = repository_root.parent / f"{repository_root.name}-schedule.json"
    schedule = json.loads(
        (PROJECT_ROOT / "config/schedules/daily.json").read_text(encoding="utf-8")
    )
    schedule["local_automation"]["enabled"] = automation_enabled
    schedule_path.write_text(json.dumps(schedule), encoding="utf-8")
    return inspect_production_readiness(
        repository_root=repository_root,
        baseline_path=baseline_path,
        link_health_snapshot_path=repository_root / "current/link-health.json",
        identity_review_path=repository_root / "current/identity-review.json",
        source_manifest_path=PROJECT_ROOT / "config/sources/sources.json",
        identity_policy_path=PROJECT_ROOT / "config/identity/project-decisions.json",
        link_health_policy_path=PROJECT_ROOT / "config/quality/link-health.json",
        quality_policy_path=PROJECT_ROOT / "config/quality/defaults.json",
        taxonomy_path=PROJECT_ROOT / "config/taxonomy/2026.2.json",
        schedule_path=schedule_path,
        local_automation_path=automation_path,
    )


def test_preflight_accepts_a_clean_repository_with_valid_inputs(tmp_path: Path) -> None:
    repository_root = tmp_path / "repository"
    repository_root.mkdir()
    _initialize_repository(repository_root)
    baseline_path = repository_root / "current/source-snapshot.json"
    _write_source_baseline(baseline_path)

    report = _inspect(repository_root, baseline_path)

    assert report.safe_to_start
    assert report.worktree_clean
    assert report.local_automation_aligned
    assert report.local_automation_id == "cid-insights"
    assert report.local_automation_model == "gpt-5.6-terra"
    assert report.local_automation_recurrence is not None
    assert report.git_commit
    assert report.passed_check_count == report.required_check_count == 24
    assert not report.issues


def test_preflight_blocks_uncommitted_changes_before_unattended_work(tmp_path: Path) -> None:
    repository_root = tmp_path / "repository"
    repository_root.mkdir()
    _initialize_repository(repository_root)
    baseline_path = repository_root / "current/source-snapshot.json"
    _write_source_baseline(baseline_path)
    (repository_root / "README.md").write_text("changed\n", encoding="utf-8")
    (repository_root / "owner-notes.md").write_text("owner work\n", encoding="utf-8")

    report = _inspect(repository_root, baseline_path)

    assert not report.safe_to_start
    assert not report.worktree_clean
    assert {issue.code for issue in report.issues} == {"worktree_dirty"}
    assert "README.md" in report.issues[0].message
    assert "owner-notes.md" in report.issues[0].message


def test_preflight_reports_an_invalid_source_baseline_without_mutating_it(
    tmp_path: Path,
) -> None:
    repository_root = tmp_path / "repository"
    repository_root.mkdir()
    _initialize_repository(repository_root)
    baseline_path = repository_root / "current/source-snapshot.json"
    baseline_path.parent.mkdir(parents=True)
    baseline_path.write_text("{broken", encoding="utf-8")
    original_bytes = baseline_path.read_bytes()

    report = _inspect(repository_root, baseline_path)

    assert not report.safe_to_start
    assert "source_baseline_invalid" in {issue.code for issue in report.issues}
    assert baseline_path.read_bytes() == original_bytes


def test_preflight_blocks_local_automation_contract_drift(tmp_path: Path) -> None:
    repository_root = tmp_path / "repository"
    repository_root.mkdir()
    _initialize_repository(repository_root)
    baseline_path = repository_root / "current/source-snapshot.json"
    _write_source_baseline(baseline_path)
    automation_path = tmp_path / "automation.toml"
    _write_local_automation(
        automation_path,
        repository_root=repository_root,
        model="gpt-5.5-sol",
        rrule="RRULE:FREQ=DAILY;INTERVAL=2;BYHOUR=1;BYMINUTE=0",
    )

    report = _inspect(
        repository_root,
        baseline_path,
        automation_path=automation_path,
    )

    assert not report.safe_to_start
    assert report.local_automation_aligned is False
    assert {issue.code for issue in report.issues} == {
        "automation_model_below_quality_floor",
        "automation_model_mismatch",
        "automation_recurrence_mismatch",
    }


def test_preflight_blocks_a_missing_local_automation(tmp_path: Path) -> None:
    repository_root = tmp_path / "repository"
    repository_root.mkdir()
    _initialize_repository(repository_root)
    baseline_path = repository_root / "current/source-snapshot.json"
    _write_source_baseline(baseline_path)

    report = _inspect(
        repository_root,
        baseline_path,
        automation_path=tmp_path / "missing-automation.toml",
    )

    assert not report.safe_to_start
    assert report.local_automation_aligned is False
    assert {issue.code for issue in report.issues} == {"local_automation_missing"}


def test_preflight_allows_manual_mode_with_a_paused_or_missing_automation(
    tmp_path: Path,
) -> None:
    repository_root = tmp_path / "repository"
    repository_root.mkdir()
    _initialize_repository(repository_root)
    baseline_path = repository_root / "current/source-snapshot.json"
    _write_source_baseline(baseline_path)

    report = _inspect(
        repository_root,
        baseline_path,
        automation_path=tmp_path / "missing-automation.toml",
        automation_enabled=False,
    )

    assert report.safe_to_start
    assert report.local_automation_aligned is True
    assert report.passed_check_count == report.required_check_count == 11
    assert not report.issues


def test_preflight_blocks_a_non_project_automation_target(tmp_path: Path) -> None:
    repository_root = tmp_path / "repository"
    repository_root.mkdir()
    _initialize_repository(repository_root)
    baseline_path = repository_root / "current/source-snapshot.json"
    _write_source_baseline(baseline_path)
    automation_path = tmp_path / "automation.toml"
    _write_local_automation(automation_path, repository_root=repository_root)
    automation_path.write_text(
        automation_path.read_text(encoding="utf-8").replace(
            'target = { type = "project", project_id = "test-project" }',
            'target = { type = "global" }',
        ),
        encoding="utf-8",
    )

    report = _inspect(
        repository_root,
        baseline_path,
        automation_path=automation_path,
    )

    assert not report.safe_to_start
    assert {issue.code for issue in report.issues} == {"automation_target_invalid"}

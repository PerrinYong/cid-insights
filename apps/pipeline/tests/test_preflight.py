import subprocess
from datetime import datetime, timezone
from pathlib import Path

from cid_insights.contracts.source import ParsedSourceSnapshot
from cid_insights.workflows.preflight import inspect_production_readiness

PROJECT_ROOT = Path(__file__).resolve().parents[3]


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


def _inspect(repository_root: Path, baseline_path: Path):
    return inspect_production_readiness(
        repository_root=repository_root,
        baseline_path=baseline_path,
        link_health_snapshot_path=repository_root / "current/link-health.json",
        identity_review_path=repository_root / "current/identity-review.json",
        source_manifest_path=PROJECT_ROOT / "config/sources/sources.json",
        identity_policy_path=PROJECT_ROOT / "config/identity/project-decisions.json",
        link_health_policy_path=PROJECT_ROOT / "config/quality/link-health.json",
        quality_policy_path=PROJECT_ROOT / "config/quality/defaults.json",
        taxonomy_path=PROJECT_ROOT / "config/taxonomy/2026.1.json",
        schedule_path=PROJECT_ROOT / "config/schedules/daily.json",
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
    assert report.git_commit
    assert report.passed_check_count == report.required_check_count == 10
    assert not report.issues


def test_preflight_blocks_uncommitted_changes_before_unattended_work(tmp_path: Path) -> None:
    repository_root = tmp_path / "repository"
    repository_root.mkdir()
    _initialize_repository(repository_root)
    baseline_path = repository_root / "current/source-snapshot.json"
    _write_source_baseline(baseline_path)
    (repository_root / "owner-notes.md").write_text("owner work\n", encoding="utf-8")

    report = _inspect(repository_root, baseline_path)

    assert not report.safe_to_start
    assert not report.worktree_clean
    assert {issue.code for issue in report.issues} == {"worktree_dirty"}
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

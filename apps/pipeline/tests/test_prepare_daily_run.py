import json
import shutil
import subprocess
from pathlib import Path

from cid_insights.contracts.source import PreparedRunSummary
from cid_insights.workflows.daily import prepare_daily_run

FIXTURE_ROOT = Path("tests/fixtures/upstream-sample")


def _git(repository: Path, *arguments: str) -> None:
    subprocess.run(
        ["git", "-C", str(repository), *arguments],
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )


def _create_source_repository(tmp_path: Path) -> tuple[Path, Path]:
    repository = tmp_path / "upstream"
    shutil.copytree(FIXTURE_ROOT, repository)
    _git(repository, "init", "-b", "master")
    _git(repository, "config", "user.email", "tests@example.com")
    _git(repository, "config", "user.name", "CID Insights Tests")
    _git(repository, "add", ".")
    _git(repository, "commit", "-m", "fixture")

    manifest_path = tmp_path / "sources.json"
    manifest_path.write_text(
        json.dumps(
            {
                "schema_version": "1.0",
                "repository": "fixture/upstream",
                "branch": "master",
                "sources": [
                    {
                        "id": "consumer",
                        "path": "README.md",
                        "audience": "general",
                        "archived": False,
                    },
                    {
                        "id": "programmer",
                        "path": "pages/README-Programmer-Edition.md",
                        "audience": "developer",
                        "archived": False,
                    },
                    {
                        "id": "game",
                        "path": "pages/README-Game.md",
                        "audience": "game",
                        "archived": False,
                    },
                    {
                        "id": "archive_2018_2020",
                        "path": "pages/README-2018-2020.md",
                        "audience": "general",
                        "archived": True,
                    },
                ],
            }
        ),
        encoding="utf-8",
    )
    return repository, manifest_path


def _prepare(
    *,
    runs_root: Path,
    run_id: str,
    repository: Path,
    manifest_path: Path,
    baseline_path: Path | None = None,
) -> PreparedRunSummary:
    summary_path = prepare_daily_run(
        runs_root=runs_root,
        run_id=run_id,
        source_manifest_path=manifest_path,
        taxonomy_version="2026.1",
        baseline_path=baseline_path,
        local_repository=repository,
    )
    return PreparedRunSummary.model_validate_json(summary_path.read_text(encoding="utf-8"))


def test_prepare_run_is_incremental_and_creates_only_changed_project_jobs(
    tmp_path: Path,
) -> None:
    repository, manifest_path = _create_source_repository(tmp_path)
    runs_root = tmp_path / "runs"

    initial = _prepare(
        runs_root=runs_root,
        run_id="initial",
        repository=repository,
        manifest_path=manifest_path,
    )
    initial_baseline = runs_root / "initial" / "parsed" / "source-snapshot.json"

    assert initial.detected_project_entry_count == 7
    assert initial.record_count == 6
    assert initial.analysis_job_count == 6
    first_job_path = next((runs_root / "initial" / "jobs" / "pending").glob("*/analysis-job.json"))
    first_job = json.loads(first_job_path.read_text(encoding="utf-8"))
    assert first_job["output_directory"].startswith((runs_root / "initial").as_posix())

    repeated = _prepare(
        runs_root=runs_root,
        run_id="repeated",
        repository=repository,
        manifest_path=manifest_path,
        baseline_path=initial_baseline,
    )

    assert repeated.change_count == 0
    assert repeated.analysis_job_count == 0

    readme_path = repository / "README.md"
    readme_path.write_text(
        readme_path.read_text(encoding="utf-8").replace(
            "本地文件处理工具",
            "本地批量文件处理工具",
        ),
        encoding="utf-8",
    )
    _git(repository, "add", "README.md")
    _git(repository, "commit", "-m", "material description update")

    changed = _prepare(
        runs_root=runs_root,
        run_id="changed",
        repository=repository,
        manifest_path=manifest_path,
        baseline_path=initial_baseline,
    )
    change_set = json.loads(
        (runs_root / "changed" / "change-events" / "change-set.json").read_text(
            encoding="utf-8"
        )
    )

    assert changed.analysis_job_count == 1
    assert {change["kind"] for change in change_set["changes"]} == {
        "material_description_changed"
    }


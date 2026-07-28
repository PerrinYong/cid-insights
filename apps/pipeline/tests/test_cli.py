import shutil
import sys
from pathlib import Path

import pytest
from cid_insights.cli import main

ANALYSIS_BUNDLE_FIXTURE = Path("tests/fixtures/analysis-bundle")


def test_validate_bundle_command_keeps_public_output(monkeypatch, capsys) -> None:
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "cid-insights",
            "validate-bundle",
            "--directory",
            str(ANALYSIS_BUNDLE_FIXTURE),
        ],
    )

    main()

    assert capsys.readouterr().out == "valid bundle: project-demo\n"


def test_validate_bundle_command_rejects_content_drift(
    monkeypatch,
    capsys,
    tmp_path: Path,
) -> None:
    bundle_directory = tmp_path / "analysis-bundle"
    shutil.copytree(ANALYSIS_BUNDLE_FIXTURE, bundle_directory)
    brief_path = bundle_directory / "project-brief.md"
    brief_path.write_text(
        brief_path.read_text(encoding="utf-8").replace(
            "结构化项目研究工作流",
            "一次性自由文本回答",
            1,
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "cid-insights",
            "validate-bundle",
            "--directory",
            str(bundle_directory),
        ],
    )

    with pytest.raises(SystemExit) as exit_error:
        main()

    assert exit_error.value.code == 1
    assert "one-sentence summary differs" in capsys.readouterr().err


def test_export_schemas_command_keeps_public_filenames(
    monkeypatch,
    capsys,
    tmp_path: Path,
) -> None:
    output_directory = tmp_path / "schemas"
    monkeypatch.setattr(
        sys,
        "argv",
        ["cid-insights", "export-schemas", "--output", str(output_directory)],
    )

    main()

    expected_filenames = {
        "agent-run.schema.json",
        "analysis-job.schema.json",
        "evidence.schema.json",
        "project-analysis.schema.json",
        "source-manifest.schema.json",
        "upstream-snapshot.schema.json",
        "parsed-source-snapshot.schema.json",
        "change-set.schema.json",
        "link-health-policy.schema.json",
        "link-health-snapshot.schema.json",
        "review-decision.schema.json",
        "overview.schema.json",
        "analytics.schema.json",
        "analysis-health.schema.json",
        "data-health.schema.json",
        "project-index.schema.json",
        "project-detail.schema.json",
        "reports.schema.json",
        "serving-manifest.schema.json",
    }
    assert {path.name for path in output_directory.iterdir()} == expected_filenames
    output_lines = capsys.readouterr().out.splitlines()
    assert len(output_lines) == len(expected_filenames)

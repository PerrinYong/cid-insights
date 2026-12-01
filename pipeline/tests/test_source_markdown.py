import hashlib
import shutil
from pathlib import Path

from cid_insights.analysis_jobs import analysis_input_fingerprint, source_record_input
from cid_insights.contracts.source import IssueSeverity, SourceFileSnapshot, UpstreamSnapshot
from cid_insights.source_markdown import parse_upstream_snapshot

FIXTURE_ROOT = Path("tests/fixtures/upstream-sample")
SOURCE_DEFINITIONS = [
    ("consumer", "README.md", "general", False),
    ("programmer", "pages/README-Programmer-Edition.md", "developer", False),
    ("game", "pages/README-Game.md", "game", False),
    ("archive_2018_2020", "pages/README-2018-2020.md", "general", True),
]


def test_upstream_file_relocation_preserves_project_identity_and_research_inputs(
    tmp_path: Path,
) -> None:
    snapshot, snapshots_root = _fixture_snapshot(tmp_path)
    before = parse_upstream_snapshot(snapshot=snapshot, snapshots_root=snapshots_root)
    paths = {
        "programmer": ".github/pages/README-Programmer-Edition.md",
        "game": ".github/pages/README-Game.md",
        "archive_2018_2020": ".github/pages/README-Earlier-Projects.md",
    }
    files = []
    for item in snapshot.files:
        new_path = paths.get(item.source_id, item.source_path)
        destination = snapshots_root / snapshot.snapshot_id / "files" / new_path
        destination.parent.mkdir(parents=True, exist_ok=True)
        original = snapshots_root / snapshot.snapshot_id / item.storage_path
        if destination != original:
            shutil.copyfile(original, destination)
        files.append(
            item.model_copy(update={"source_path": new_path, "storage_path": f"files/{new_path}"})
        )
    after = parse_upstream_snapshot(
        snapshot=snapshot.model_copy(update={"files": files}), snapshots_root=snapshots_root
    )

    def research_inputs(parsed):
        return sorted(
            (record.project_id, analysis_input_fingerprint(source_record_input(record)))
            for record in parsed.records
        )

    assert research_inputs(after) == research_inputs(before)


def _fixture_snapshot(tmp_path: Path) -> tuple[UpstreamSnapshot, Path]:
    snapshots_root = tmp_path / "source-snapshots"
    snapshot_directory = snapshots_root / "source-aaaaaaaaaaaaaaaa"
    source_files = []
    for source_id, relative_path, audience, archived in SOURCE_DEFINITIONS:
        source_path = FIXTURE_ROOT / relative_path
        destination_path = snapshot_directory / "files" / relative_path
        destination_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source_path, destination_path)
        raw_bytes = source_path.read_bytes()
        source_files.append(
            SourceFileSnapshot(
                source_id=source_id,
                source_path=relative_path,
                audience=audience,
                archived=archived,
                sha256=hashlib.sha256(raw_bytes).hexdigest(),
                byte_count=len(raw_bytes),
                storage_path=f"files/{relative_path}",
            )
        )
    return (
        UpstreamSnapshot(
            snapshot_id="source-aaaaaaaaaaaaaaaa",
            repository="1c7/chinese-independent-developer",
            repository_url="https://github.com/1c7/chinese-independent-developer.git",
            branch="master",
            revision="a" * 40,
            fetched_at="2026-07-29T00:00:00Z",
            files=source_files,
        ),
        snapshots_root,
    )


def test_parser_accepts_real_upstream_format_variants(tmp_path: Path) -> None:
    snapshot, snapshots_root = _fixture_snapshot(tmp_path)

    parsed = parse_upstream_snapshot(snapshot=snapshot, snapshots_root=snapshots_root)

    assert len(parsed.records) == 6
    assert {record.source_id for record in parsed.records} == {
        "consumer",
        "programmer",
        "game",
        "archive_2018_2020",
    }
    pass_scan = next(record for record in parsed.records if record.project_name == "PassScan")
    assert pass_scan.developer_location == "成都"
    local_tool = next(
        record for record in parsed.records if record.project_name == "Example Local Tool"
    )
    assert local_tool.project_description.endswith("支持离线使用和批量处理。")
    assert local_tool.canonical_project_url == "https://example.com/tool"


def test_parser_reports_unsupported_project_shapes_instead_of_silently_dropping(
    tmp_path: Path,
) -> None:
    snapshot, snapshots_root = _fixture_snapshot(tmp_path)

    parsed = parse_upstream_snapshot(snapshot=snapshot, snapshots_root=snapshots_root)

    invalid_entries = [issue for issue in parsed.issues if issue.code == "invalid_project_entry"]
    assert len(invalid_entries) == 1
    assert "unlinked-project.example" in invalid_entries[0].raw_markdown


def test_parser_classifies_empty_project_urls_as_source_quality_gaps(
    tmp_path: Path,
) -> None:
    snapshot, snapshots_root = _fixture_snapshot(tmp_path)

    parsed = parse_upstream_snapshot(snapshot=snapshot, snapshots_root=snapshots_root)

    missing_url = next(issue for issue in parsed.issues if issue.code == "missing_project_url")
    assert missing_url.severity is IssueSeverity.WARNING
    assert "Key Master" in missing_url.raw_markdown
    assert parsed.detected_project_entry_count == len(parsed.records) + 2
    assert parsed.unparsed_project_entry_count == 2


def test_parser_warns_when_a_retained_project_has_no_developer_heading(
    tmp_path: Path,
) -> None:
    snapshot, snapshots_root = _fixture_snapshot(tmp_path)
    consumer_path = snapshots_root / snapshot.snapshot_id / "files" / "README.md"
    consumer_markdown = consumer_path.read_text(encoding="utf-8")
    consumer_path.write_text(
        consumer_markdown.replace(
            "### 2026 年 7 月 28 号添加\n",
            (
                "### 2026 年 7 月 28 号添加\n\n"
                "* :white_check_mark: [Unattributed Tool](https://example.com/unattributed)："
                "保留但无法确认开发者归属\n"
            ),
            1,
        ),
        encoding="utf-8",
    )

    parsed = parse_upstream_snapshot(snapshot=snapshot, snapshots_root=snapshots_root)

    unattributed = next(
        record for record in parsed.records if record.project_name == "Unattributed Tool"
    )
    issue = next(issue for issue in parsed.issues if issue.code == "missing_developer_attribution")
    assert unattributed.developer_name == "Unknown developer"
    assert issue.severity is IssueSeverity.WARNING
    assert not any(
        candidate.severity is IssueSeverity.ERROR
        and candidate.code == "missing_developer_attribution"
        for candidate in parsed.issues
    )


def test_parser_recovers_explicit_bare_domains_without_accepting_reserved_hosts(
    tmp_path: Path,
) -> None:
    snapshot, snapshots_root = _fixture_snapshot(tmp_path)
    archive_path = snapshots_root / snapshot.snapshot_id / "files" / "pages" / "README-2018-2020.md"
    archive_markdown = archive_path.read_text(encoding="utf-8")
    archive_path.write_text(
        archive_markdown.replace(
            "- :white_check_mark: [Archive Example](https://example.com/archive)：历史项目示例",
            "\n".join(
                [
                    "- :white_check_mark: [Archive Example](https://example.com/archive)：历史项目示例",
                    "* :x: youtube-sumup.com：总结 Youtube 视频内容",
                    "* :x: 月可(onereco.com)：写短总结推荐好文",
                    "* :x: intranet.local：不是公开项目入口",
                ]
            ),
            1,
        ),
        encoding="utf-8",
    )

    parsed = parse_upstream_snapshot(snapshot=snapshot, snapshots_root=snapshots_root)

    youtube = next(
        record for record in parsed.records if record.project_name == "youtube-sumup.com"
    )
    onereco = next(record for record in parsed.records if record.project_name == "月可")
    assert youtube.project_url == "https://youtube-sumup.com"
    assert youtube.project_description == "总结 Youtube 视频内容"
    assert onereco.project_url == "https://onereco.com"
    assert onereco.project_description == "写短总结推荐好文"
    assert sum(issue.code == "inferred_url_scheme" for issue in parsed.issues) == 2

    invalid_entries = [issue for issue in parsed.issues if issue.code == "invalid_project_entry"]
    assert len(invalid_entries) == 2
    assert any("unlinked-project.example" in issue.raw_markdown for issue in invalid_entries)
    assert any("intranet.local" in issue.raw_markdown for issue in invalid_entries)

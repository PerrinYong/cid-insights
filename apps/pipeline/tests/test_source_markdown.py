import hashlib
import shutil
from pathlib import Path

from cid_insights.contracts.source import SourceFileSnapshot, UpstreamSnapshot
from cid_insights.source_markdown import parse_upstream_snapshot

FIXTURE_ROOT = Path("tests/fixtures/upstream-sample")
SOURCE_DEFINITIONS = [
    ("consumer", "README.md", "general", False),
    ("programmer", "pages/README-Programmer-Edition.md", "developer", False),
    ("game", "pages/README-Game.md", "game", False),
    ("archive_2018_2020", "pages/README-2018-2020.md", "general", True),
]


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

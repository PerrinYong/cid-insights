import json
import shutil
from pathlib import Path

import duckdb
import pytest
from cid_insights.analysis_jobs import analysis_input_fingerprint, source_record_input
from cid_insights.analytical_snapshot import build_analytical_snapshot
from cid_insights.contracts.analytical import AnalyticalSnapshotManifest
from cid_insights.contracts.source import ParsedSourceSnapshot, SourceRecord
from cid_insights.quality import load_quality_policy
from cid_insights.serving import build_serving_bundle

ANALYSIS_BUNDLE_FIXTURE = Path("tests/fixtures/analysis-bundle")


def _write_json(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def _build_serving_fixture(tmp_path: Path) -> Path:
    record = SourceRecord(
        source_record_id="record-deadbeef",
        source_snapshot_id="source-aaaaaaaaaaaaaaaa",
        source_revision="a" * 40,
        source_id="consumer",
        source_path="README.md",
        source_board="general",
        archived_source=False,
        line_start=10,
        line_end=10,
        collected_on="2026-07-29",
        developer_id="developer-deadbeef",
        developer_name="示例开发者",
        developer_links=[],
        project_id="project-deadbeef",
        project_name="示例项目",
        project_url="https://example.com",
        canonical_project_url="https://example.com/",
        project_status="active",
        project_description="示例项目说明",
        more_information_urls=[],
        raw_markdown="* 示例项目",
    )
    snapshot = ParsedSourceSnapshot(
        source_snapshot_id="source-aaaaaaaaaaaaaaaa",
        source_revision="a" * 40,
        parsed_at="2026-07-29T00:00:00Z",
        detected_project_entry_count=1,
        records=[record],
    )
    parsed_snapshot_path = tmp_path / "source-snapshot.json"
    _write_json(parsed_snapshot_path, snapshot.model_dump(mode="json"))

    analysis_directory = (
        tmp_path / "analysis-artifacts" / "project-deadbeef" / "analysis-project-deadbeef-20260729"
    )
    shutil.copytree(ANALYSIS_BUNDLE_FIXTURE, analysis_directory)
    for filename in (
        "project-analysis.json",
        "evidence.json",
        "agent-run.json",
        "source-snapshots.json",
    ):
        artifact_path = analysis_directory / filename
        artifact = json.loads(artifact_path.read_text(encoding="utf-8"))
        artifact["project_id"] = "project-deadbeef"
        if filename == "project-analysis.json":
            artifact["analysis_id"] = "analysis-project-deadbeef-20260729"
        if filename == "agent-run.json":
            artifact["source_fingerprint"] = analysis_input_fingerprint(source_record_input(record))
        _write_json(artifact_path, artifact)

    quality_policy = load_quality_policy(Path("config/quality/defaults.json"))
    quality_policy.publication_guardrails.minimum_projects_per_digest = 1
    return build_serving_bundle(
        parsed_snapshot_path=parsed_snapshot_path,
        analysis_root=tmp_path / "analysis-artifacts",
        serving_root=tmp_path / "serving",
        taxonomy_version="2026.2",
        quality_policy=quality_policy,
    )


def test_analytical_snapshot_is_queryable_reconciled_and_idempotent(
    tmp_path: Path,
) -> None:
    serving_manifest_path = _build_serving_fixture(tmp_path)
    output_root = tmp_path / "analytical"

    manifest_path = build_analytical_snapshot(
        serving_manifest_path=serving_manifest_path,
        output_root=output_root,
    )
    manifest = AnalyticalSnapshotManifest.model_validate_json(
        manifest_path.read_text(encoding="utf-8")
    )

    assert len(manifest.relations) == 24
    assert all(check.passed for check in manifest.reconciliations)
    pointer = json.loads((output_root / "current.json").read_text(encoding="utf-8"))
    assert pointer["manifest_path"] == "current/manifest.json"
    assert manifest_path == output_root / pointer["manifest_path"]
    assert pointer["data_version"] == manifest.data_version
    relation_names = {relation.relation_name for relation in manifest.relations}
    assert {
        "canonical_projects",
        "canonical_source_records",
        "enriched_project_analyses",
        "enriched_claims",
        "enriched_evidence",
        "metric_snapshots",
        "matrix_cells",
        "trend_window_coverage",
        "research_rolling_windows",
        "publications",
    } <= relation_names

    catalog_path = manifest_path.parent / manifest.catalog.path
    with duckdb.connect(catalog_path.as_posix(), read_only=True) as connection:
        assert connection.execute("SELECT count(*) FROM canonical_projects").fetchone()[0] == 1
        assert (
            connection.execute(
                "SELECT count(*) FROM enriched_project_analyses WHERE analysis_status = 'approved'"
            ).fetchone()[0]
            == 1
        )
        assert connection.execute("SELECT count(*) FROM enriched_claims").fetchone()[0] == 3
        assert connection.execute("SELECT count(*) FROM enriched_evidence").fetchone()[0] == 2
        perspective_dimensions = connection.execute(
            "SELECT dimension, value FROM enriched_project_dimensions "
            "WHERE dimension IN ('human_need', 'technical_domain', 'technical_layer') "
            "ORDER BY dimension, value"
        ).fetchall()
        assert perspective_dimensions == [
            ("human_need", "learning_and_growth"),
            ("human_need", "productivity_and_efficiency"),
            ("technical_domain", "application_software"),
            ("technical_domain", "data_processing"),
            ("technical_layer", "application"),
            ("technical_layer", "data"),
        ]

    project_relation = next(
        relation
        for relation in manifest.relations
        if relation.relation_name == "canonical_projects"
    )
    parquet_path = manifest_path.parent / project_relation.parquet_path
    with duckdb.connect() as connection:
        assert (
            connection.execute(
                "SELECT count(*) FROM read_parquet(?)",
                [parquet_path.as_posix()],
            ).fetchone()[0]
            == 1
        )

    assert (
        build_analytical_snapshot(
            serving_manifest_path=serving_manifest_path,
            output_root=output_root,
        )
        == manifest_path
    )


def test_analytical_snapshot_rejects_tampered_parquet_on_reuse(
    tmp_path: Path,
) -> None:
    serving_manifest_path = _build_serving_fixture(tmp_path)
    output_root = tmp_path / "analytical"
    manifest_path = build_analytical_snapshot(
        serving_manifest_path=serving_manifest_path,
        output_root=output_root,
    )
    manifest = AnalyticalSnapshotManifest.model_validate_json(
        manifest_path.read_text(encoding="utf-8")
    )
    parquet_path = manifest_path.parent / manifest.relations[0].parquet_path
    parquet_path.write_bytes(parquet_path.read_bytes() + b"tampered")

    with pytest.raises(ValueError, match="size mismatch"):
        build_analytical_snapshot(
            serving_manifest_path=serving_manifest_path,
            output_root=output_root,
        )


def test_analytical_snapshot_rejects_manifest_paths_outside_version(
    tmp_path: Path,
) -> None:
    serving_manifest_path = _build_serving_fixture(tmp_path)
    output_root = tmp_path / "analytical"
    manifest_path = build_analytical_snapshot(
        serving_manifest_path=serving_manifest_path,
        output_root=output_root,
    )
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["catalog"]["path"] = "../outside.duckdb"
    _write_json(manifest_path, manifest)

    with pytest.raises(ValueError, match="normalized relative POSIX path"):
        build_analytical_snapshot(
            serving_manifest_path=serving_manifest_path,
            output_root=output_root,
        )


def test_analytical_manifest_rejects_relation_path_in_wrong_layer() -> None:
    with pytest.raises(ValueError, match="declared layer"):
        AnalyticalSnapshotManifest.model_validate(
            {
                "schema_version": "1.0",
                "data_version": "data-test",
                "generated_at": "2026-07-29T00:00:00Z",
                "duckdb_version": "1.5.5",
                "catalog": {
                    "path": "catalog.duckdb",
                    "sha256": "a" * 64,
                    "byte_count": 1,
                },
                "relations": [
                    {
                        "layer": "canonical",
                        "relation_name": "canonical_projects",
                        "parquet_path": "metrics/canonical_projects.parquet",
                        "row_count": 1,
                        "sha256": "b" * 64,
                        "byte_count": 1,
                    }
                ],
                "reconciliations": [
                    {
                        "check_id": "project_count_matches",
                        "expected": 1,
                        "actual": 1,
                        "passed": True,
                    }
                ],
            }
        )

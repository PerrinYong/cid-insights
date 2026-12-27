from __future__ import annotations

import hashlib
import json
from datetime import UTC, date, datetime
from pathlib import Path

import pytest
from cid_insights.analytics_identity import analytics_submission_run_id
from cid_insights.contracts.serving import ServingFile, ServingManifest
from cid_insights.contracts.source import SourceFileSnapshot, UpstreamSnapshot
from cid_insights_api.client import (
    analytics_submission,
    raw_snapshot_submission,
    web_release_submission,
)
from cid_insights_api.contracts import (
    AnalyticsDocumentSubmission,
    AnalyticsSubmission,
    ProjectInsightSubmission,
    ServingDocumentSubmission,
    WebReleaseDocumentBatchSubmission,
    canonical_json_bytes,
)
from cid_insights_api.store import _json_text, _payload_sha256
from cid_insights_api.submission_artifacts import (
    iter_web_release_document_batches,
    load_analytics_submission,
    load_project_insight_submission,
    load_raw_snapshot_submission,
    load_web_release_submission,
)


def test_large_analytics_contract_is_not_the_web_document_contract() -> None:
    schema = AnalyticsSubmission.model_json_schema()
    item = schema["properties"]["documents"]["items"]["$ref"].split("/")[-1]
    assert item == AnalyticsDocumentSubmission.__name__
    assert schema["$defs"][item]["properties"]["content"]["maxLength"] == 128_000_000
    assert (
        ServingDocumentSubmission.model_json_schema()["properties"]["content"]["maxLength"]
        == 64_000_000
    )


@pytest.mark.parametrize("model", ["gpt-5.6-terra", "gpt-5.6-sol", "gpt-6.2-sol", "gpt-6.3-astra"])
def test_project_submission_accepts_models_at_or_above_floor(model: str) -> None:
    payload = load_project_insight_submission(Path("tests/fixtures/analysis-bundle")).model_dump(
        mode="json"
    )
    payload["agent_run"]["model"] = model
    assert ProjectInsightSubmission.model_validate(payload).agent_run.model == model


@pytest.mark.parametrize("model", ["gpt-5.5-sol", "deepseek-chat", "unknown"])
def test_project_submission_rejects_models_below_floor(model: str) -> None:
    payload = load_project_insight_submission(Path("tests/fixtures/analysis-bundle")).model_dump(
        mode="json"
    )
    payload["agent_run"]["model"] = model
    with pytest.raises(ValueError, match="GPT-5.6 or later"):
        ProjectInsightSubmission.model_validate(payload)


def test_submission_builder_aliases_match_their_loaders() -> None:
    assert raw_snapshot_submission is load_raw_snapshot_submission
    assert analytics_submission is load_analytics_submission
    assert web_release_submission is load_web_release_submission


def test_analytics_submission_ids_match_their_logical_scope() -> None:
    assert (
        analytics_submission_run_id(
            data_version="data-test",
            research_run_id="analytics-research-test",
            run_type="current",
            period_start=date(2026, 8, 1),
            period_end=date(2026, 8, 1),
        )
        == "analytics-research-test"
    )
    assert (
        analytics_submission_run_id(
            data_version="data-test",
            research_run_id="analytics-research-test",
            run_type="weekly",
            period_start=date(2026, 7, 27),
            period_end=date(2026, 8, 2),
        )
        == "analytics-weekly-2026-07-27-2026-08-02-data-test"
    )


def test_raw_snapshot_upload_preserves_original_line_endings(tmp_path: Path) -> None:
    content = b"# Source\r\n\r\nProject\r\n"
    snapshot_root = tmp_path / "source-test"
    source_path = snapshot_root / "files" / "README.md"
    source_path.parent.mkdir(parents=True)
    source_path.write_bytes(content)
    snapshot = UpstreamSnapshot(
        snapshot_id="source-abc123",
        repository="owner/source",
        repository_url="https://github.com/owner/source.git",
        branch="master",
        revision="a" * 40,
        fetched_at=datetime.now(UTC),
        files=[
            SourceFileSnapshot(
                source_id="consumer",
                source_path="README.md",
                audience="general",
                archived=False,
                sha256=hashlib.sha256(content).hexdigest(),
                byte_count=len(content),
                storage_path="files/README.md",
            )
        ],
    )
    manifest_path = snapshot_root / "snapshot.json"
    manifest_path.write_text(
        json.dumps(snapshot.model_dump(mode="json")),
        encoding="utf-8",
    )

    submission = raw_snapshot_submission(manifest_path)

    assert submission.files[0].content.encode("utf-8") == content


def test_analytics_and_web_release_builders_separate_periodic_data_from_projection(
    tmp_path: Path,
) -> None:
    full_documents = {
        "overview.json": {
            "meta": {
                "source_revision": "a" * 40,
                "source_snapshot_id": "source-abc123",
                "taxonomy_version": "2026.1",
                "quality_policy_version": "1.0",
            },
            "metrics": [],
        },
        "analytics.json": {"distributions": [], "note": '示例\n"汉字" 🚀'},
    }
    full_root = tmp_path / "full"
    full_root.mkdir()
    full_files: list[ServingFile] = []
    for name, payload in full_documents.items():
        content = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        full_root.joinpath(name).write_bytes(content)
        full_files.append(
            ServingFile(
                path=name,
                sha256=hashlib.sha256(content).hexdigest(),
                byte_count=len(content),
            )
        )
    full_manifest = ServingManifest(
        data_version="data-test",
        generated_at=datetime.now(UTC),
        files=full_files,
    )
    full_manifest_path = full_root / "manifest.json"
    full_manifest_path.write_text(
        json.dumps(full_manifest.model_dump(mode="json")),
        encoding="utf-8",
    )

    browser_documents = {
        "overview.json": full_documents["overview.json"],
        "projects/index.json": {"projects": []},
        "projects/pages/001.json": {"projects": []},
        "analytics/overview.json": {"association_rules": [], "research": {"observations": []}},
        "analytics/trends.json": {
            "association_rules": [],
            "research": {"observations": [], "run": {"analytics_run_id": "analytics-test"}},
        },
        "analytics/landscape.json": {"association_rules": [], "research": {"observations": []}},
    }
    browser_root = tmp_path / "browser"
    browser_files: list[ServingFile] = []
    for name, payload in browser_documents.items():
        path = browser_root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        content = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        path.write_bytes(content)
        browser_files.append(
            ServingFile(
                path=name, sha256=hashlib.sha256(content).hexdigest(), byte_count=len(content)
            )
        )
    browser_manifest = ServingManifest(
        data_version="data-test",
        generated_at=datetime.now(UTC),
        files=browser_files,
    )
    browser_manifest_path = browser_root / "manifest.json"
    browser_manifest_path.write_text(
        json.dumps(browser_manifest.model_dump(mode="json")), encoding="utf-8"
    )

    analytics = load_analytics_submission(full_manifest_path, run_type="weekly")
    expected = hashlib.sha256(canonical_json_bytes(analytics.model_dump(mode="json")))
    assert _payload_sha256(analytics) == expected.hexdigest()
    release = load_web_release_submission(
        browser_manifest_path,
        analytics_run_id=analytics.analytics_run_id,
    )

    assert {document.path for document in analytics.documents} == {
        "overview.json",
        "analytics.json",
    }
    batches = list(
        iter_web_release_document_batches(
            browser_manifest_path,
            release_id=release.release_id,
            target_batch_bytes=100,
        )
    )
    assert {document.path for batch in batches for document in batch.documents} == set(
        browser_documents
    )
    assert all(batch.release_id == release.release_id for batch in batches)
    selected_batches = list(
        iter_web_release_document_batches(
            browser_manifest_path,
            release_id=release.release_id,
            selected_paths={"overview.json", "analytics/trends.json"},
            target_batch_bytes=100,
        )
    )
    assert {document.path for batch in selected_batches for document in batch.documents} == {
        "overview.json",
        "analytics/trends.json",
    }
    assert release.project_dataset_fingerprint == next(
        item.sha256 for item in browser_files if item.path == "projects/index.json"
    )


def test_mysql_json_encoder_preserves_nested_contract_structure() -> None:
    manifest = ServingManifest(
        data_version="data-test",
        generated_at=datetime.now(UTC),
        files=[],
    )

    encoded = json.loads(_json_text({"manifest": manifest}))

    assert encoded["manifest"]["data_version"] == "data-test"
    assert isinstance(encoded["manifest"]["files"], list)


@pytest.mark.parametrize(
    ("path", "payload"),
    [
        ("private/canonical.json", {}),
        ("analytics/observations/current.json", {}),
        ("analytics/association-rules/current.json", {}),
        ("analytics/chart.json", {"research": {"observations": [{"value": 1}]}}),
        ("analytics/chart.json", {"nested": {"association_rules": [{"lift": 2}]}}),
    ],
)
def test_web_release_document_gate_rejects_full_analytics_material(
    path: str,
    payload: dict,
) -> None:
    with pytest.raises(ValueError):
        WebReleaseDocumentBatchSubmission(
            release_id="web-release-test",
            documents=[
                ServingDocumentSubmission(
                    path=path,
                    content=json.dumps(payload),
                )
            ],
        )


def test_web_release_document_gate_enforces_a_500_kilobyte_ceiling() -> None:
    with pytest.raises(ValueError, match="exceeds 500000 bytes"):
        WebReleaseDocumentBatchSubmission(
            release_id="web-release-test",
            documents=[
                ServingDocumentSubmission(
                    path="projects/search/001.json",
                    content=json.dumps({"value": "x" * 500_000}),
                )
            ],
        )

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

import pytest
from cid_insights.contracts.serving import ServingFile, ServingManifest
from cid_insights.contracts.source import SourceFileSnapshot, UpstreamSnapshot
from cid_insights_api.client import (
    analytics_submission,
    publication_submission,
    raw_snapshot_submission,
    web_release_submission,
)
from cid_insights_api.contracts import (
    PublicationDocumentSubmission,
    PublicationSubmission,
)
from cid_insights_api.store import _json_text
from cid_insights_api.submission_artifacts import (
    load_analytics_submission,
    load_publication_submission,
    load_raw_snapshot_submission,
    load_web_release_submission,
)
from pydantic import ValidationError


def test_original_submission_builder_imports_remain_compatible() -> None:
    assert raw_snapshot_submission is load_raw_snapshot_submission
    assert publication_submission is load_publication_submission
    assert analytics_submission is load_analytics_submission
    assert web_release_submission is load_web_release_submission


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


def test_publication_submission_verifies_exact_serving_bytes(tmp_path: Path) -> None:
    content = b'{\r\n  "schema_version": "1.0"\r\n}\r\n'
    document_path = tmp_path / "overview.json"
    document_path.write_bytes(content)
    manifest = ServingManifest(
        data_version="data-test",
        generated_at=datetime.now(UTC),
        files=[
            ServingFile(
                path="overview.json",
                sha256=hashlib.sha256(content).hexdigest(),
                byte_count=len(content),
            )
        ],
    )
    manifest_path = tmp_path / "manifest.json"
    manifest_path.write_text(
        json.dumps(manifest.model_dump(mode="json")),
        encoding="utf-8",
    )

    submission = publication_submission(manifest_path)

    assert submission.documents[0].content.encode("utf-8") == content

    with pytest.raises(ValidationError, match="mismatch"):
        PublicationSubmission(
            manifest=manifest,
            documents=[
                PublicationDocumentSubmission(
                    path="overview.json",
                    content='{"schema_version":"changed"}',
                )
            ],
        )


def test_analytics_and_web_release_builders_separate_periodic_data_from_projection(
    tmp_path: Path,
) -> None:
    documents = {
        "overview.json": {
            "meta": {
                "source_revision": "a" * 40,
                "source_snapshot_id": "source-abc123",
                "taxonomy_version": "2026.1",
                "quality_policy_version": "1.0",
            },
            "metrics": [],
        },
        "analytics.json": {"distributions": []},
        "projects.json": {"projects": []},
    }
    files: list[ServingFile] = []
    for name, payload in documents.items():
        content = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        tmp_path.joinpath(name).write_bytes(content)
        files.append(
            ServingFile(
                path=name,
                sha256=hashlib.sha256(content).hexdigest(),
                byte_count=len(content),
            )
        )
    manifest = ServingManifest(
        data_version="data-test",
        generated_at=datetime.now(UTC),
        files=files,
    )
    manifest_path = tmp_path / "manifest.json"
    manifest_path.write_text(
        json.dumps(manifest.model_dump(mode="json")),
        encoding="utf-8",
    )

    analytics = load_analytics_submission(manifest_path, run_type="weekly")
    release = load_web_release_submission(
        manifest_path,
        analytics_run_id=analytics.analytics_run_id,
    )

    assert {document.path for document in analytics.documents} == {
        "overview.json",
        "analytics.json",
    }
    assert {document.path for document in release.documents} == set(documents)
    assert release.project_dataset_fingerprint == next(
        item.sha256 for item in files if item.path == "projects.json"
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

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

import pytest
from cid_insights.contracts.serving import ServingFile, ServingManifest
from cid_insights.contracts.source import SourceFileSnapshot, UpstreamSnapshot
from cid_insights_api.client import publication_submission, raw_snapshot_submission
from cid_insights_api.contracts import (
    PublicationDocumentSubmission,
    PublicationSubmission,
)
from cid_insights_api.submission_artifacts import (
    load_publication_submission,
    load_raw_snapshot_submission,
)
from pydantic import ValidationError


def test_original_submission_builder_imports_remain_compatible() -> None:
    assert raw_snapshot_submission is load_raw_snapshot_submission
    assert publication_submission is load_publication_submission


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

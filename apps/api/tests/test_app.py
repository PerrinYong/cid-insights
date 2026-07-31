from __future__ import annotations

from typing import Any

from cid_insights.storage.rds import RdsSettings
from cid_insights_api.app import create_app
from cid_insights_api.settings import ApiSettings
from fastapi.testclient import TestClient


class FakeStore:
    def __init__(self) -> None:
        self.submissions: list[tuple[str, str]] = []

    def health(self) -> dict[str, Any]:
        return {"status": "ok", "database_name": "test"}

    def current_publication(self) -> dict[str, Any] | None:
        return {"data_version": "data-test", "manifest": {"schema_version": "1.0"}}

    def current_publication_document(self, path: str) -> dict[str, Any] | None:
        if path == "overview.json":
            return {"schema_version": "1.0", "meta": {"data_version": "data-test"}}
        return None


def test_health_and_public_documents_are_readable_without_writer_auth() -> None:
    client = TestClient(create_app(store=FakeStore()))

    assert client.get("/health").json()["status"] == "ok"
    assert client.get("/api/v1/publications/current").status_code == 200
    assert (
        client.get("/api/v1/publications/current/documents/overview.json").json()["schema_version"]
        == "1.0"
    )
    assert client.get("/api/v1/publications/current/documents/missing.json").status_code == 404


def test_unsafe_publication_document_paths_are_rejected() -> None:
    client = TestClient(create_app(store=FakeStore()))

    assert (
        client.get("/api/v1/publications/current/documents/%2E%2E/secrets.json").status_code == 400
    )


def test_write_api_is_closed_when_no_write_token_is_configured() -> None:
    client = TestClient(create_app(store=FakeStore()))

    response = client.post(
        "/api/v1/submissions/raw-snapshots",
        headers={"Idempotency-Key": "snapshot-test"},
        json={},
    )

    assert response.status_code == 503


def test_write_api_requires_the_configured_bearer_token() -> None:
    settings = ApiSettings(
        rds=RdsSettings(dsn="postgresql://unused"),
        write_token="a" * 32,
        cors_origins=(),
    )
    client = TestClient(create_app(store=FakeStore(), settings=settings))

    unauthorized = client.post(
        "/api/v1/submissions/raw-snapshots",
        headers={"Idempotency-Key": "snapshot-test"},
        json={},
    )
    authenticated = client.post(
        "/api/v1/submissions/raw-snapshots",
        headers={
            "Authorization": f"Bearer {'a' * 32}",
            "Idempotency-Key": "snapshot-test",
        },
        json={},
    )

    assert unauthorized.status_code == 401
    assert authenticated.status_code == 422
    assert "input" not in authenticated.text


def test_write_api_rejects_payloads_above_the_configured_limit() -> None:
    settings = ApiSettings(
        rds=RdsSettings(dsn="postgresql://unused"),
        write_token="a" * 32,
        cors_origins=(),
        max_upload_bytes=10,
    )
    client = TestClient(create_app(store=FakeStore(), settings=settings))

    response = client.post(
        "/api/v1/submissions/raw-snapshots",
        headers={
            "Authorization": f"Bearer {'a' * 32}",
            "Idempotency-Key": "snapshot-test",
        },
        content=b"x" * 11,
    )

    assert response.status_code == 413

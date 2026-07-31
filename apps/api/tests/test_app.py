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

    def current_insight_reports(self) -> list[dict[str, Any]]:
        return [{"report_id": "macro-report-test", "review_status": "approved"}]

    def insight_report(self, report_id: str) -> dict[str, Any] | None:
        if report_id == "macro-report-test":
            return {"report_id": report_id, "review_status": "approved"}
        return None


def test_health_and_public_documents_are_readable_without_writer_auth() -> None:
    client = TestClient(create_app(store=FakeStore()))

    assert client.get("/health").json()["status"] == "ok"
    assert client.get("/api/v1/publications/current").status_code == 200
    assert client.get("/api/v1/reports").json()["reports"][0]["review_status"] == "approved"
    assert client.get("/api/v1/reports/macro-report-test").status_code == 200
    assert client.get("/api/v1/reports/missing").status_code == 404
    assert (
        client.get("/api/v1/publications/current/documents/overview.json").json()["schema_version"]
        == "1.0"
    )
    assert client.get("/api/v1/publications/current/documents/missing.json").status_code == 404


def test_openapi_keeps_the_public_routes_and_submission_header_contract() -> None:
    schema = create_app(store=FakeStore()).openapi()

    assert set(schema["paths"]) == {
        "/health",
        "/api/v1/publications/current",
        "/api/v1/publications/current/documents/{document_path}",
        "/api/v1/reports",
        "/api/v1/reports/{report_id}",
        "/api/v1/submissions/raw-snapshots",
        "/api/v1/submissions/normalized-snapshots",
        "/api/v1/submissions/project-insights",
        "/api/v1/submissions/analytics",
        "/api/v1/submissions/reports",
        "/api/v1/submissions/web-releases",
        "/api/v1/submissions/publications",
        "/api/v1/submissions/macro-insights",
    }
    for route in (
        "/api/v1/submissions/raw-snapshots",
        "/api/v1/submissions/normalized-snapshots",
        "/api/v1/submissions/project-insights",
        "/api/v1/submissions/analytics",
        "/api/v1/submissions/reports",
        "/api/v1/submissions/web-releases",
        "/api/v1/submissions/publications",
        "/api/v1/submissions/macro-insights",
    ):
        parameters = schema["paths"][route]["post"]["parameters"]
        idempotency_header = next(
            parameter for parameter in parameters if parameter["name"] == "Idempotency-Key"
        )
        assert idempotency_header["in"] == "header"
        assert idempotency_header["required"] is True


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
        rds=RdsSettings(dsn="mysql://unused/cid_insights"),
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
        rds=RdsSettings(dsn="mysql://unused/cid_insights"),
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

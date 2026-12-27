from __future__ import annotations

import gzip
from typing import Any

from cid_insights_api.app import create_app
from cid_insights_api.database.mysql import MySqlSettings
from cid_insights_api.settings import ApiSettings
from cid_insights_api.store import WebReleaseDocument
from fastapi.testclient import TestClient


class FakeStore:
    def __init__(self) -> None:
        self.submissions: list[tuple[str, str]] = []

    def health(self) -> dict[str, Any]:
        return {"status": "ok", "database_name": "test"}

    def current_web_release(self) -> dict[str, Any] | None:
        return {
            "release_id": "web-release-data-test-browser",
            "data_version": "data-test",
            "manifest_sha256": "b" * 64,
        }

    def current_web_release_document(self, path: str) -> WebReleaseDocument | None:
        if path in {"overview.json", "analysis-health.json", "presentation-coverage.json"}:
            return WebReleaseDocument(
                release_id="web-release-data-test-browser",
                path=path,
                sha256="c" * 64,
                byte_count=61,
                content='{"schema_version":"1.0","meta":{"data_version":"data-test"}}',
            )
        return None

    def web_release_document(self, release_id: str, path: str) -> WebReleaseDocument | None:
        if release_id != "web-release-data-test-browser":
            return None
        return self.current_web_release_document(path)

    def current_insight_reports(self) -> list[dict[str, Any]]:
        return [
            {
                "report_id": "macro-report-test",
                "report_type": "monthly",
                "validation_status": "validated",
            }
        ]

    def insight_report(self, report_id: str) -> dict[str, Any] | None:
        if report_id == "macro-report-test":
            return {
                "report_id": report_id,
                "report_type": "monthly",
                "validation_status": "validated",
            }
        return None

    def submit_web_release_documents(
        self, submission: Any, *, idempotency_key: str
    ) -> dict[str, Any]:
        self.submissions.append((submission.release_id, idempotency_key))
        return {
            "submission_id": "submission-test",
            "submission_kind": "web_release_document_batch",
            "idempotency_key": idempotency_key,
            "payload_sha256": "a" * 64,
            "resource_id": submission.release_id,
            "replayed": False,
        }

    def plan_web_release(self, request: Any) -> dict[str, Any]:
        total_byte_count = sum(item.byte_count for item in request.manifest.files)
        return {
            "schema_version": "1.0",
            "release_id": request.release_id,
            "document_count": len(request.manifest.files),
            "total_byte_count": total_byte_count,
            "upload_documents": request.manifest.files,
            "upload_byte_count": total_byte_count,
            "reusable_document_count": 0,
            "reusable_byte_count": 0,
        }


def test_health_and_public_documents_are_readable_without_writer_auth() -> None:
    client = TestClient(create_app(store=FakeStore()))

    assert client.get("/health").json()["status"] == "ok"
    assert client.get("/api/v1/web-releases/current").status_code == 200
    assert client.get("/api/v1/reports").json()["reports"][0]["validation_status"] == "validated"
    assert client.get("/api/v1/reports/macro-report-test").status_code == 200
    assert client.get("/api/v1/reports/missing").status_code == 404
    assert (
        client.get("/api/v1/web-releases/current/documents/overview.json").json()["schema_version"]
        == "1.0"
    )
    versioned = client.get(
        "/api/v1/web-releases/web-release-data-test-browser/documents/overview.json"
    )
    assert versioned.status_code == 200
    assert versioned.headers["cache-control"] == "public, max-age=31536000, immutable"
    assert versioned.headers["etag"] == f'W/"{"c" * 64}"'
    assert (
        client.get(
            "/api/v1/web-releases/web-release-data-test-browser/documents/overview.json",
            headers={"If-None-Match": versioned.headers["etag"]},
        ).status_code
        == 304
    )
    assert client.get("/api/v1/web-releases/current/documents/missing.json").status_code == 404


def test_report_projects_are_release_scoped_filtered_and_cacheable() -> None:
    class ReportStore(FakeStore):
        def web_release_document(self, release_id: str, path: str) -> WebReleaseDocument | None:
            if release_id != "r1":
                return None
            if path == "projects/references.json":
                content = (
                    '{"projects":[{"project_id":"a","project_name":"项目甲","extra":"omit"},'
                    '{"project_id":"b","project_name":"乙"}]}'
                )
            elif path == "analytics/trends.json":
                content = '{"insight_candidates":[{"representative_project_ids":["b","b"]}]}'
            elif path == "macro-reports/macro-report-test.json":
                content = (
                    '{"report":{"report_id":"macro-report-test","report_type":"monthly"},'
                    '"evidence":{"claims":[{"project_ids":["a","a","missing"]}]}}'
                )
            elif path == "macro-reports/macro-report-week.json":
                content = '{"report":{"report_id":"macro-report-week","report_type":"weekly"}}'
            else:
                return None
            return WebReleaseDocument(release_id, path, "c" * 64, len(content.encode()), content)

    client = TestClient(create_app(store=ReportStore()))
    url = "/api/v1/web-releases/r1/reports/macro-report-test/projects"
    response = client.get(url)
    assert response.json() == {
        "schema_version": "1.0",
        "projects": [{"project_id": "a", "project_name": "项目甲"}],
    }
    assert "immutable" in response.headers["cache-control"]
    cached = client.get(url, headers={"If-None-Match": response.headers["etag"]})
    assert cached.status_code == 304
    assert client.get(url.replace("r1", "r2")).status_code == 404
    assert client.get(url.replace("-test", "-week")).status_code == 404
    assert client.get(url.replace("macro-report-test", "index")).status_code == 404
    trend_url = "/api/v1/web-releases/r1/trends/projects"
    trends = client.get(trend_url)
    assert trends.json()["projects"] == [{"project_id": "b", "project_name": "乙"}]
    assert (
        client.get(trend_url, headers={"If-None-Match": trends.headers["etag"]}).status_code == 304
    )
    assert client.get(trend_url.replace("r1", "r2")).status_code == 404


def test_openapi_keeps_the_public_routes_and_submission_header_contract() -> None:
    schema = create_app(store=FakeStore()).openapi()

    assert set(schema["paths"]) == {
        "/health",
        "/api/v1/web-releases/current",
        "/api/v1/web-releases/current/documents/{document_path}",
        "/api/v1/web-releases/{release_id}/documents/{document_path}",
        "/api/v1/web-releases/{release_id}/projects/search",
        "/api/v1/web-releases/{release_id}/projects/catalog",
        "/api/v1/web-releases/{release_id}/projects/names",
        "/api/v1/web-releases/{release_id}/research-pages/{group}/{collection}/{page}",
        "/api/v1/web-releases/{release_id}/reports/{report_id}/projects",
        "/api/v1/web-releases/{release_id}/trends/projects",
        "/api/v1/admin/web-releases/current/documents/{document_path}",
        "/api/v1/reports",
        "/api/v1/reports/{report_id}",
        "/api/v1/submissions/raw-snapshots",
        "/api/v1/submissions/normalized-snapshots",
        "/api/v1/submissions/project-insights",
        "/api/v1/submissions/analytics",
        "/api/v1/submissions/reports",
        "/api/v1/submissions/web-release-plan",
        "/api/v1/submissions/web-release-documents",
        "/api/v1/submissions/web-releases",
    }
    for route in (
        "/api/v1/submissions/raw-snapshots",
        "/api/v1/submissions/normalized-snapshots",
        "/api/v1/submissions/project-insights",
        "/api/v1/submissions/analytics",
        "/api/v1/submissions/reports",
        "/api/v1/submissions/web-release-documents",
        "/api/v1/submissions/web-releases",
    ):
        parameters = schema["paths"][route]["post"]["parameters"]
        idempotency_header = next(
            parameter for parameter in parameters if parameter["name"] == "Idempotency-Key"
        )
        assert idempotency_header["in"] == "header"
        assert idempotency_header["required"] is True

    plan_parameters = schema["paths"]["/api/v1/submissions/web-release-plan"]["post"].get(
        "parameters", []
    )
    assert all(parameter["name"] != "Idempotency-Key" for parameter in plan_parameters)


def test_unsafe_web_release_document_paths_are_rejected() -> None:
    client = TestClient(create_app(store=FakeStore()))

    assert (
        client.get("/api/v1/web-releases/current/documents/%2E%2E/secrets.json").status_code == 400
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
        mysql=MySqlSettings(dsn="mysql://unused/cid_insights"),
        write_token="a" * 32,
        admin_token="b" * 32,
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


def test_admin_documents_require_the_dedicated_bearer_token() -> None:
    settings = ApiSettings(
        mysql=MySqlSettings(dsn="mysql://unused/cid_insights"),
        write_token="a" * 32,
        admin_token="b" * 32,
        cors_origins=(),
    )
    client = TestClient(create_app(store=FakeStore(), settings=settings))

    public = client.get("/api/v1/web-releases/current/documents/analysis-health.json")
    unauthorized = client.get("/api/v1/admin/web-releases/current/documents/analysis-health.json")
    wrong_scope = client.get(
        "/api/v1/admin/web-releases/current/documents/analysis-health.json",
        headers={"Authorization": f"Bearer {'a' * 32}"},
    )
    authenticated = client.get(
        "/api/v1/admin/web-releases/current/documents/analysis-health.json",
        headers={"Authorization": f"Bearer {'b' * 32}"},
    )

    assert public.status_code == 404
    assert unauthorized.status_code == 401
    assert wrong_scope.status_code == 401
    assert authenticated.status_code == 200
    assert authenticated.headers["cache-control"] == "private, no-store"

    public_coverage = client.get(
        "/api/v1/web-releases/current/documents/presentation-coverage.json"
    )
    administrator_coverage = client.get(
        "/api/v1/admin/web-releases/current/documents/presentation-coverage.json",
        headers={"Authorization": f"Bearer {'b' * 32}"},
    )
    assert public_coverage.status_code == 404
    assert administrator_coverage.status_code == 200


def test_write_api_rejects_payloads_above_the_configured_limit() -> None:
    settings = ApiSettings(
        mysql=MySqlSettings(dsn="mysql://unused/cid_insights"),
        write_token="a" * 32,
        admin_token="b" * 32,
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


def test_authenticated_web_release_document_batch_is_staged() -> None:
    store = FakeStore()
    settings = ApiSettings(
        mysql=MySqlSettings(dsn="mysql://unused/cid_insights"),
        write_token="a" * 32,
        admin_token="b" * 32,
        cors_origins=(),
    )
    client = TestClient(create_app(store=store, settings=settings))

    response = client.post(
        "/api/v1/submissions/web-release-documents",
        headers={
            "Authorization": f"Bearer {'a' * 32}",
            "Idempotency-Key": "web-release-data-test-documents-0001",
        },
        json={
            "release_id": "web-release-data-test",
            "documents": [{"path": "overview.json", "content": '{"ok":true}'}],
        },
    )

    assert response.status_code == 201
    assert response.json()["submission_kind"] == "web_release_document_batch"
    assert store.submissions == [("web-release-data-test", "web-release-data-test-documents-0001")]


def test_authenticated_gzip_submission_is_decompressed_before_validation() -> None:
    store = FakeStore()
    settings = ApiSettings(
        mysql=MySqlSettings(dsn="mysql://unused/cid_insights"),
        write_token="a" * 32,
        admin_token="b" * 32,
        cors_origins=(),
    )
    client = TestClient(create_app(store=store, settings=settings))
    payload = gzip.compress(
        b'{"release_id":"web-release-data-test","documents":'
        b'[{"path":"overview.json","content":"{\\"ok\\":true}"}]}'
    )

    response = client.post(
        "/api/v1/submissions/web-release-documents",
        headers={
            "Authorization": f"Bearer {'a' * 32}",
            "Content-Type": "application/json",
            "Content-Encoding": "gzip",
            "Idempotency-Key": "web-release-data-test-documents-0001",
        },
        content=payload,
    )

    assert response.status_code == 201
    assert store.submissions == [("web-release-data-test", "web-release-data-test-documents-0001")]


def test_analytics_archive_checks_auth_size_and_schema() -> None:
    app = create_app(store=FakeStore())
    app.state.write_token = "a" * 32
    app.state.max_upload_bytes = 256
    client = TestClient(app)
    path = "/api/v1/submissions/analytics"
    headers = {"Content-Type": "application/gzip", "Idempotency-Key": "analytics-sample"}
    bomb = gzip.compress(b"x" * 4096)
    assert client.post(path, headers=headers, content=bomb).status_code == 401
    headers["Authorization"] = "Bearer " + "a" * 32
    assert client.post(path, headers=headers, content=bomb).status_code == 413
    assert client.post(path, headers=headers, content=b"invalid").status_code == 400
    invalid = gzip.compress(b'{"private":"never-echo-this"}')
    result = client.post(path, headers=headers, content=invalid)
    assert result.status_code == 422
    assert "never-echo-this" not in result.text


def test_gzip_submission_limit_applies_to_decompressed_content() -> None:
    settings = ApiSettings(
        mysql=MySqlSettings(dsn="mysql://unused/cid_insights"),
        write_token="a" * 32,
        admin_token="b" * 32,
        cors_origins=(),
        max_upload_bytes=100,
    )
    client = TestClient(create_app(store=FakeStore(), settings=settings))

    response = client.post(
        "/api/v1/submissions/raw-snapshots",
        headers={
            "Authorization": f"Bearer {'a' * 32}",
            "Content-Encoding": "gzip",
            "Idempotency-Key": "snapshot-test",
        },
        content=gzip.compress(b"x" * 101),
    )

    assert response.status_code == 413

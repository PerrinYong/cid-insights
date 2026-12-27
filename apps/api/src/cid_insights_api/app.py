from __future__ import annotations

import asyncio
import gzip
import json
import logging
import os
import re
import zlib
from collections.abc import Awaitable, Callable
from contextlib import asynccontextmanager
from io import BytesIO
from pathlib import PurePosixPath
from threading import Lock
from typing import Annotated, Any

from fastapi import BackgroundTasks, FastAPI, HTTPException, Query, Request, Response
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import ValidationError
from pydantic_core import from_json

from cid_insights_api.contracts import (
    AnalyticsSubmission,
    InsightReportSubmission,
    NormalizedSnapshotSubmission,
    ProjectInsightSubmission,
    RawSnapshotSubmission,
    SubmissionReceipt,
    WebReleaseDocumentBatchSubmission,
    WebReleaseSubmission,
    WebReleaseUploadPlan,
    WebReleaseUploadPlanRequest,
)
from cid_insights_api.dependencies import (
    AdminAuthorizationDependency,
    ApiStoreDependency,
    IdempotencyKey,
    WriteAuthorizationDependency,
)
from cid_insights_api.errors import ResourceDependencyMissing, SubmissionConflict
from cid_insights_api.project_search import DirectoryCache, ProjectDirectory, ProjectQuery
from cid_insights_api.settings import ApiSettings
from cid_insights_api.sitemap import build as build_sitemap
from cid_insights_api.store import ApiStore, MySqlApiStore, WebReleaseDocument


def _validated_web_document_path(path: str) -> str:
    parsed = PurePosixPath(path)
    if parsed.is_absolute() or ".." in parsed.parts or path.startswith("."):
        raise HTTPException(status_code=400, detail="invalid Web Release document path")
    if parsed.suffix != ".json":
        raise HTTPException(status_code=400, detail="Web Release documents must be JSON")
    return parsed.as_posix()


def _weak_etag(value: str) -> str:
    return f'W/"{value}"'


ADMIN_ONLY_WEB_DOCUMENTS = frozenset(
    {
        "analysis-health.json",
        "data-health.json",
        "presentation-coverage.json",
        "version-history.json",
    }
)


def _decompress_gzip_with_limit(payload: bytes, *, byte_limit: int) -> bytes:
    chunks: list[bytes] = []
    byte_count = 0
    with gzip.GzipFile(fileobj=BytesIO(payload)) as stream:
        while chunk := stream.read(min(1_048_576, byte_limit + 1 - byte_count)):
            chunks.append(chunk)
            byte_count += len(chunk)
            if byte_count > byte_limit:
                raise OverflowError("decompressed submission exceeds the configured upload limit")
    return b"".join(chunks)


def _public_report(report: dict[str, Any]) -> bool:
    report_type = report.get("report_type")
    if report_type is None and isinstance(report.get("report"), dict):
        report_type = report["report"].get("report_type")
    return report_type != "weekly"


def _etag_matches(request: Request, etag: str) -> bool:
    return etag in {item.strip() for item in request.headers.get("if-none-match", "").split(",")}


def _web_document_response(
    request: Request,
    document: WebReleaseDocument,
    *,
    immutable: bool,
) -> Response:
    etag = _weak_etag(document.sha256)
    cache_control = (
        "public, max-age=31536000, immutable" if immutable else "public, no-cache, must-revalidate"
    )
    headers = {"Cache-Control": cache_control, "ETag": etag}
    if _etag_matches(request, etag):
        return Response(status_code=304, headers=headers)
    return Response(
        content=document.content,
        media_type="application/json",
        headers=headers,
    )


def create_app(
    *,
    store: ApiStore | None = None,
    settings: ApiSettings | None = None,
) -> FastAPI:
    configuration_error: str | None = None
    if settings is None and store is None:
        try:
            settings = ApiSettings.from_environment()
        except ValueError as error:
            configuration_error = str(error)
    if store is None and settings is not None:
        store = MySqlApiStore(settings.mysql)

    directories = DirectoryCache()

    def warm_projects() -> None:
        if not isinstance(store, MySqlApiStore):
            return
        try:
            current = store.current_web_release()
            if current:
                directories.get(store, current["release_id"])
        except Exception:
            logging.exception("Project index warmup failed; the next query will retry")

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        task = asyncio.create_task(asyncio.to_thread(warm_projects))
        try:
            yield
        finally:
            await task
            if isinstance(store, MySqlApiStore):
                await asyncio.to_thread(store.close_public_reads)

    application = FastAPI(
        lifespan=lifespan,
        title="CID Insights API",
        version="1.3.0",
        description=("Public read API and authenticated submission boundary for CID Insights."),
    )
    application.state.store = store
    application.state.write_token = settings.write_token if settings is not None else None
    application.state.admin_token = settings.admin_token if settings is not None else None
    application.state.configuration_error = configuration_error
    application.state.max_upload_bytes = (
        settings.max_upload_bytes if settings is not None else 67_108_864
    )

    if settings is not None and settings.cors_origins:
        application.add_middleware(
            CORSMiddleware,
            allow_origins=list(settings.cors_origins),
            allow_credentials=False,
            allow_methods=["GET"],
            allow_headers=["Accept", "Authorization", "Content-Type"],
        )

    @application.middleware("http")
    async def reject_oversized_submission(
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        if request.method == "POST":
            content_length = request.headers.get("content-length")
            if content_length is not None:
                try:
                    byte_count = int(content_length)
                except ValueError:
                    return JSONResponse(
                        status_code=400,
                        content={"detail": "invalid Content-Length"},
                    )
                if byte_count > request.app.state.max_upload_bytes:
                    return JSONResponse(
                        status_code=413,
                        content={"detail": "submission exceeds the configured upload limit"},
                    )
            content_encoding = request.headers.get("content-encoding", "identity").lower()
            if content_encoding not in {"identity", "gzip"}:
                return JSONResponse(
                    status_code=415,
                    content={"detail": "unsupported submission content encoding"},
                )
            if content_encoding == "gzip":
                try:
                    decompressed_body = _decompress_gzip_with_limit(
                        await request.body(),
                        byte_limit=request.app.state.max_upload_bytes,
                    )
                except (OSError, EOFError, zlib.error):
                    return JSONResponse(
                        status_code=400,
                        content={"detail": "invalid gzip submission"},
                    )
                except OverflowError:
                    return JSONResponse(
                        status_code=413,
                        content={"detail": "submission exceeds the configured upload limit"},
                    )
                request._body = decompressed_body  # noqa: SLF001
                del decompressed_body
                try:
                    return await call_next(request)
                finally:
                    # Starlette can retain the middleware request until the next GC
                    # cycle. Do not pin a full analytics body across periodic uploads.
                    request._body = b""  # noqa: SLF001
        return await call_next(request)

    @application.exception_handler(SubmissionConflict)
    async def submission_conflict_handler(
        _request: Request,
        error: SubmissionConflict,
    ) -> JSONResponse:
        return JSONResponse(status_code=409, content={"detail": str(error)})

    @application.exception_handler(ResourceDependencyMissing)
    async def dependency_missing_handler(
        _request: Request,
        error: ResourceDependencyMissing,
    ) -> JSONResponse:
        return JSONResponse(status_code=422, content={"detail": str(error)})

    @application.exception_handler(RequestValidationError)
    async def request_validation_handler(
        _request: Request,
        error: RequestValidationError,
    ) -> JSONResponse:
        # Do not echo submitted analysis text or raw source content in API errors or logs.
        detail = [
            {
                "type": item["type"],
                "loc": item["loc"],
                "msg": item["msg"],
            }
            for item in error.errors()
        ]
        return JSONResponse(status_code=422, content={"detail": detail})

    @application.get("/health")
    def health(configured_store: ApiStoreDependency) -> dict[str, Any]:
        return configured_store.health()

    # Per-worker single-entry cache. Read the pointer on every request, including HEAD.
    sitemap_lock = Lock()
    sitemap_cache: tuple[tuple[str, str], bytes] | None = None
    public_origin = os.environ.get("CID_API_BASE_URL", "").rstrip("/")

    @application.api_route("/sitemap.xml", methods=["GET", "HEAD"], include_in_schema=False)
    def sitemap(request: Request, configured_store: ApiStoreDependency) -> Response:
        nonlocal sitemap_cache
        try:
            with sitemap_lock:
                current = configured_store.current_web_release()
                if not current:
                    raise ValueError("No public Web Release")
                rid = current["release_id"]
                key = (rid, current["data_version"])
                if sitemap_cache is None or sitemap_cache[0] != key:

                    def read(path: str) -> dict:
                        if path == "current":
                            return configured_store.current_web_release() or {}
                        prefix = f"{rid}/documents/"
                        if not path.startswith(prefix):
                            raise ValueError("Release changed")
                        doc = configured_store.web_release_document(rid, path[len(prefix) :])
                        if doc is None or doc.release_id != rid:
                            raise ValueError("Missing or inconsistent public document")
                        return json.loads(doc.content)

                    available = configured_store.web_release_paths(rid)
                    sitemap_cache = key, build_sitemap(public_origin, read, available=available)
                xml = sitemap_cache[1]
        except Exception as exc:
            logging.getLogger(__name__).exception("Public sitemap unavailable")
            raise HTTPException(
                status_code=503,
                detail="Sitemap unavailable",
                headers={"Retry-After": "60", "Cache-Control": "no-store"},
            ) from exc
        headers = {"Cache-Control": "no-cache, must-revalidate", "X-CID-Release": rid}
        headers["Content-Length"] = str(len(xml))
        return Response(
            content=xml if request.method == "GET" else b"",
            media_type="application/xml",
            headers=headers,
        )

    @application.get("/api/v1/web-releases/current")
    def current_web_release(
        request: Request,
        configured_store: ApiStoreDependency,
    ) -> Response:
        release = configured_store.current_web_release()
        if release is None:
            raise HTTPException(status_code=404, detail="no current Web Release")
        etag = _weak_etag(
            str(
                release.get("manifest_sha256")
                or release.get("release_id")
                or release["data_version"]
            )
        )
        headers = {"Cache-Control": "no-cache, must-revalidate", "ETag": etag}
        if _etag_matches(request, etag):
            return Response(status_code=304, headers=headers)
        return JSONResponse(content=jsonable_encoder(release), headers=headers)

    @application.get("/api/v1/web-releases/current/documents/{document_path:path}")
    def current_web_release_document(
        document_path: str,
        request: Request,
        configured_store: ApiStoreDependency,
    ) -> Response:
        safe_path = _validated_web_document_path(document_path)
        if safe_path in ADMIN_ONLY_WEB_DOCUMENTS:
            raise HTTPException(status_code=404, detail="Web Release document not found")
        document = configured_store.current_web_release_document(safe_path)
        if document is None:
            raise HTTPException(status_code=404, detail="Web Release document not found")
        return _web_document_response(request, document, immutable=False)

    @application.get("/api/v1/web-releases/{release_id}/documents/{document_path:path}")
    def web_release_document(
        release_id: str,
        document_path: str,
        request: Request,
        configured_store: ApiStoreDependency,
    ) -> Response:
        safe_path = _validated_web_document_path(document_path)
        if safe_path in ADMIN_ONLY_WEB_DOCUMENTS:
            raise HTTPException(status_code=404, detail="Web Release document not found")
        document = configured_store.web_release_document(release_id, safe_path)
        if document is None:
            raise HTTPException(status_code=404, detail="Web Release document not found")
        return _web_document_response(request, document, immutable=True)

    @application.get("/api/v1/web-releases/{release_id}/projects/catalog")
    def project_catalog(
        release_id: str,
        configured_store: ApiStoreDependency,
    ) -> Response:
        """Keep long free-form pricing descriptions out of the initial controls."""
        doc = configured_store.web_release_document(release_id, "projects/index.json")
        if not doc:
            raise HTTPException(404, "Missing project catalog")
        catalog = from_json(doc.content)
        facets = catalog["facets"]
        facets["pricing_model"] = [
            v for v in facets.get("pricing_model", []) if re.fullmatch("[a-z_]+", v)
        ]
        return JSONResponse(catalog, headers={"Cache-Control": "public, max-age=86400"})

    def public_directory(store: ApiStore, release_id: str) -> ProjectDirectory:
        try:
            return directories.get(store, release_id)
        except (KeyError, ValueError, TypeError) as exc:
            raise HTTPException(503, "Incomplete project index") from exc

    @application.get("/api/v1/web-releases/{release_id}/projects/names")
    def selected_project_names(
        release_id: str,
        configured_store: ApiStoreDependency,
        ids: Annotated[list[str], Query(min_length=1, max_length=40)],
    ) -> Response:
        """Resolve one visible batch of project links, without project bodies."""
        if any(not re.fullmatch(r"project-[A-Za-z0-9_-]{1,120}", key) for key in ids):
            raise HTTPException(400, "Invalid project ID")
        directory = public_directory(configured_store, release_id)
        return JSONResponse(
            {
                "release_id": release_id,
                "data_version": directory.meta["data_version"],
                "names": {key: directory.names[key] for key in ids if key in directory.names},
            },
            headers={"Cache-Control": "private, max-age=86400, immutable"},
        )

    @application.get("/api/v1/web-releases/{release_id}/research-pages/{group}/{collection}/{page}")
    def research_page(
        release_id: str,
        group: str,
        collection: str,
        page: int,
        configured_store: ApiStoreDependency,
    ) -> Response:
        """English table projection. The original page keeps its full project membership."""
        if not 1 <= page <= 999999 or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", collection):
            raise HTTPException(404, "Unknown research page")
        if group in {"matrices", "chart-datasets"}:
            folder = f"analytics/{group}"
        elif group == "research" and collection in {
            "metric-definitions",
            "period-populations",
            "series",
            "rolling-windows",
            "comparisons",
            "trends",
        }:
            folder = "research"
        else:
            raise HTTPException(404, "Unknown research collection")
        path = f"{folder}/{collection}/pages/{page:03d}.json"
        doc = configured_store.web_release_document(release_id, path)
        if not doc:
            raise HTTPException(404, "Missing research page")
        data = from_json(doc.content)
        if (
            doc.release_id != release_id
            or data.get("collection") != collection
            or data.get("page") != page
        ):
            raise HTTPException(503, "Inconsistent research page")
        examples: dict[str, str] = {}
        directory = None
        for row in data["items"]:
            if not row.get("project_ids"):
                continue
            if directory is None:
                directory = public_directory(configured_store, release_id)
                if directory.meta["data_version"] != data["data_version"]:
                    raise HTTPException(503, "Inconsistent project directory")
            row["example_project_ids"] = row.pop("project_ids")[:3]
            for key in row["example_project_ids"]:
                if key in directory.names:
                    examples[key] = directory.names[key]
        data["example_names"] = examples
        data["release_id"] = release_id
        return JSONResponse(data, headers={"Cache-Control": "public, max-age=86400, immutable"})

    @application.get("/api/v1/web-releases/{release_id}/projects/search")
    def search_projects(
        release_id: str,
        configured_store: ApiStoreDependency,
        query: Annotated[ProjectQuery, Query()],
    ) -> Response:
        """One page of public projects, with the total before pagination."""
        directory = public_directory(configured_store, release_id)
        return JSONResponse(
            directory.page(query), headers={"Cache-Control": "private, max-age=300"}
        )

    @application.get("/api/v1/web-releases/{release_id}/reports/{report_id}/projects")
    def report_projects(
        release_id: str,
        report_id: str,
        request: Request,
        configured_store: ApiStoreDependency,
    ) -> Response:
        """Return only the public names used by this report, pinned to one release."""
        if not re.fullmatch(r"macro-report-[A-Za-z0-9_-]{1,100}", report_id):
            raise HTTPException(status_code=404, detail="Report not found")
        document = configured_store.web_release_document(
            release_id, f"macro-reports/{report_id}.json"
        )
        if document is None:
            raise HTTPException(status_code=404, detail="Report not found")
        payload = json.loads(document.content)
        report = payload.get("report", {})
        if report.get("report_id") != report_id or not _public_report(report):
            raise HTTPException(status_code=404, detail="Report not found")
        ids = {
            project_id
            for claim in payload["evidence"]["claims"]
            for project_id in claim["project_ids"]
        }
        return project_names(request, configured_store, document, ids)

    @application.get("/api/v1/web-releases/{release_id}/trends/projects")
    def trend_projects(
        release_id: str, request: Request, configured_store: ApiStoreDependency
    ) -> Response:
        """Names for the representative projects in this release's trend candidates."""
        document = configured_store.web_release_document(release_id, "analytics/trends.json")
        if document is None or document.release_id != release_id:
            raise HTTPException(status_code=404, detail="Trends not found")
        ids = {
            pid
            for candidate in json.loads(document.content)["insight_candidates"]
            for pid in candidate["representative_project_ids"]
        }
        return project_names(request, configured_store, document, ids)

    def project_names(
        request: Request, store: ApiStore, document: WebReleaseDocument, ids: set[str]
    ) -> Response:
        references = store.web_release_document(document.release_id, "projects/references.json")
        if references is None or references.release_id != document.release_id:
            raise HTTPException(status_code=404, detail="Project references not found")
        etag = _weak_etag(f"names-v1-{document.sha256}-{references.sha256}")
        headers = {"Cache-Control": "public, max-age=31536000, immutable", "ETag": etag}
        if _etag_matches(request, etag):
            return Response(status_code=304, headers=headers)
        projects = [
            {"project_id": item["project_id"], "project_name": item["project_name"]}
            for item in json.loads(references.content)["projects"]
            if item["project_id"] in ids
        ]
        return JSONResponse(
            content={"schema_version": "1.0", "projects": projects}, headers=headers
        )

    @application.get("/api/v1/admin/web-releases/current/documents/{document_path:path}")
    def administrator_web_release_document(
        document_path: str,
        request: Request,
        _administrator: AdminAuthorizationDependency,
        configured_store: ApiStoreDependency,
    ) -> Response:
        safe_path = _validated_web_document_path(document_path)
        if safe_path not in ADMIN_ONLY_WEB_DOCUMENTS:
            raise HTTPException(status_code=404, detail="Administrator document not found")
        document = configured_store.current_web_release_document(safe_path)
        if document is None:
            raise HTTPException(status_code=404, detail="Administrator document not found")
        response = _web_document_response(request, document, immutable=False)
        response.headers["Cache-Control"] = "private, no-store"
        return response

    @application.get("/api/v1/reports")
    def current_insight_reports(
        configured_store: ApiStoreDependency,
    ) -> dict[str, list[dict[str, Any]]]:
        return {
            "reports": [
                report
                for report in configured_store.current_insight_reports()
                if _public_report(report)
            ]
        }

    @application.get("/api/v1/reports/{report_id}")
    def insight_report(
        report_id: str,
        configured_store: ApiStoreDependency,
    ) -> dict[str, Any]:
        report = configured_store.insight_report(report_id)
        if report is None or not _public_report(report):
            raise HTTPException(status_code=404, detail="Insight report not found")
        return report

    @application.post(
        "/api/v1/submissions/raw-snapshots",
        response_model=SubmissionReceipt,
        status_code=201,
    )
    def submit_raw_snapshot(
        submission: RawSnapshotSubmission,
        idempotency_key: IdempotencyKey,
        _writer: WriteAuthorizationDependency,
        configured_store: ApiStoreDependency,
    ) -> SubmissionReceipt:
        return configured_store.submit_raw_snapshot(
            submission,
            idempotency_key=idempotency_key,
        )

    @application.post(
        "/api/v1/submissions/normalized-snapshots",
        response_model=SubmissionReceipt,
        status_code=201,
    )
    def submit_normalized_snapshot(
        submission: NormalizedSnapshotSubmission,
        idempotency_key: IdempotencyKey,
        _writer: WriteAuthorizationDependency,
        configured_store: ApiStoreDependency,
    ) -> SubmissionReceipt:
        return configured_store.submit_normalized_snapshot(
            submission,
            idempotency_key=idempotency_key,
        )

    @application.post(
        "/api/v1/submissions/project-insights",
        response_model=SubmissionReceipt,
        status_code=201,
    )
    def submit_project_insight(
        submission: ProjectInsightSubmission,
        idempotency_key: IdempotencyKey,
        _writer: WriteAuthorizationDependency,
        configured_store: ApiStoreDependency,
    ) -> SubmissionReceipt:
        return configured_store.submit_project_insight(
            submission,
            idempotency_key=idempotency_key,
        )

    @application.post(
        "/api/v1/submissions/analytics",
        response_model=SubmissionReceipt,
        status_code=201,
    )
    def submit_analytics(
        request: Request,
        submission: AnalyticsSubmission | bytes,
        idempotency_key: IdempotencyKey,
        _writer: WriteAuthorizationDependency,
        configured_store: ApiStoreDependency,
    ) -> SubmissionReceipt:
        if isinstance(submission, bytes):
            # The authenticated binary transport keeps only compressed bytes in
            # Starlette. Release the decompressed envelope before validating documents.
            if request.headers.get("content-type", "").split(";")[0] != "application/gzip":
                raise HTTPException(status_code=415, detail="expected an analytics gzip archive")
            limit = request.app.state.max_upload_bytes
            if len(submission) > limit:
                raise HTTPException(status_code=413, detail="analytics archive too large")
            try:
                payload = from_json(_decompress_gzip_with_limit(submission, byte_limit=limit))
                submission = AnalyticsSubmission.model_validate(payload)
            except OverflowError as error:
                raise HTTPException(status_code=413, detail="archive too large") from error
            except ValidationError as error:
                raise RequestValidationError(error.errors(include_input=False)) from error
            except (OSError, EOFError, zlib.error, ValueError) as error:
                raise HTTPException(status_code=400, detail="invalid analytics archive") from error
        return configured_store.submit_analytics(submission, idempotency_key=idempotency_key)

    @application.post(
        "/api/v1/submissions/reports",
        response_model=SubmissionReceipt,
        status_code=201,
    )
    def submit_insight_report(
        submission: InsightReportSubmission,
        idempotency_key: IdempotencyKey,
        _writer: WriteAuthorizationDependency,
        configured_store: ApiStoreDependency,
    ) -> SubmissionReceipt:
        return configured_store.submit_insight_report(
            submission,
            idempotency_key=idempotency_key,
        )

    @application.post(
        "/api/v1/submissions/web-release-plan",
        response_model=WebReleaseUploadPlan,
    )
    def plan_web_release(
        request: WebReleaseUploadPlanRequest,
        _writer: WriteAuthorizationDependency,
        configured_store: ApiStoreDependency,
    ) -> WebReleaseUploadPlan:
        return configured_store.plan_web_release(request)

    @application.post(
        "/api/v1/submissions/web-release-documents",
        response_model=SubmissionReceipt,
        status_code=201,
    )
    def submit_web_release_documents(
        submission: WebReleaseDocumentBatchSubmission,
        idempotency_key: IdempotencyKey,
        _writer: WriteAuthorizationDependency,
        configured_store: ApiStoreDependency,
    ) -> SubmissionReceipt:
        return configured_store.submit_web_release_documents(
            submission,
            idempotency_key=idempotency_key,
        )

    @application.post(
        "/api/v1/submissions/web-releases",
        response_model=SubmissionReceipt,
        status_code=201,
    )
    def submit_web_release(
        submission: WebReleaseSubmission,
        background: BackgroundTasks,
        idempotency_key: IdempotencyKey,
        _writer: WriteAuthorizationDependency,
        configured_store: ApiStoreDependency,
    ) -> SubmissionReceipt:
        receipt = configured_store.submit_web_release(
            submission,
            idempotency_key=idempotency_key,
        )
        background.add_task(warm_projects)
        return receipt

    return application


app = create_app()

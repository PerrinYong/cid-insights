from __future__ import annotations

import secrets
from pathlib import PurePosixPath
from typing import Annotated, Any

from fastapi import Depends, FastAPI, Header, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from cid_insights_api.contracts import (
    MacroInsightSubmission,
    NormalizedSnapshotSubmission,
    ProjectInsightSubmission,
    PublicationSubmission,
    RawSnapshotSubmission,
    SubmissionReceipt,
)
from cid_insights_api.errors import ResourceDependencyMissing, SubmissionConflict
from cid_insights_api.settings import ApiSettings
from cid_insights_api.store import PostgresSubmissionStore, SubmissionStore


def _safe_document_path(path: str) -> str:
    parsed = PurePosixPath(path)
    if parsed.is_absolute() or ".." in parsed.parts or path.startswith("."):
        raise HTTPException(status_code=400, detail="invalid publication document path")
    if parsed.suffix != ".json":
        raise HTTPException(status_code=400, detail="publication documents must be JSON")
    return parsed.as_posix()


def create_app(
    *,
    store: SubmissionStore | None = None,
    settings: ApiSettings | None = None,
) -> FastAPI:
    configuration_error: str | None = None
    if settings is None and store is None:
        try:
            settings = ApiSettings.from_environment()
        except ValueError as error:
            configuration_error = str(error)
    if store is None and settings is not None:
        store = PostgresSubmissionStore(settings.rds)

    application = FastAPI(
        title="CID Insights API",
        version="1.0.0",
        description=("Public read API and authenticated submission boundary for CID Insights."),
    )
    application.state.store = store
    application.state.write_token = settings.write_token if settings is not None else None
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
            allow_headers=["Accept", "Content-Type"],
        )

    @application.middleware("http")
    async def reject_oversized_submission(request: Request, call_next: Any) -> Any:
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
        return await call_next(request)

    def require_store(request: Request) -> SubmissionStore:
        configured_store = request.app.state.store
        if configured_store is None:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=request.app.state.configuration_error or "RDS is not configured",
            )
        return configured_store

    def require_writer(
        request: Request,
        authorization: Annotated[str | None, Header()] = None,
    ) -> None:
        expected_token = request.app.state.write_token
        if expected_token is None:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="write API is not configured",
            )
        scheme, _, supplied_token = (authorization or "").partition(" ")
        if scheme.lower() != "bearer" or not secrets.compare_digest(
            supplied_token,
            expected_token,
        ):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="invalid bearer token",
                headers={"WWW-Authenticate": "Bearer"},
            )

    store_dependency = Depends(require_store)
    writer_dependency = Depends(require_writer)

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
    def health(configured_store: Any = store_dependency) -> dict:
        return configured_store.health()

    @application.get("/api/v1/publications/current")
    def current_publication(
        configured_store: Any = store_dependency,
    ) -> dict:
        publication = configured_store.current_publication()
        if publication is None:
            raise HTTPException(status_code=404, detail="no current publication")
        return publication

    @application.get("/api/v1/publications/current/documents/{document_path:path}")
    def current_publication_document(
        document_path: str,
        configured_store: Any = store_dependency,
    ) -> dict:
        safe_path = _safe_document_path(document_path)
        document = configured_store.current_publication_document(safe_path)
        if document is None:
            raise HTTPException(status_code=404, detail="publication document not found")
        return document

    @application.post(
        "/api/v1/submissions/raw-snapshots",
        response_model=SubmissionReceipt,
        status_code=201,
    )
    def submit_raw_snapshot(
        submission: RawSnapshotSubmission,
        idempotency_key: Annotated[
            str,
            Header(alias="Idempotency-Key", min_length=8, max_length=160),
        ],
        _writer: Any = writer_dependency,
        configured_store: Any = store_dependency,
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
        idempotency_key: Annotated[
            str,
            Header(alias="Idempotency-Key", min_length=8, max_length=160),
        ],
        _writer: Any = writer_dependency,
        configured_store: Any = store_dependency,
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
        idempotency_key: Annotated[
            str,
            Header(alias="Idempotency-Key", min_length=8, max_length=160),
        ],
        _writer: Any = writer_dependency,
        configured_store: Any = store_dependency,
    ) -> SubmissionReceipt:
        return configured_store.submit_project_insight(
            submission,
            idempotency_key=idempotency_key,
        )

    @application.post(
        "/api/v1/submissions/publications",
        response_model=SubmissionReceipt,
        status_code=201,
    )
    def submit_publication(
        submission: PublicationSubmission,
        idempotency_key: Annotated[
            str,
            Header(alias="Idempotency-Key", min_length=8, max_length=160),
        ],
        _writer: Any = writer_dependency,
        configured_store: Any = store_dependency,
    ) -> SubmissionReceipt:
        return configured_store.submit_publication(
            submission,
            idempotency_key=idempotency_key,
        )

    @application.post(
        "/api/v1/submissions/macro-insights",
        response_model=SubmissionReceipt,
        status_code=201,
    )
    def submit_macro_insight(
        submission: MacroInsightSubmission,
        idempotency_key: Annotated[
            str,
            Header(alias="Idempotency-Key", min_length=8, max_length=160),
        ],
        _writer: Any = writer_dependency,
        configured_store: Any = store_dependency,
    ) -> SubmissionReceipt:
        return configured_store.submit_macro_insight(
            submission,
            idempotency_key=idempotency_key,
        )

    return application


app = create_app()

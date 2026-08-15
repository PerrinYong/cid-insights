from __future__ import annotations

import secrets
from typing import Annotated

from fastapi import Depends, Header, HTTPException, Request, status

from cid_insights_api.store import ApiStore


def require_api_store(request: Request) -> ApiStore:
    configured_store = request.app.state.store
    if configured_store is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=request.app.state.configuration_error or "RDS is not configured",
        )
    return configured_store


def require_write_authorization(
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


def require_admin_authorization(
    request: Request,
    authorization: Annotated[str | None, Header()] = None,
) -> None:
    expected_token = request.app.state.admin_token
    if expected_token is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="administrator API is not configured",
        )
    scheme, _, supplied_token = (authorization or "").partition(" ")
    if scheme.lower() != "bearer" or not secrets.compare_digest(
        supplied_token,
        expected_token,
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="invalid administrator bearer token",
            headers={"WWW-Authenticate": "Bearer"},
        )


ApiStoreDependency = Annotated[ApiStore, Depends(require_api_store)]
WriteAuthorizationDependency = Annotated[None, Depends(require_write_authorization)]
AdminAuthorizationDependency = Annotated[None, Depends(require_admin_authorization)]
IdempotencyKey = Annotated[
    str,
    Header(alias="Idempotency-Key", min_length=8, max_length=160),
]

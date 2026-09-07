from __future__ import annotations

import os
import secrets
from dataclasses import dataclass

from cid_insights_api.database.mysql import MySqlSettings


def _parse_origins(value: str) -> tuple[str, ...]:
    return tuple(origin.strip() for origin in value.split(",") if origin.strip())


@dataclass(frozen=True)
class ApiSettings:
    mysql: MySqlSettings
    write_token: str
    admin_token: str
    cors_origins: tuple[str, ...]
    max_upload_bytes: int = 67_108_864

    @classmethod
    def from_environment(cls) -> ApiSettings:
        token = os.environ.get("CID_API_WRITE_TOKEN", "").strip()
        if len(token) < 32:
            raise ValueError("CID_API_WRITE_TOKEN must contain at least 32 characters")
        admin_token = os.environ.get("CID_API_ADMIN_TOKEN", "").strip()
        if len(admin_token) < 32:
            raise ValueError("CID_API_ADMIN_TOKEN must contain at least 32 characters")
        if secrets.compare_digest(token, admin_token):
            raise ValueError("CID_API_ADMIN_TOKEN must differ from CID_API_WRITE_TOKEN")
        origins = _parse_origins(os.environ.get("CID_API_CORS_ORIGINS", ""))
        try:
            max_upload_bytes = int(os.environ.get("CID_API_MAX_UPLOAD_BYTES", str(67_108_864)))
        except ValueError as error:
            raise ValueError("CID_API_MAX_UPLOAD_BYTES must be an integer") from error
        if not 1_048_576 <= max_upload_bytes <= 268_435_456:
            raise ValueError("CID_API_MAX_UPLOAD_BYTES must be between 1 MiB and 256 MiB")
        return cls(
            mysql=MySqlSettings.from_environment(),
            write_token=token,
            admin_token=admin_token,
            cors_origins=origins,
            max_upload_bytes=max_upload_bytes,
        )

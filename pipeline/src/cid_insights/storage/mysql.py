"""Compatibility import path for the product-owned MySQL implementation."""

from cid_insights_api.database.mysql import (
    DEFAULT_MIGRATIONS_ROOT,
    MySqlConfigurationError,
    MySqlSettings,
    _document_identity,
    inspect_mysql,
    migrate_mysql,
    mysql_connection,
    upsert_core_snapshot,
    upsert_metrics_from_document,
)

__all__ = [
    "DEFAULT_MIGRATIONS_ROOT",
    "MySqlConfigurationError",
    "MySqlSettings",
    "_document_identity",
    "inspect_mysql",
    "migrate_mysql",
    "mysql_connection",
    "upsert_core_snapshot",
    "upsert_metrics_from_document",
]

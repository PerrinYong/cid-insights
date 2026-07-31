"""Compatibility facade for the Alibaba Cloud RDS MySQL implementation.

The stable module name avoids breaking existing CLI and deployment imports while
the implementation is explicitly MySQL-specific in ``storage.mysql``.
"""

from cid_insights.storage.mysql import (
    DEFAULT_MIGRATIONS_ROOT,
    MINIMUM_MYSQL_VERSION,
    RdsConfigurationError,
    RdsSettings,
    _document_identity,
    inspect_rds,
    locate_upstream_snapshot,
    migrate_rds,
    mysql_connection,
    rds_is_configured,
    rds_is_required,
    synchronize_rds,
    upsert_core_snapshot,
    upsert_metrics_from_document,
)

__all__ = [
    "DEFAULT_MIGRATIONS_ROOT",
    "MINIMUM_MYSQL_VERSION",
    "RdsConfigurationError",
    "RdsSettings",
    "_document_identity",
    "inspect_rds",
    "locate_upstream_snapshot",
    "migrate_rds",
    "mysql_connection",
    "rds_is_configured",
    "rds_is_required",
    "synchronize_rds",
    "upsert_core_snapshot",
    "upsert_metrics_from_document",
]

"""Compatibility facade for the product-owned database runtime.

New code must import :mod:`cid_insights_api.database`.  This module remains only so
older local tooling and immutable ECS releases can complete their existing workflows.
"""

from cid_insights_api.database import MySqlSettings, inspect_mysql, migrate_mysql

__all__ = [
    "MySqlSettings",
    "inspect_mysql",
    "migrate_mysql",
]

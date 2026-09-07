"""Command line operations owned by the CID Insights Web product layer."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from pymysql import MySQLError

from cid_insights_api.database.mysql import (
    DEFAULT_MIGRATIONS_ROOT,
    MySqlConfigurationError,
    MySqlSettings,
    inspect_mysql,
    migrate_mysql,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="cid-insights-product")
    subparsers = parser.add_subparsers(dest="command", required=True)
    migrate = subparsers.add_parser(
        "database-migrate",
        help="Apply versioned CID Insights schemas to MySQL",
    )
    migrate.add_argument(
        "--migrations-root",
        type=Path,
        default=DEFAULT_MIGRATIONS_ROOT,
    )
    subparsers.add_parser(
        "database-status",
        help="Inspect MySQL schema versions, current Web Release, and layer row counts",
    )
    return parser


def _print_error(error: Exception) -> None:
    print(str(error), file=sys.stderr)


def main() -> None:
    arguments = build_parser().parse_args()
    try:
        if arguments.command == "database-migrate":
            report = migrate_mysql(
                MySqlSettings.from_environment(),
                migrations_root=arguments.migrations_root,
            )
        else:
            report = inspect_mysql(MySqlSettings.from_environment())
    except (
        MySqlConfigurationError,
        MySQLError,
        ValueError,
        FileNotFoundError,
        OSError,
    ) as error:
        _print_error(error)
        raise SystemExit(1) from error
    print(json.dumps(report, ensure_ascii=False, indent=2, default=str))


if __name__ == "__main__":
    main()

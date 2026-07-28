from __future__ import annotations

import argparse
import sys
from pathlib import Path

from pydantic import ValidationError

from cid_insights.contracts.files import (
    export_contract_schemas,
    load_analysis_bundle,
)
from cid_insights.workflows.daily import create_daily_run_workspace


def _format_validation_error(error: ValidationError | ValueError) -> str:
    if isinstance(error, ValidationError):
        messages = [
            f"{'.'.join(str(part) for part in detail['loc'])}: {detail['msg']}"
            for detail in error.errors()
        ]
        return "\n".join(messages)
    return str(error)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="cid-insights")
    subparsers = parser.add_subparsers(dest="command", required=True)

    export = subparsers.add_parser("export-schemas", help="Export public JSON Schemas")
    export.add_argument(
        "--output",
        type=Path,
        default=Path("packages/contracts/schema"),
    )

    scaffold = subparsers.add_parser(
        "scaffold-run",
        help="Create an idempotent daily run directory without executing business steps",
    )
    scaffold.add_argument("--run-id", required=True)
    scaffold.add_argument("--root", type=Path, default=Path("data/runs"))

    validate = subparsers.add_parser(
        "validate-bundle",
        help="Validate one Agent analysis output bundle",
    )
    validate.add_argument("--directory", type=Path, required=True)
    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    if args.command == "export-schemas":
        for schema_path in export_contract_schemas(args.output):
            print(schema_path)
        return

    if args.command == "scaffold-run":
        print(create_daily_run_workspace(args.root, args.run_id))
        return

    if args.command == "validate-bundle":
        try:
            bundle = load_analysis_bundle(args.directory)
        except (ValidationError, ValueError, FileNotFoundError) as error:
            print(_format_validation_error(error), file=sys.stderr)
            raise SystemExit(1) from error
        print(f"valid bundle: {bundle.analysis.project_id}")
        return

    parser.error("unknown command")

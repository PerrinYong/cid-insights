from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

from pydantic import ValidationError
from pymysql import MySQLError

from cid_insights.analysis_history import write_analysis_history
from cid_insights.analytical_snapshot import build_analytical_snapshot
from cid_insights.automation_contract import default_local_automation_path
from cid_insights.contracts.files import (
    analysis_bundle_sha256,
    bind_analysis_job,
    export_contract_schemas,
    load_analysis_bundle,
)
from cid_insights.data_retention import compact_repository_data
from cid_insights.macro_insights import (
    prepare_macro_insight_job,
    promote_macro_insight_bundle,
    validate_macro_insight_bundle,
)
from cid_insights.owner_review_workspace import write_owner_review_workspace
from cid_insights.owner_status import synchronize_owner_status
from cid_insights.quality import (
    check_analysis_content_consistency,
    load_analysis_job,
    load_quality_policy,
    load_taxonomy,
    review_analysis_bundle,
)
from cid_insights.readme_summary import synchronize_readme_summary
from cid_insights.research_attempts import (
    authorize_additional_research_attempts,
    begin_research_attempt,
    finish_research_attempt,
)
from cid_insights.semantic_regression import inspect_semantic_regressions
from cid_insights.serving import build_serving_bundle, publish_frontend_bundle
from cid_insights.storage.mysql import (
    DEFAULT_MIGRATIONS_ROOT,
    MySqlConfigurationError,
    MySqlSettings,
    inspect_mysql,
    migrate_mysql,
)
from cid_insights.workflows.coverage import inspect_analysis_coverage
from cid_insights.workflows.daily import (
    bootstrap_source_baseline,
    create_daily_run_workspace,
    prepare_backfill_run,
    prepare_content_quality_refresh_run,
    prepare_daily_run,
    prepare_manual_review_run,
)
from cid_insights.workflows.preflight import inspect_production_readiness
from cid_insights.workflows.publication import (
    promote_approved_maintenance_analyses,
    promote_daily_run,
    publish_approved_maintenance_analyses,
    publish_daily_run,
)
from cid_insights.workflows.review import process_analysis_outputs, resume_review_job
from cid_insights.workflows.run_status import inspect_runs

TRIGGERED_VIA_CHOICES = ("pipeline_cli", "owner_control", "scheduled_task")
PRE_FINALIZE_REQUIRED_CHECKS = {
    "project_name_is_consistent",
    "domains_are_controlled",
    "users_are_controlled",
    "primary_jtbd_is_controlled",
    "capabilities_are_controlled",
    "product_forms_are_controlled",
    "technologies_are_controlled",
    "delivery_modes_are_controlled",
    "ai_role_is_controlled",
    "taxonomy_suggestions_reviewed",
}


def _format_validation_error(error: Exception) -> str:
    if isinstance(error, ValidationError):
        messages = [
            f"{'.'.join(str(part) for part in detail['loc'])}: {detail['msg']}"
            for detail in error.errors()
        ]
        return "\n".join(messages)
    return str(error)


def _add_publication_arguments(command_parser: argparse.ArgumentParser) -> None:
    command_parser.add_argument("--run-directory", type=Path, required=True)
    command_parser.add_argument(
        "--analysis-root",
        type=Path,
        default=Path("data/analysis-artifacts"),
    )
    command_parser.add_argument(
        "--serving-root",
        type=Path,
        default=Path("data/serving"),
    )
    command_parser.add_argument(
        "--public-data-root",
        type=Path,
        default=Path("apps/web/public/data"),
    )
    command_parser.add_argument(
        "--analytical-root",
        type=Path,
        default=Path("data/analytical"),
    )
    command_parser.add_argument(
        "--baseline",
        type=Path,
        default=Path("data/current/source-snapshot.json"),
    )
    command_parser.add_argument(
        "--link-health-baseline",
        type=Path,
        default=Path("data/current/link-health.json"),
    )
    command_parser.add_argument(
        "--identity-review-baseline",
        type=Path,
        default=Path("data/current/identity-review.json"),
    )
    command_parser.add_argument("--taxonomy-version", default="2026.2")
    command_parser.add_argument(
        "--quality-policy",
        type=Path,
        default=Path("config/quality/defaults.json"),
    )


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

    inspect = subparsers.add_parser(
        "inspect-runs",
        help="Report unfinished runs, on-disk job counts, and the safe recovery action",
    )
    inspect.add_argument("--root", type=Path, default=Path("data/runs"))
    inspect.add_argument("--active-only", action="store_true")
    inspect.add_argument("--limit", type=int, default=20)

    review_workspace = subparsers.add_parser(
        "render-review-workspace",
        help="Render the local read-only Owner review workspace from run queues",
    )
    review_workspace.add_argument(
        "--runs-root",
        type=Path,
        default=Path("data/runs"),
    )
    review_workspace.add_argument(
        "--output",
        type=Path,
        default=Path("data/owner/review-workspace.html"),
    )

    inspect_readiness = subparsers.add_parser(
        "inspect-production-readiness",
        help="Validate the local repository and immutable inputs before unattended work",
    )
    inspect_readiness.add_argument("--repository-root", type=Path, default=Path("."))
    inspect_readiness.add_argument(
        "--baseline",
        type=Path,
        default=Path("data/current/source-snapshot.json"),
    )
    inspect_readiness.add_argument(
        "--link-health-snapshot",
        type=Path,
        default=Path("data/current/link-health.json"),
    )
    inspect_readiness.add_argument(
        "--identity-review",
        type=Path,
        default=Path("data/current/identity-review.json"),
    )
    inspect_readiness.add_argument(
        "--sources",
        type=Path,
        default=Path("config/sources/sources.json"),
    )
    inspect_readiness.add_argument(
        "--identity-policy",
        type=Path,
        default=Path("config/identity/project-decisions.json"),
    )
    inspect_readiness.add_argument(
        "--link-health-policy",
        type=Path,
        default=Path("config/quality/link-health.json"),
    )
    inspect_readiness.add_argument(
        "--quality-policy",
        type=Path,
        default=Path("config/quality/defaults.json"),
    )
    inspect_readiness.add_argument(
        "--taxonomy",
        type=Path,
        default=Path("config/taxonomy/2026.2.json"),
    )
    inspect_readiness.add_argument(
        "--schedule",
        type=Path,
        default=Path("config/schedules/daily.json"),
    )
    inspect_readiness.add_argument(
        "--local-automation",
        type=Path,
        help=(
            "Codex Desktop automation.toml; defaults to the automation id "
            "declared by the daily schedule"
        ),
    )

    inspect_coverage = subparsers.add_parser(
        "inspect-coverage",
        help="Report formal Insight coverage under the active model provenance policy",
    )
    inspect_coverage.add_argument(
        "--baseline",
        type=Path,
        default=Path("data/current/source-snapshot.json"),
    )

    analysis_history = subparsers.add_parser(
        "write-analysis-history",
        help="Write the model, trigger, timing, and result paths for formal analyses",
    )
    analysis_history.add_argument(
        "--analysis-root",
        type=Path,
        default=Path("data/analysis-artifacts"),
    )
    analysis_history.add_argument(
        "--runs-root",
        type=Path,
        default=Path("data/runs"),
    )
    analysis_history.add_argument(
        "--quality-policy",
        type=Path,
        default=Path("config/quality/defaults.json"),
    )
    analysis_history.add_argument(
        "--json-output",
        type=Path,
        default=Path("data/owner/analysis-history.json"),
    )
    analysis_history.add_argument(
        "--csv-output",
        type=Path,
        default=Path("data/owner/analysis-history.csv"),
    )
    inspect_coverage.add_argument(
        "--analysis-root",
        type=Path,
        default=Path("data/analysis-artifacts"),
    )
    inspect_coverage.add_argument(
        "--runs-root",
        type=Path,
        default=Path("data/runs"),
    )
    inspect_coverage.add_argument(
        "--quality-policy",
        type=Path,
        default=Path("config/quality/defaults.json"),
    )
    inspect_coverage.add_argument(
        "--schedule",
        type=Path,
        default=Path("config/schedules/daily.json"),
        help="Daily operating contract used to calculate the minimum remaining cycles",
    )

    semantic_regression = subparsers.add_parser(
        "check-semantic-regression",
        help="Check curated semantic anchors against current formal analyses",
    )
    semantic_regression.add_argument(
        "--definition",
        type=Path,
        default=Path("config/quality/semantic-regression.json"),
    )
    semantic_regression.add_argument(
        "--analysis-root",
        type=Path,
        default=Path("data/analysis-artifacts"),
    )
    semantic_regression.add_argument(
        "--quality-policy",
        type=Path,
        default=Path("config/quality/defaults.json"),
    )

    prepare = subparsers.add_parser(
        "prepare-run",
        help="Capture upstream sources, parse records, detect changes, and create Agent jobs",
    )
    prepare.add_argument("--run-id", required=True)
    prepare.add_argument("--root", type=Path, default=Path("data/runs"))
    prepare.add_argument(
        "--sources",
        type=Path,
        default=Path("config/sources/sources.json"),
    )
    prepare.add_argument("--taxonomy-version", default="2026.2")
    prepare.add_argument(
        "--identity-decisions",
        type=Path,
        default=Path("config/identity/project-decisions.json"),
    )
    prepare.add_argument("--baseline", type=Path)
    prepare.add_argument(
        "--link-health-policy",
        type=Path,
        default=Path("config/quality/link-health.json"),
    )
    prepare.add_argument(
        "--link-health-baseline",
        type=Path,
        default=Path("data/current/link-health.json"),
    )
    prepare.add_argument(
        "--skip-link-health",
        action="store_true",
        help="Skip bounded URL health checks for this preparation run",
    )
    prepare.add_argument("--repository-url")
    prepare.add_argument("--local-repository", type=Path)
    prepare.add_argument("--frozen-source", type=Path)
    prepare.add_argument(
        "--triggered-via",
        choices=TRIGGERED_VIA_CHOICES,
        default="pipeline_cli",
    )
    prepare.add_argument(
        "--analysis-root",
        type=Path,
        default=Path("data/analysis-artifacts"),
    )
    prepare.add_argument(
        "--quality-policy",
        type=Path,
        default=Path("config/quality/defaults.json"),
    )

    bootstrap = subparsers.add_parser(
        "bootstrap-baseline",
        help="Initialize incremental source state without creating full-history Agent jobs",
    )
    bootstrap.add_argument(
        "--output",
        type=Path,
        default=Path("data/current/source-snapshot.json"),
    )
    bootstrap.add_argument(
        "--sources",
        type=Path,
        default=Path("config/sources/sources.json"),
    )
    bootstrap.add_argument(
        "--identity-decisions",
        type=Path,
        default=Path("config/identity/project-decisions.json"),
    )
    bootstrap.add_argument("--repository-url")
    bootstrap.add_argument("--local-repository", type=Path)
    bootstrap.add_argument(
        "--force",
        action="store_true",
        help="Replace an existing baseline; may intentionally skip unprocessed changes",
    )

    backfill = subparsers.add_parser(
        "prepare-backfill",
        help="Create a bounded queue for projects without analysis assets",
    )
    backfill.add_argument("--run-id", required=True)
    backfill.add_argument("--root", type=Path, default=Path("data/runs"))
    backfill.add_argument(
        "--baseline",
        type=Path,
        default=Path("data/current/source-snapshot.json"),
    )
    backfill.add_argument(
        "--analysis-root",
        type=Path,
        default=Path("data/analysis-artifacts"),
    )
    backfill.add_argument(
        "--quality-policy",
        type=Path,
        default=Path("config/quality/defaults.json"),
    )
    backfill.add_argument("--taxonomy-version", default="2026.2")
    backfill.add_argument("--limit", type=int, default=5)
    backfill.add_argument(
        "--collected-from",
        type=date.fromisoformat,
        help="Only select projects collected on or after this YYYY-MM-DD date",
    )
    backfill.add_argument(
        "--collected-through",
        type=date.fromisoformat,
        help="Only select projects collected on or before this YYYY-MM-DD date",
    )
    backfill.add_argument(
        "--selection-strategy",
        choices=("recent_first", "stable_sample", "trend_balanced"),
        default="recent_first",
        help=(
            "recent_first prioritizes newest records; stable_sample uses project identity "
            "order and prefers one project per developer; trend_balanced first fills "
            "under-covered 30-day trend segments"
        ),
    )
    backfill.add_argument(
        "--triggered-via",
        choices=TRIGGERED_VIA_CHOICES,
        default="pipeline_cli",
    )

    content_refresh = subparsers.add_parser(
        "prepare-content-quality-refresh",
        help="Create one refresh Job seeded by the project's current formal Analysis",
    )
    content_refresh.add_argument("--run-id", required=True)
    content_refresh.add_argument("--root", type=Path, default=Path("data/runs"))
    content_refresh.add_argument(
        "--baseline",
        type=Path,
        default=Path("data/current/source-snapshot.json"),
    )
    content_refresh.add_argument(
        "--analysis-root",
        type=Path,
        default=Path("data/analysis-artifacts"),
    )
    content_refresh.add_argument(
        "--quality-policy",
        type=Path,
        default=Path("config/quality/defaults.json"),
    )
    content_refresh.add_argument("--taxonomy-version", default="2026.2")
    content_refresh.add_argument("--project-id", required=True)
    content_refresh.add_argument(
        "--refresh-baseline-directory",
        type=Path,
        help=(
            "Use a campaign-frozen pre-refresh bundle and inspect only this project's "
            "formal directory instead of rescanning the full corpus"
        ),
    )
    content_refresh.add_argument(
        "--triggered-via",
        choices=TRIGGERED_VIA_CHOICES,
        default="pipeline_cli",
    )

    manual_review = subparsers.add_parser(
        "prepare-projects",
        aliases=["prepare-review"],
        help="Create a duplicate-safe queue for explicitly selected projects",
    )
    manual_review.add_argument("--run-id", required=True)
    manual_review.add_argument("--root", type=Path, default=Path("data/runs"))
    manual_review.add_argument(
        "--baseline",
        type=Path,
        default=Path("data/current/source-snapshot.json"),
    )
    manual_review.add_argument("--taxonomy-version", default="2026.2")
    manual_review.add_argument(
        "--analysis-root",
        type=Path,
        default=Path("data/analysis-artifacts"),
    )
    manual_review.add_argument(
        "--quality-policy",
        type=Path,
        default=Path("config/quality/defaults.json"),
    )
    manual_review.add_argument(
        "--triggered-via",
        choices=TRIGGERED_VIA_CHOICES,
        default="pipeline_cli",
    )
    manual_review.add_argument(
        "--project-id",
        action="append",
        required=True,
        dest="project_ids",
    )

    begin_attempt = subparsers.add_parser(
        "begin-research-attempt",
        help="Open or resume the bounded research attempt for one Analysis Job",
    )
    begin_attempt.add_argument("--job-directory", type=Path, required=True)
    begin_attempt.add_argument(
        "--schedule",
        type=Path,
        default=Path("config/schedules/daily.json"),
    )
    begin_attempt.add_argument(
        "--analysis-root",
        type=Path,
        default=Path("data/analysis-artifacts"),
    )
    begin_attempt.add_argument(
        "--quality-policy",
        type=Path,
        default=Path("config/quality/defaults.json"),
    )

    finish_attempt = subparsers.add_parser(
        "finish-research-attempt",
        help="Record the success or failure of one bounded research attempt",
    )
    finish_attempt.add_argument("--job-directory", type=Path, required=True)
    finish_attempt.add_argument("--outcome", choices=("success", "failed"), required=True)
    finish_attempt.add_argument("--failure-code")
    finish_attempt.add_argument("--message")

    authorize_retry = subparsers.add_parser(
        "authorize-research-retry",
        help="Owner-authorize additional research attempts with an audit note",
    )
    authorize_retry.add_argument("--job-directory", type=Path, required=True)
    authorize_retry.add_argument("--additional-attempts", type=int, default=1)
    authorize_retry.add_argument("--note", required=True)

    validate = subparsers.add_parser(
        "validate-bundle",
        help="Validate one Agent analysis output bundle",
    )
    validate.add_argument("--directory", type=Path, required=True)
    validate.add_argument(
        "--job",
        type=Path,
        help="Also verify the bundle against its Analysis Job requirements",
    )
    validate.add_argument(
        "--quality-policy",
        type=Path,
        default=Path("config/quality/defaults.json"),
    )
    validate.add_argument(
        "--taxonomy",
        type=Path,
        default=Path("config/taxonomy/2026.2.json"),
    )

    process = subparsers.add_parser(
        "process-run",
        help="Validate completed Agent outputs and route them by review disposition",
    )
    process.add_argument("--run-directory", type=Path, required=True)
    process.add_argument(
        "--quality-policy",
        type=Path,
        default=Path("config/quality/defaults.json"),
    )
    process.add_argument(
        "--taxonomy",
        type=Path,
        default=Path("config/taxonomy/2026.2.json"),
    )

    resume_review = subparsers.add_parser(
        "resume-review",
        help="Return one manually corrected review or rejected job to validation",
    )
    resume_review.add_argument("--run-directory", type=Path, required=True)
    resume_review.add_argument("--job-id", required=True)
    resume_review.add_argument("--note", required=True)

    serving = subparsers.add_parser(
        "build-serving",
        help="Build an immutable, checksummed frontend serving bundle",
    )
    serving.add_argument("--parsed-snapshot", type=Path, required=True)
    serving.add_argument(
        "--analysis-root",
        type=Path,
        default=Path("data/analysis-artifacts"),
    )
    serving.add_argument(
        "--output",
        type=Path,
        default=Path("data/serving"),
    )
    serving.add_argument("--taxonomy-version", default="2026.2")
    serving.add_argument(
        "--quality-policy",
        type=Path,
        default=Path("config/quality/defaults.json"),
    )
    serving.add_argument("--link-health-snapshot", type=Path)
    serving.add_argument("--identity-review", type=Path)

    analytical = subparsers.add_parser(
        "build-analytical",
        help="Build an immutable DuckDB and Parquet analytical snapshot",
    )
    analytical.add_argument("--serving-manifest", type=Path, required=True)
    analytical.add_argument(
        "--output",
        type=Path,
        default=Path("data/analytical"),
    )

    prepare_macro = subparsers.add_parser(
        "prepare-macro-insight",
        help="Create an idempotent macro Insight job from compiled serving data",
    )
    prepare_macro.add_argument("--repository-root", type=Path, default=Path("."))
    prepare_macro.add_argument("--serving-manifest", type=Path, required=True)
    prepare_macro.add_argument(
        "--output",
        type=Path,
        default=Path("data/macro-runs"),
    )
    prepare_macro.add_argument(
        "--report-type",
        choices=("weekly", "monthly", "trend", "quarterly", "topic"),
        required=True,
    )
    prepare_macro.add_argument("--period-start", type=date.fromisoformat)
    prepare_macro.add_argument("--period-end", type=date.fromisoformat)
    prepare_macro.add_argument("--topic")
    prepare_macro.add_argument(
        "--triggered-via",
        choices=TRIGGERED_VIA_CHOICES,
        default="pipeline_cli",
    )

    validate_macro = subparsers.add_parser(
        "validate-macro-insight",
        help="Validate a macro Insight bundle against its exact compiled inputs",
    )
    validate_macro.add_argument("--repository-root", type=Path, default=Path("."))
    validate_macro.add_argument("--job", type=Path, required=True)
    validate_macro.add_argument("--output-directory", type=Path, required=True)

    promote_macro = subparsers.add_parser(
        "promote-macro-insight",
        help="Validate and persist an immutable macro Insight bundle",
    )
    promote_macro.add_argument("--repository-root", type=Path, default=Path("."))
    promote_macro.add_argument("--job", type=Path, required=True)
    promote_macro.add_argument("--output-directory", type=Path, required=True)
    promote_macro.add_argument(
        "--destination",
        type=Path,
        default=Path("data/macro-insights"),
    )

    frontend_publication = subparsers.add_parser(
        "publish-web-data",
        help="Publish verified browser payloads from a serving manifest",
    )
    frontend_publication.add_argument(
        "--serving-manifest",
        type=Path,
        required=True,
    )
    frontend_publication.add_argument(
        "--output",
        type=Path,
        default=Path("apps/web/public/data"),
    )
    frontend_publication.add_argument(
        "--presentation-config",
        type=Path,
        default=Path("config/presentation/registry.json"),
    )
    frontend_publication.add_argument(
        "--macro-insight-root",
        type=Path,
        default=Path("data/macro-insights"),
    )

    readme_summary = subparsers.add_parser(
        "render-readme-summary",
        help="Synchronize the bounded README data summary from verified web data",
    )
    readme_summary.add_argument(
        "--public-data-root",
        type=Path,
        default=Path("data/serving"),
        help="Verified full Serving root; Browser Projection intentionally omits README inputs",
    )
    readme_summary.add_argument(
        "--readme",
        type=Path,
        default=Path("README.md"),
    )
    readme_summary.add_argument(
        "--check",
        action="store_true",
        help="Fail without writing when the generated README summary is stale",
    )

    owner_status = subparsers.add_parser(
        "render-owner-status",
        help="Synchronize the bounded Owner status summary from verified web data",
    )
    owner_status.add_argument(
        "--public-data-root",
        type=Path,
        default=Path("data/serving"),
        help="Verified full Serving root; Browser Projection intentionally omits status inputs",
    )
    owner_status.add_argument(
        "--document",
        type=Path,
        default=Path("docs/planning/current-state.md"),
    )
    owner_status.add_argument(
        "--check",
        action="store_true",
        help="Fail without writing when the generated Owner status summary is stale",
    )

    publication = subparsers.add_parser(
        "publish-run",
        help="Promote approved analyses and atomically publish a completed daily run",
    )
    _add_publication_arguments(publication)

    partial_publication = subparsers.add_parser(
        "publish-approved",
        help=("Publish approved maintenance analyses while preserving the source baseline"),
    )
    _add_publication_arguments(partial_publication)

    promotion = subparsers.add_parser(
        "promote-run",
        help="Promote a completed daily run without rebuilding derived products",
    )
    _add_publication_arguments(promotion)

    partial_promotion = subparsers.add_parser(
        "promote-approved",
        help="Promote approved maintenance analyses without rebuilding derived products",
    )
    partial_promotion.add_argument("--run-directory", type=Path, required=True)
    partial_promotion.add_argument(
        "--analysis-root",
        type=Path,
        default=Path("data/analysis-artifacts"),
    )
    partial_promotion.add_argument(
        "--quality-policy",
        type=Path,
        default=Path("config/quality/defaults.json"),
    )

    mysql_migrate = subparsers.add_parser(
        "mysql-migrate",
        help="Compatibility alias for cid-insights-product database-migrate",
    )
    mysql_migrate.add_argument(
        "--migrations-root",
        type=Path,
        default=DEFAULT_MIGRATIONS_ROOT,
    )

    subparsers.add_parser(
        "mysql-status",
        help="Compatibility alias for cid-insights-product database-status",
    )
    compact = subparsers.add_parser(
        "compact-data",
        help="Validate the current data closure and remove superseded local assets",
    )
    compact.add_argument("--repository-root", type=Path, default=Path("."))
    compact.add_argument(
        "--quality-policy",
        type=Path,
        default=Path("config/quality/defaults.json"),
    )
    compact_mode = compact.add_mutually_exclusive_group()
    compact_mode.add_argument("--apply", action="store_true")
    compact_mode.add_argument("--migrate-only", action="store_true")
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

    if args.command == "inspect-runs":
        try:
            report = inspect_runs(
                runs_root=args.root,
                active_only=args.active_only,
                limit=args.limit,
            )
        except (ValidationError, ValueError, OSError) as error:
            print(_format_validation_error(error), file=sys.stderr)
            raise SystemExit(1) from error
        print(report.model_dump_json(indent=2))
        return

    if args.command == "render-review-workspace":
        try:
            output_path = write_owner_review_workspace(
                runs_root=args.runs_root,
                output_path=args.output,
            )
        except (ValidationError, ValueError, FileNotFoundError, OSError) as error:
            print(_format_validation_error(error), file=sys.stderr)
            raise SystemExit(1) from error
        print(output_path)
        return

    if args.command == "inspect-production-readiness":
        if args.local_automation is not None:
            local_automation_path = args.local_automation
        else:
            try:
                local_automation_path = default_local_automation_path(args.schedule)
            except (OSError, TypeError, ValueError):
                # The readiness inspector will report the malformed schedule itself.
                local_automation_path = (
                    Path.home() / ".codex" / "automations" / "cid-insights" / "automation.toml"
                )
        report = inspect_production_readiness(
            repository_root=args.repository_root,
            baseline_path=args.baseline,
            link_health_snapshot_path=args.link_health_snapshot,
            identity_review_path=args.identity_review,
            source_manifest_path=args.sources,
            identity_policy_path=args.identity_policy,
            link_health_policy_path=args.link_health_policy,
            quality_policy_path=args.quality_policy,
            taxonomy_path=args.taxonomy,
            schedule_path=args.schedule,
            local_automation_path=local_automation_path,
        )
        print(report.model_dump_json(indent=2))
        if not report.safe_to_start:
            raise SystemExit(1)
        return

    if args.command == "inspect-coverage":
        try:
            report = inspect_analysis_coverage(
                baseline_path=args.baseline,
                analysis_root=args.analysis_root,
                runs_root=args.runs_root,
                quality_policy_path=args.quality_policy,
                schedule_path=args.schedule,
            )
        except (ValidationError, ValueError, FileNotFoundError, OSError) as error:
            print(_format_validation_error(error), file=sys.stderr)
            raise SystemExit(1) from error
        print(report.model_dump_json(indent=2))
        return

    if args.command == "write-analysis-history":
        try:
            output_paths = write_analysis_history(
                analysis_root=args.analysis_root,
                runs_root=args.runs_root,
                quality_policy_path=args.quality_policy,
                json_output=args.json_output,
                csv_output=args.csv_output,
            )
        except (ValidationError, ValueError, FileNotFoundError, OSError) as error:
            print(_format_validation_error(error), file=sys.stderr)
            raise SystemExit(1) from error
        for output_path in output_paths:
            print(output_path)
        return

    if args.command == "check-semantic-regression":
        try:
            report = inspect_semantic_regressions(
                regression_path=args.definition,
                analysis_root=args.analysis_root,
                quality_policy_path=args.quality_policy,
            )
        except (ValidationError, ValueError, FileNotFoundError, OSError) as error:
            print(_format_validation_error(error), file=sys.stderr)
            raise SystemExit(1) from error
        print(json.dumps(report, ensure_ascii=False, indent=2))
        if not report["ready"]:
            raise SystemExit(1)
        return

    if args.command == "prepare-run":
        try:
            summary_path = prepare_daily_run(
                runs_root=args.root,
                frozen_source=args.frozen_source,
                run_id=args.run_id,
                source_manifest_path=args.sources,
                taxonomy_version=args.taxonomy_version,
                identity_policy_path=args.identity_decisions,
                baseline_path=args.baseline,
                link_health_policy_path=(
                    None if args.skip_link_health else args.link_health_policy
                ),
                link_health_baseline_path=args.link_health_baseline,
                repository_url=args.repository_url,
                local_repository=args.local_repository,
                triggered_via=args.triggered_via,
                analysis_root=args.analysis_root,
                quality_policy_path=args.quality_policy,
            )
        except (
            ValidationError,
            ValueError,
            FileNotFoundError,
            OSError,
        ) as error:
            print(_format_validation_error(error), file=sys.stderr)
            raise SystemExit(1) from error
        print(summary_path)
        return

    if args.command == "bootstrap-baseline":
        try:
            baseline_path = bootstrap_source_baseline(
                baseline_path=args.output,
                source_manifest_path=args.sources,
                identity_policy_path=args.identity_decisions,
                repository_url=args.repository_url,
                local_repository=args.local_repository,
                force=args.force,
            )
        except (
            ValidationError,
            ValueError,
            FileNotFoundError,
            OSError,
        ) as error:
            print(_format_validation_error(error), file=sys.stderr)
            raise SystemExit(1) from error
        print(baseline_path)
        return

    if args.command == "prepare-backfill":
        try:
            summary_path = prepare_backfill_run(
                runs_root=args.root,
                run_id=args.run_id,
                baseline_path=args.baseline,
                analysis_root=args.analysis_root,
                quality_policy_path=args.quality_policy,
                taxonomy_version=args.taxonomy_version,
                limit=args.limit,
                collected_from=args.collected_from,
                collected_through=args.collected_through,
                selection_strategy=args.selection_strategy,
                triggered_via=args.triggered_via,
            )
        except (
            ValidationError,
            ValueError,
            FileNotFoundError,
            OSError,
        ) as error:
            print(_format_validation_error(error), file=sys.stderr)
            raise SystemExit(1) from error
        print(summary_path)
        return

    if args.command == "prepare-content-quality-refresh":
        try:
            summary_path = prepare_content_quality_refresh_run(
                runs_root=args.root,
                run_id=args.run_id,
                baseline_path=args.baseline,
                taxonomy_version=args.taxonomy_version,
                project_id=args.project_id,
                analysis_root=args.analysis_root,
                quality_policy_path=args.quality_policy,
                triggered_via=args.triggered_via,
                refresh_baseline_directory=args.refresh_baseline_directory,
            )
        except (
            ValidationError,
            ValueError,
            FileNotFoundError,
            OSError,
        ) as error:
            print(_format_validation_error(error), file=sys.stderr)
            raise SystemExit(1) from error
        print(summary_path)
        return

    if args.command in {"prepare-projects", "prepare-review"}:
        try:
            summary_path = prepare_manual_review_run(
                runs_root=args.root,
                run_id=args.run_id,
                baseline_path=args.baseline,
                taxonomy_version=args.taxonomy_version,
                project_ids=args.project_ids,
                analysis_root=args.analysis_root,
                quality_policy_path=args.quality_policy,
                triggered_via=args.triggered_via,
            )
        except (
            ValidationError,
            ValueError,
            FileNotFoundError,
            OSError,
        ) as error:
            print(_format_validation_error(error), file=sys.stderr)
            raise SystemExit(1) from error
        print(summary_path)
        return

    if args.command == "begin-research-attempt":
        try:
            result = begin_research_attempt(
                job_directory=args.job_directory,
                schedule_path=args.schedule,
                analysis_root=args.analysis_root,
                quality_policy_path=args.quality_policy,
            )
        except (ValidationError, ValueError, FileNotFoundError, OSError) as error:
            print(_format_validation_error(error), file=sys.stderr)
            raise SystemExit(1) from error
        print(result.model_dump_json(indent=2))
        return

    if args.command == "finish-research-attempt":
        try:
            ledger_path = finish_research_attempt(
                job_directory=args.job_directory,
                outcome=args.outcome,
                failure_code=args.failure_code,
                failure_message=args.message,
            )
        except (ValidationError, ValueError, FileNotFoundError, OSError) as error:
            print(_format_validation_error(error), file=sys.stderr)
            raise SystemExit(1) from error
        print(ledger_path)
        return

    if args.command == "authorize-research-retry":
        try:
            ledger_path = authorize_additional_research_attempts(
                job_directory=args.job_directory,
                additional_attempts=args.additional_attempts,
                note=args.note,
            )
        except (ValidationError, ValueError, FileNotFoundError, OSError) as error:
            print(_format_validation_error(error), file=sys.stderr)
            raise SystemExit(1) from error
        print(ledger_path)
        return

    if args.command == "validate-bundle":
        try:
            bundle = load_analysis_bundle(args.directory)
            content_issues = [
                check.message
                for check in check_analysis_content_consistency(bundle)
                if check.status.value != "passed"
            ]
            if content_issues:
                raise ValueError("\n".join(content_issues))
            if args.job is not None:
                job = load_analysis_job(args.job)
                bundle = bind_analysis_job(bundle, job)
                job_issues = []
                if bundle.analysis.project_id != job.project_id:
                    job_issues.append("bundle project_id differs from the Analysis Job")
                if bundle.run.job_id != job.job_id:
                    job_issues.append("Agent Run job_id differs from the Analysis Job")
                if bundle.run.source_fingerprint != job.source_fingerprint:
                    job_issues.append("Agent Run source fingerprint differs from the Analysis Job")
                if bundle.run.prompt_version != job.prompt_version:
                    job_issues.append("Agent Run Prompt version differs from the Analysis Job")
                if bundle.run.analysis_schema_version != job.required_schema.removeprefix(
                    "project-analysis-"
                ):
                    job_issues.append("Agent Run analysis schema differs from the Analysis Job")
                if bundle.run.taxonomy_version != job.taxonomy_version:
                    job_issues.append("Agent Run taxonomy version differs from the Analysis Job")
                if job.evidence_snapshot_requirement == "required" and (
                    bundle.source_snapshots is None
                    or bundle.evidence.schema_version != "1.1"
                    or any(
                        evidence.source_snapshot_id is None for evidence in bundle.evidence.evidence
                    )
                ):
                    job_issues.append(
                        "Analysis Job requires Evidence 1.1 and source snapshots "
                        "for every evidence item"
                    )
                if job.prior_analysis is not None:
                    if bundle.analysis.analysis_id == job.prior_analysis.analysis_id:
                        job_issues.append("perspective upgrade must create a new analysis_id")
                    prior_directory = args.job.parent / job.prior_analysis.input_directory
                    try:
                        prior_bundle = load_analysis_bundle(prior_directory)
                    except (ValueError, FileNotFoundError, OSError) as error:
                        job_issues.append(f"prior analysis input is invalid: {error}")
                    else:
                        if prior_bundle.analysis.project_id != job.project_id:
                            job_issues.append(
                                "prior analysis project differs from the Analysis Job"
                            )
                        if prior_bundle.analysis.analysis_id != job.prior_analysis.analysis_id:
                            job_issues.append("prior analysis id differs from the Analysis Job")
                        if (
                            prior_bundle.analysis.schema_version
                            != job.prior_analysis.schema_version
                        ):
                            job_issues.append("prior analysis schema differs from the Analysis Job")
                        if (
                            analysis_bundle_sha256(prior_directory)
                            != job.prior_analysis.bundle_sha256
                        ):
                            job_issues.append(
                                "prior analysis bundle hash differs from the Analysis Job"
                            )
                if job_issues:
                    raise ValueError("\n".join(job_issues))
                review = review_analysis_bundle(
                    job=job,
                    bundle=bundle,
                    policy=load_quality_policy(args.quality_policy),
                    taxonomy=load_taxonomy(args.taxonomy),
                )
                rejected_checks = [
                    check.message
                    for check in review.checks
                    if check.status.value == "failed"
                    or (
                        check.check_id in PRE_FINALIZE_REQUIRED_CHECKS
                        and check.status.value != "passed"
                    )
                ]
                if rejected_checks:
                    raise ValueError("\n".join(rejected_checks))
        except (ValidationError, ValueError, FileNotFoundError) as error:
            print(_format_validation_error(error), file=sys.stderr)
            raise SystemExit(1) from error
        print(f"valid bundle: {bundle.analysis.project_id}")
        return

    if args.command == "process-run":
        try:
            summary_path = process_analysis_outputs(
                run_directory=args.run_directory,
                quality_policy_path=args.quality_policy,
                taxonomy_path=args.taxonomy,
            )
        except (
            ValidationError,
            ValueError,
            FileNotFoundError,
            OSError,
            RuntimeError,
        ) as error:
            print(_format_validation_error(error), file=sys.stderr)
            raise SystemExit(1) from error
        print(summary_path)
        return

    if args.command == "resume-review":
        try:
            resumed_directory = resume_review_job(
                run_directory=args.run_directory,
                job_id=args.job_id,
                reviewer_note=args.note,
            )
        except (ValidationError, ValueError, FileNotFoundError, OSError) as error:
            print(_format_validation_error(error), file=sys.stderr)
            raise SystemExit(1) from error
        print(resumed_directory)
        return

    if args.command == "build-serving":
        try:
            manifest_path = build_serving_bundle(
                parsed_snapshot_path=args.parsed_snapshot,
                analysis_root=args.analysis_root,
                serving_root=args.output,
                taxonomy_version=args.taxonomy_version,
                quality_policy=load_quality_policy(args.quality_policy),
                link_health_snapshot_path=args.link_health_snapshot,
                identity_review_path=args.identity_review,
            )
        except (
            ValidationError,
            ValueError,
            FileNotFoundError,
            OSError,
        ) as error:
            print(_format_validation_error(error), file=sys.stderr)
            raise SystemExit(1) from error
        print(manifest_path)
        return

    if args.command == "publish-web-data":
        try:
            manifest_path = publish_frontend_bundle(
                serving_manifest_path=args.serving_manifest,
                public_data_root=args.output,
                presentation_config_path=args.presentation_config,
                macro_insight_root=args.macro_insight_root,
            )
        except (
            ValidationError,
            ValueError,
            FileExistsError,
            FileNotFoundError,
            OSError,
        ) as error:
            print(_format_validation_error(error), file=sys.stderr)
            raise SystemExit(1) from error
        print(manifest_path)
        return

    if args.command == "render-readme-summary":
        try:
            result = synchronize_readme_summary(
                public_data_root=args.public_data_root,
                readme_path=args.readme,
                check=args.check,
            )
        except (
            ValidationError,
            ValueError,
            FileNotFoundError,
            OSError,
        ) as error:
            print(_format_validation_error(error), file=sys.stderr)
            raise SystemExit(1) from error
        verb = "verified" if args.check else result
        print(f"{verb} README summary: {args.readme}")
        return

    if args.command == "render-owner-status":
        try:
            result = synchronize_owner_status(
                public_data_root=args.public_data_root,
                document_path=args.document,
                check=args.check,
            )
        except (
            ValidationError,
            ValueError,
            FileNotFoundError,
            OSError,
        ) as error:
            print(_format_validation_error(error), file=sys.stderr)
            raise SystemExit(1) from error
        verb = "verified" if args.check else result
        print(f"{verb} Owner status summary: {args.document}")
        return

    if args.command == "build-analytical":
        try:
            manifest_path = build_analytical_snapshot(
                serving_manifest_path=args.serving_manifest,
                output_root=args.output,
            )
        except (
            ValidationError,
            ValueError,
            FileExistsError,
            FileNotFoundError,
            OSError,
        ) as error:
            print(_format_validation_error(error), file=sys.stderr)
            raise SystemExit(1) from error
        print(manifest_path)
        return

    if args.command == "prepare-macro-insight":
        try:
            job_path = prepare_macro_insight_job(
                repository_root=args.repository_root,
                serving_manifest_path=args.serving_manifest,
                output_root=args.output,
                report_type=args.report_type,
                period_start=args.period_start,
                period_end=args.period_end,
                topic=args.topic,
                triggered_via=args.triggered_via,
            )
        except (ValidationError, ValueError, FileNotFoundError, OSError) as error:
            print(_format_validation_error(error), file=sys.stderr)
            raise SystemExit(1) from error
        print(job_path)
        return

    if args.command == "validate-macro-insight":
        try:
            bundle = validate_macro_insight_bundle(
                repository_root=args.repository_root,
                job_path=args.job,
                output_directory=args.output_directory,
            )
        except (ValidationError, ValueError, FileNotFoundError, OSError) as error:
            print(_format_validation_error(error), file=sys.stderr)
            raise SystemExit(1) from error
        print(f"valid macro Insight bundle: {bundle.report.report_id}")
        return

    if args.command == "promote-macro-insight":
        try:
            destination = promote_macro_insight_bundle(
                repository_root=args.repository_root,
                job_path=args.job,
                output_directory=args.output_directory,
                destination_root=args.destination,
            )
        except (ValidationError, ValueError, FileNotFoundError, OSError) as error:
            print(_format_validation_error(error), file=sys.stderr)
            raise SystemExit(1) from error
        print(destination)
        return

    if args.command == "publish-run":
        try:
            summary_path = publish_daily_run(
                run_directory=args.run_directory,
                analysis_root=args.analysis_root,
                serving_root=args.serving_root,
                public_data_root=args.public_data_root,
                analytical_root=args.analytical_root,
                baseline_path=args.baseline,
                link_health_baseline_path=args.link_health_baseline,
                identity_review_baseline_path=args.identity_review_baseline,
                taxonomy_version=args.taxonomy_version,
                quality_policy_path=args.quality_policy,
            )
        except (
            ValidationError,
            ValueError,
            FileExistsError,
            FileNotFoundError,
            OSError,
        ) as error:
            print(_format_validation_error(error), file=sys.stderr)
            raise SystemExit(1) from error
        print(summary_path)
        return

    if args.command == "publish-approved":
        try:
            summary_path = publish_approved_maintenance_analyses(
                run_directory=args.run_directory,
                baseline_path=args.baseline,
                analysis_root=args.analysis_root,
                serving_root=args.serving_root,
                public_data_root=args.public_data_root,
                analytical_root=args.analytical_root,
                link_health_baseline_path=args.link_health_baseline,
                identity_review_baseline_path=args.identity_review_baseline,
                taxonomy_version=args.taxonomy_version,
                quality_policy_path=args.quality_policy,
            )
        except (
            ValidationError,
            ValueError,
            FileExistsError,
            FileNotFoundError,
            OSError,
        ) as error:
            print(_format_validation_error(error), file=sys.stderr)
            raise SystemExit(1) from error
        print(summary_path)
        return

    if args.command == "promote-run":
        try:
            summary_path = promote_daily_run(
                run_directory=args.run_directory,
                analysis_root=args.analysis_root,
                quality_policy_path=args.quality_policy,
                baseline_path=args.baseline,
                link_health_baseline_path=args.link_health_baseline,
                identity_review_baseline_path=args.identity_review_baseline,
            )
        except (ValidationError, ValueError, FileNotFoundError, OSError) as error:
            print(_format_validation_error(error), file=sys.stderr)
            raise SystemExit(1) from error
        print(summary_path)
        return

    if args.command == "promote-approved":
        try:
            summary_path = promote_approved_maintenance_analyses(
                run_directory=args.run_directory,
                analysis_root=args.analysis_root,
                quality_policy_path=args.quality_policy,
            )
        except (ValidationError, ValueError, FileNotFoundError, OSError) as error:
            print(_format_validation_error(error), file=sys.stderr)
            raise SystemExit(1) from error
        print(summary_path)
        return

    if args.command == "mysql-migrate":
        try:
            report = migrate_mysql(
                MySqlSettings.from_environment(),
                migrations_root=args.migrations_root,
            )
        except (
            MySqlConfigurationError,
            MySQLError,
            ValueError,
            FileNotFoundError,
            OSError,
        ) as error:
            print(_format_validation_error(error), file=sys.stderr)
            raise SystemExit(1) from error
        print(json.dumps(report, ensure_ascii=False, indent=2, default=str))
        return

    if args.command == "mysql-status":
        try:
            report = inspect_mysql(MySqlSettings.from_environment())
        except (
            MySqlConfigurationError,
            MySQLError,
            ValueError,
            FileNotFoundError,
            OSError,
        ) as error:
            print(_format_validation_error(error), file=sys.stderr)
            raise SystemExit(1) from error
        print(json.dumps(report, ensure_ascii=False, indent=2, default=str))
        return

    if args.command == "compact-data":
        try:
            report = compact_repository_data(
                repository_root=args.repository_root,
                quality_policy_path=args.quality_policy,
                apply=args.apply,
                migrate_only=args.migrate_only,
            )
        except (ValidationError, ValueError, FileNotFoundError, OSError) as error:
            print(_format_validation_error(error), file=sys.stderr)
            raise SystemExit(1) from error
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return

    parser.error("unknown command")

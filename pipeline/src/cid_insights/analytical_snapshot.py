from __future__ import annotations

import hashlib
import json
import re
import shutil
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any

import duckdb

from cid_insights.contracts.analytical import (
    AnalyticalCatalogFile,
    AnalyticalReconciliation,
    AnalyticalRelation,
    AnalyticalSnapshotManifest,
    CurrentAnalyticalSnapshot,
)
from cid_insights.contracts.metrics import AnalyticsPayload
from cid_insights.contracts.serving import (
    AnalysisHealthPayload,
    CanonicalDataset,
    CountMetric,
    DataHealthPayload,
    OverviewPayload,
    ReportsPayload,
)
from cid_insights.serving import validate_serving_bundle

_RELATION_NAME = re.compile(r"^[a-z][a-z0-9_]*$")


@dataclass(frozen=True)
class _RelationSpec:
    layer: str
    name: str
    columns: tuple[tuple[str, str], ...]
    rows: tuple[tuple[Any, ...], ...]


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), sort_keys=True)


def _value(value: Any) -> Any:
    return value.value if isinstance(value, Enum) else value


def _file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _write_json(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = path.with_name(f".{path.name}.tmp")
    temporary_path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    temporary_path.replace(path)


def _metric(metrics: list[CountMetric] | list[Any], metric_id: str) -> Any:
    return next(metric for metric in metrics if metric.metric_id == metric_id)


def _load_payload(path: Path, model: type[Any]) -> Any:
    return model.model_validate_json(path.read_text(encoding="utf-8"))


def _assert_payload_versions(data_version: str, *payloads: Any) -> None:
    mismatches = [
        payload.meta.data_version
        for payload in payloads
        if payload.meta.data_version != data_version
    ]
    if mismatches:
        raise ValueError(
            "serving payload data versions do not match the manifest: "
            + ", ".join(sorted(set(mismatches)))
        )


def _canonical_relations(dataset: CanonicalDataset) -> list[_RelationSpec]:
    project_rows = tuple(
        (
            dataset.data_version,
            project.project_id,
            project.project_name,
            project.developer_id,
            project.developer_name,
            project.primary_url,
            project.canonical_url,
            _value(project.status),
            project.first_collected_on,
            project.last_collected_on,
            _json(project.source_boards),
            project.analysis_status,
            len(project.source_records),
        )
        for project in dataset.projects
    )
    developer_projects: dict[str, set[str]] = {}
    developer_names: dict[str, Counter[str]] = {}
    for project in dataset.projects:
        developer_projects.setdefault(project.developer_id, set()).add(project.project_id)
        developer_names.setdefault(project.developer_id, Counter())[project.developer_name] += 1
    developer_rows = tuple(
        (
            dataset.data_version,
            developer_id,
            sorted(
                developer_names[developer_id],
                key=lambda name: (-developer_names[developer_id][name], name),
            )[0],
            len(project_ids),
        )
        for developer_id, project_ids in sorted(developer_projects.items())
    )
    source_record_rows = tuple(
        (
            dataset.data_version,
            record.source_record_id,
            record.project_id,
            record.developer_id,
            record.source_snapshot_id,
            record.source_revision,
            record.source_id,
            record.source_path,
            record.source_board,
            record.archived_source,
            record.line_start,
            record.line_end,
            record.collected_on,
            record.developer_name,
            record.developer_location,
            record.developer_github_url,
            _json(record.developer_links),
            record.project_name,
            record.project_url,
            record.canonical_project_url,
            _value(record.project_status),
            record.project_description,
            _json(record.more_information_urls),
            record.raw_markdown,
        )
        for project in dataset.projects
        for record in project.source_records
    )
    return [
        _RelationSpec(
            layer="canonical",
            name="canonical_projects",
            columns=(
                ("data_version", "VARCHAR"),
                ("project_id", "VARCHAR"),
                ("project_name", "VARCHAR"),
                ("developer_id", "VARCHAR"),
                ("developer_name", "VARCHAR"),
                ("primary_url", "VARCHAR"),
                ("canonical_url", "VARCHAR"),
                ("status", "VARCHAR"),
                ("first_collected_on", "DATE"),
                ("last_collected_on", "DATE"),
                ("source_boards_json", "JSON"),
                ("analysis_status", "VARCHAR"),
                ("source_record_count", "INTEGER"),
            ),
            rows=project_rows,
        ),
        _RelationSpec(
            layer="canonical",
            name="canonical_developers",
            columns=(
                ("data_version", "VARCHAR"),
                ("developer_id", "VARCHAR"),
                ("developer_name", "VARCHAR"),
                ("project_count", "INTEGER"),
            ),
            rows=developer_rows,
        ),
        _RelationSpec(
            layer="canonical",
            name="canonical_source_records",
            columns=(
                ("data_version", "VARCHAR"),
                ("source_record_id", "VARCHAR"),
                ("project_id", "VARCHAR"),
                ("developer_id", "VARCHAR"),
                ("source_snapshot_id", "VARCHAR"),
                ("source_revision", "VARCHAR"),
                ("source_id", "VARCHAR"),
                ("source_path", "VARCHAR"),
                ("source_board", "VARCHAR"),
                ("archived_source", "BOOLEAN"),
                ("line_start", "INTEGER"),
                ("line_end", "INTEGER"),
                ("collected_on", "DATE"),
                ("developer_name", "VARCHAR"),
                ("developer_location", "VARCHAR"),
                ("developer_github_url", "VARCHAR"),
                ("developer_links_json", "JSON"),
                ("project_name", "VARCHAR"),
                ("project_url", "VARCHAR"),
                ("canonical_project_url", "VARCHAR"),
                ("project_status", "VARCHAR"),
                ("project_description", "VARCHAR"),
                ("more_information_urls_json", "JSON"),
                ("raw_markdown", "VARCHAR"),
            ),
            rows=source_record_rows,
        ),
    ]


def _project_dimension_rows(dataset: CanonicalDataset) -> tuple[tuple[Any, ...], ...]:
    rows: set[tuple[Any, ...]] = set()
    for project in dataset.projects:
        for source_board in project.source_boards:
            rows.add(
                (
                    dataset.data_version,
                    project.project_id,
                    project.analysis_status,
                    "source_board",
                    source_board,
                    dataset.taxonomy_version,
                )
            )
        analysis = project.latest_analysis
        if analysis is None:
            continue
        dimensions = {
            "primary_domain": [analysis.taxonomy.primary_domain],
            "secondary_domain": analysis.taxonomy.secondary_domains,
            "target_user": analysis.taxonomy.user_tags,
            "primary_jtbd": [analysis.taxonomy.primary_jtbd],
            "capability": analysis.taxonomy.capability_tags,
            "human_need": analysis.taxonomy.human_need_tags,
            "technical_domain": analysis.taxonomy.technical_domain_tags,
            "technical_layer": analysis.taxonomy.technical_layer_tags,
            "technology": analysis.taxonomy.technology_tags,
            "product_form": analysis.product_model.product_forms,
            "platform": analysis.product_model.platforms,
            "ai_role": [_value(analysis.product_model.ai_role)],
            "delivery_mode": analysis.product_model.delivery_mode,
            "privacy_characteristic": analysis.product_model.privacy_characteristics,
            "pricing_model": analysis.business_and_technology.pricing_model,
            "usage_context": analysis.problem_model.usage_contexts,
        }
        for dimension, values in dimensions.items():
            for dimension_value in values:
                rows.add(
                    (
                        dataset.data_version,
                        project.project_id,
                        project.analysis_status,
                        dimension,
                        dimension_value,
                        dataset.taxonomy_version,
                    )
                )
    return tuple(sorted(rows))


def _enriched_relations(dataset: CanonicalDataset) -> list[_RelationSpec]:
    analyzed_projects = [
        project for project in dataset.projects if project.latest_analysis is not None
    ]
    analysis_rows = tuple(
        (
            dataset.data_version,
            project.project_id,
            project.latest_analysis.analysis_id,
            project.analysis_status,
            project.latest_analysis.analyzed_at,
            project.latest_analysis.taxonomy.primary_domain,
            project.latest_analysis.taxonomy.primary_jtbd,
            _value(project.latest_analysis.product_model.ai_role),
            project.latest_analysis.business_and_technology.open_source,
            project.latest_analysis.quality.analysis_confidence,
            project.latest_analysis.quality.evidence_coverage,
            project.latest_analysis.quality.review_required,
            project.analysis_run.model if project.analysis_run else None,
            project.analysis_run.prompt_version if project.analysis_run else None,
            project.analysis_run.taxonomy_version if project.analysis_run else None,
            len(project.analysis_run.sources_visited) if project.analysis_run else 0,
            len(project.latest_analysis.claims),
            len(project.evidence.evidence) if project.evidence else 0,
            project.review_audit.resolution if project.review_audit else None,
            project.review_audit.content_changed if project.review_audit else None,
            _json(project.latest_analysis.model_dump(mode="json")),
        )
        for project in analyzed_projects
        if project.latest_analysis is not None
    )
    claim_rows = tuple(
        (
            dataset.data_version,
            project.project_id,
            project.latest_analysis.analysis_id,
            claim.claim_id,
            _value(claim.kind),
            claim.statement,
            claim.confidence,
            len(claim.evidence_ids),
            bool(claim.evidence_ids),
            _json(claim.evidence_ids),
        )
        for project in analyzed_projects
        if project.latest_analysis is not None
        for claim in project.latest_analysis.claims
    )
    evidence_rows = tuple(
        (
            dataset.data_version,
            project.project_id,
            project.latest_analysis.analysis_id,
            evidence.evidence_id,
            evidence.source_type,
            str(evidence.source_url),
            evidence.source_snapshot_id,
            evidence.accessed_at,
            _value(evidence.strength),
            evidence.excerpt,
            _json(evidence.supports),
        )
        for project in analyzed_projects
        if project.latest_analysis is not None and project.evidence is not None
        for evidence in project.evidence.evidence
    )
    return [
        _RelationSpec(
            layer="enriched",
            name="enriched_project_analyses",
            columns=(
                ("data_version", "VARCHAR"),
                ("project_id", "VARCHAR"),
                ("analysis_id", "VARCHAR"),
                ("analysis_status", "VARCHAR"),
                ("analyzed_at", "TIMESTAMPTZ"),
                ("primary_domain", "VARCHAR"),
                ("primary_jtbd", "VARCHAR"),
                ("ai_role", "VARCHAR"),
                ("open_source", "VARCHAR"),
                ("analysis_confidence", "DOUBLE"),
                ("evidence_coverage", "DOUBLE"),
                ("review_required", "BOOLEAN"),
                ("model", "VARCHAR"),
                ("prompt_version", "VARCHAR"),
                ("taxonomy_version", "VARCHAR"),
                ("source_count", "INTEGER"),
                ("claim_count", "INTEGER"),
                ("evidence_count", "INTEGER"),
                ("review_resolution", "VARCHAR"),
                ("review_content_changed", "BOOLEAN"),
                ("analysis_json", "JSON"),
            ),
            rows=analysis_rows,
        ),
        _RelationSpec(
            layer="enriched",
            name="enriched_project_dimensions",
            columns=(
                ("data_version", "VARCHAR"),
                ("project_id", "VARCHAR"),
                ("analysis_status", "VARCHAR"),
                ("dimension", "VARCHAR"),
                ("value", "VARCHAR"),
                ("taxonomy_version", "VARCHAR"),
            ),
            rows=_project_dimension_rows(dataset),
        ),
        _RelationSpec(
            layer="enriched",
            name="enriched_claims",
            columns=(
                ("data_version", "VARCHAR"),
                ("project_id", "VARCHAR"),
                ("analysis_id", "VARCHAR"),
                ("claim_id", "VARCHAR"),
                ("kind", "VARCHAR"),
                ("statement", "VARCHAR"),
                ("confidence", "DOUBLE"),
                ("evidence_count", "INTEGER"),
                ("is_supported", "BOOLEAN"),
                ("evidence_ids_json", "JSON"),
            ),
            rows=claim_rows,
        ),
        _RelationSpec(
            layer="enriched",
            name="enriched_evidence",
            columns=(
                ("data_version", "VARCHAR"),
                ("project_id", "VARCHAR"),
                ("analysis_id", "VARCHAR"),
                ("evidence_id", "VARCHAR"),
                ("source_type", "VARCHAR"),
                ("source_url", "VARCHAR"),
                ("source_snapshot_id", "VARCHAR"),
                ("accessed_at", "TIMESTAMPTZ"),
                ("strength", "VARCHAR"),
                ("excerpt", "VARCHAR"),
                ("supports_json", "JSON"),
            ),
            rows=evidence_rows,
        ),
    ]


def _metrics_relations(
    *,
    dataset: CanonicalDataset,
    overview: OverviewPayload,
    analytics: AnalyticsPayload,
    reports: ReportsPayload,
    analysis_health: AnalysisHealthPayload,
    data_health: DataHealthPayload,
) -> list[_RelationSpec]:
    metric_rows = tuple(
        (
            dataset.data_version,
            scope,
            metric.metric_id,
            metric.label,
            metric.value,
            metric.numerator,
            metric.denominator,
            metric.unit,
        )
        for scope, metrics in (
            ("overview", overview.metrics),
            ("analysis_health", analysis_health.metrics),
            ("data_health", data_health.metrics),
        )
        for metric in metrics
    )
    distribution_rows = tuple(
        (
            dataset.data_version,
            scope,
            distribution.dimension,
            distribution.sample_size,
            item.value,
            item.label,
            item.count,
            item.share,
        )
        for scope, distributions in (
            ("overview", overview.distributions),
            ("analysis_health", analysis_health.distributions),
        )
        for distribution in distributions
        for item in distribution.items
    )
    matrix_rows = tuple(
        (
            dataset.data_version,
            matrix.matrix_id,
            matrix.x_dimension,
            matrix.y_dimension,
            matrix.sample_size,
            cell.x_value,
            cell.y_value,
            cell.count,
            cell.share_of_x,
            cell.eligible_for_insight,
            _json(cell.project_ids),
        )
        for matrix in analytics.matrices
        for cell in matrix.cells
    )
    association_rows = tuple(
        (
            dataset.data_version,
            rule.antecedent_dimension,
            rule.antecedent_value,
            rule.consequent_dimension,
            rule.consequent_value,
            rule.support_count,
            rule.support,
            rule.confidence,
            rule.lift,
            _json(rule.project_ids),
        )
        for rule in analytics.association_rules
    )
    similarity_rows = tuple(
        (
            dataset.data_version,
            similarity.project_id,
            similarity.similar_project_id,
            similarity.score,
            _json(similarity.shared_signals),
        )
        for similarity in analytics.similar_projects
    )
    trend_window_rows = tuple(
        (
            dataset.data_version,
            window.window,
            window.start,
            window.end,
            window.total_project_count,
            window.analyzed_project_count,
            window.analysis_coverage,
            window.minimum_project_count_met,
            window.minimum_analysis_coverage_met,
            window.eligible_for_comparison,
        )
        for window in analytics.trend_windows
    )
    insight_rows = tuple(
        (
            dataset.data_version,
            insight.insight_id,
            insight.insight_type,
            insight.dimension,
            insight.value,
            insight.direction,
            insight.recent_start,
            insight.recent_end,
            insight.comparison_start,
            insight.comparison_end,
            insight.metrics.recent_count,
            insight.metrics.previous_count,
            insight.metrics.recent_sample_size,
            insight.metrics.previous_sample_size,
            insight.metrics.recent_share,
            insight.metrics.previous_share,
            insight.metrics.absolute_change,
            insight.metrics.share_change,
            insight.strength,
            _json(insight.representative_project_ids),
            _json(insight.limitations),
        )
        for insight in analytics.insight_candidates
    )
    research = analytics.research
    period_population_rows = tuple(
        (
            dataset.data_version,
            research.run.analytics_run_id,
            population.period.period_id,
            population.period.grain,
            population.period.start,
            population.period.end,
            population.period.status,
            population.period.observed_days,
            population.period.total_days,
            population.denominator,
            population.total_project_count,
            population.analyzed_project_count,
            population.analysis_coverage,
            population.developer_count,
            population.repeat_developer_count,
            population.repeat_developer_share,
            _json(population.source_board_project_counts),
            _json(population.project_ids),
        )
        for population in research.period_populations
    )
    metric_definition_rows = tuple(
        (
            dataset.data_version,
            research.run.analytics_run_id,
            definition.metric_id,
            definition.metric_version,
            definition.period_grain,
            definition.dimension,
            definition.dimension_value,
            _json(definition.numerator_definition.model_dump(mode="json")),
            _json(definition.denominator_definition.model_dump(mode="json")),
            definition.multi_value_policy,
            definition.denominator_policy,
            definition.unknown_policy,
            definition.uncertainty_method,
            definition.minimum_precision.minimum_denominator,
            definition.minimum_precision.maximum_interval_width_pp,
            definition.minimum_material_effect_pp,
            _json(definition.model_dump(mode="json")),
        )
        for definition in research.metric_definitions
    )
    metric_observation_rows = tuple(
        (
            dataset.data_version,
            research.run.analytics_run_id,
            observation.observation_id,
            observation.metric_id,
            observation.period.period_id,
            observation.period.grain,
            observation.period.start,
            observation.period.end,
            observation.period.status,
            observation.value,
            observation.count,
            observation.denominator,
            observation.unknown_count,
            observation.coverage,
            observation.known_only_value,
            observation.uncertainty.low,
            observation.uncertainty.high,
            _json(observation.project_ids),
        )
        for observation in research.observations
    )
    rolling_window_rows = tuple(
        (
            dataset.data_version,
            research.run.analytics_run_id,
            item.rolling_window_id,
            item.metric_id,
            item.grain,
            item.window_size,
            item.end_period_id,
            item.count,
            item.denominator,
            item.value,
            item.unknown_count,
            item.coverage,
            item.uncertainty.low,
            item.uncertainty.high,
            _json(item.period_ids),
            _json(item.project_ids),
        )
        for item in research.rolling_windows
    )
    comparison_rows = tuple(
        (
            dataset.data_version,
            research.run.analytics_run_id,
            comparison.comparison_id,
            comparison.metric_id,
            comparison.recent_count,
            comparison.baseline_count,
            comparison.recent_denominator,
            comparison.baseline_denominator,
            comparison.recent_share,
            comparison.baseline_share,
            comparison.recent_coverage,
            comparison.baseline_coverage,
            comparison.share_change_pp,
            comparison.difference_uncertainty.low,
            comparison.difference_uncertainty.high,
            comparison.p_value,
            comparison.q_value,
            comparison.precision_met,
            comparison.coverage_met,
            comparison.material_effect,
            comparison.comparable,
            _json(comparison.model_dump(mode="json")),
        )
        for comparison in research.comparisons
    )
    trend_result_rows = tuple(
        (
            dataset.data_version,
            research.run.analytics_run_id,
            trend.trend_id,
            trend.metric_id,
            trend.comparison_id,
            trend.grain,
            trend.direction,
            trend.coefficient,
            trend.standard_error,
            trend.p_value,
            trend.q_value,
            trend.robust_slope,
            trend.source_adjusted_direction,
            trend.developer_normalized_direction,
            trend.sensitivity_conflict,
            trend.confounding_warning,
            trend.evidence_grade,
            _json(trend.model_dump(mode="json")),
        )
        for trend in research.trends
    )
    chart_dataset_rows = tuple(
        (
            dataset.data_version,
            research.run.analytics_run_id,
            chart.dataset_id,
            _json(chart.columns),
            _json(chart.rows),
            _json(chart.metric_ids),
        )
        for chart in research.chart_datasets
    )
    chart_spec_rows = tuple(
        (
            dataset.data_version,
            research.run.analytics_run_id,
            chart.chart_id,
            chart.dataset_id,
            chart.family,
            chart.variant,
            chart.question,
            chart.renderer,
            _json(chart.model_dump(mode="json")),
        )
        for chart in research.chart_specs
    )
    report_rows = tuple(
        (
            dataset.data_version,
            report.report_id,
            report.report_type,
            report.title,
            report.period_start,
            report.period_end,
            report.project_count,
            report.claim_count,
            report.supported_claim_count,
            report.evidence_coverage,
            report.summary,
            report.selection_note,
            _json(report.limitations),
        )
        for report in reports.reports
    )
    report_project_rows = tuple(
        (
            dataset.data_version,
            report.report_id,
            position,
            project.project_id,
        )
        for report in reports.reports
        for position, project in enumerate(report.projects, start=1)
    )
    return [
        _RelationSpec(
            layer="metrics",
            name="metric_snapshots",
            columns=(
                ("data_version", "VARCHAR"),
                ("scope", "VARCHAR"),
                ("metric_id", "VARCHAR"),
                ("label", "VARCHAR"),
                ("value", "DOUBLE"),
                ("numerator", "BIGINT"),
                ("denominator", "BIGINT"),
                ("unit", "VARCHAR"),
            ),
            rows=metric_rows,
        ),
        _RelationSpec(
            layer="metrics",
            name="distribution_items",
            columns=(
                ("data_version", "VARCHAR"),
                ("scope", "VARCHAR"),
                ("dimension", "VARCHAR"),
                ("sample_size", "BIGINT"),
                ("value", "VARCHAR"),
                ("label", "VARCHAR"),
                ("count", "BIGINT"),
                ("share", "DOUBLE"),
            ),
            rows=distribution_rows,
        ),
        _RelationSpec(
            layer="metrics",
            name="matrix_cells",
            columns=(
                ("data_version", "VARCHAR"),
                ("matrix_id", "VARCHAR"),
                ("x_dimension", "VARCHAR"),
                ("y_dimension", "VARCHAR"),
                ("sample_size", "BIGINT"),
                ("x_value", "VARCHAR"),
                ("y_value", "VARCHAR"),
                ("count", "BIGINT"),
                ("share_of_x", "DOUBLE"),
                ("eligible_for_insight", "BOOLEAN"),
                ("project_ids_json", "JSON"),
            ),
            rows=matrix_rows,
        ),
        _RelationSpec(
            layer="metrics",
            name="association_rules",
            columns=(
                ("data_version", "VARCHAR"),
                ("antecedent_dimension", "VARCHAR"),
                ("antecedent_value", "VARCHAR"),
                ("consequent_dimension", "VARCHAR"),
                ("consequent_value", "VARCHAR"),
                ("support_count", "BIGINT"),
                ("support", "DOUBLE"),
                ("confidence", "DOUBLE"),
                ("lift", "DOUBLE"),
                ("project_ids_json", "JSON"),
            ),
            rows=association_rows,
        ),
        _RelationSpec(
            layer="metrics",
            name="similar_projects",
            columns=(
                ("data_version", "VARCHAR"),
                ("project_id", "VARCHAR"),
                ("similar_project_id", "VARCHAR"),
                ("score", "DOUBLE"),
                ("shared_signals_json", "JSON"),
            ),
            rows=similarity_rows,
        ),
        _RelationSpec(
            layer="metrics",
            name="trend_window_coverage",
            columns=(
                ("data_version", "VARCHAR"),
                ("window_name", "VARCHAR"),
                ("start_date", "DATE"),
                ("end_date", "DATE"),
                ("total_project_count", "BIGINT"),
                ("analyzed_project_count", "BIGINT"),
                ("analysis_coverage", "DOUBLE"),
                ("minimum_project_count_met", "BOOLEAN"),
                ("minimum_analysis_coverage_met", "BOOLEAN"),
                ("eligible_for_comparison", "BOOLEAN"),
            ),
            rows=trend_window_rows,
        ),
        _RelationSpec(
            layer="metrics",
            name="insight_candidates",
            columns=(
                ("data_version", "VARCHAR"),
                ("insight_id", "VARCHAR"),
                ("insight_type", "VARCHAR"),
                ("dimension", "VARCHAR"),
                ("value", "VARCHAR"),
                ("direction", "VARCHAR"),
                ("recent_start", "DATE"),
                ("recent_end", "DATE"),
                ("comparison_start", "DATE"),
                ("comparison_end", "DATE"),
                ("recent_count", "BIGINT"),
                ("previous_count", "BIGINT"),
                ("recent_sample_size", "BIGINT"),
                ("previous_sample_size", "BIGINT"),
                ("recent_share", "DOUBLE"),
                ("previous_share", "DOUBLE"),
                ("absolute_change", "BIGINT"),
                ("share_change", "DOUBLE"),
                ("strength", "VARCHAR"),
                ("representative_project_ids_json", "JSON"),
                ("limitations_json", "JSON"),
            ),
            rows=insight_rows,
        ),
        _RelationSpec(
            layer="metrics",
            name="research_period_populations",
            columns=(
                ("data_version", "VARCHAR"),
                ("analytics_run_id", "VARCHAR"),
                ("period_id", "VARCHAR"),
                ("period_grain", "VARCHAR"),
                ("period_start", "DATE"),
                ("period_end", "DATE"),
                ("period_status", "VARCHAR"),
                ("observed_days", "INTEGER"),
                ("total_days", "INTEGER"),
                ("denominator", "BIGINT"),
                ("total_project_count", "BIGINT"),
                ("analyzed_project_count", "BIGINT"),
                ("analysis_coverage", "DOUBLE"),
                ("developer_count", "BIGINT"),
                ("repeat_developer_count", "BIGINT"),
                ("repeat_developer_share", "DOUBLE"),
                ("source_board_project_counts_json", "JSON"),
                ("project_ids_json", "JSON"),
            ),
            rows=period_population_rows,
        ),
        _RelationSpec(
            layer="metrics",
            name="research_metric_definitions",
            columns=(
                ("data_version", "VARCHAR"),
                ("analytics_run_id", "VARCHAR"),
                ("metric_id", "VARCHAR"),
                ("metric_version", "INTEGER"),
                ("period_grain", "VARCHAR"),
                ("dimension", "VARCHAR"),
                ("dimension_value", "VARCHAR"),
                ("numerator_definition_json", "JSON"),
                ("denominator_definition_json", "JSON"),
                ("multi_value_policy", "VARCHAR"),
                ("denominator_policy", "VARCHAR"),
                ("unknown_policy", "VARCHAR"),
                ("uncertainty_method", "VARCHAR"),
                ("minimum_denominator", "BIGINT"),
                ("maximum_interval_width_pp", "DOUBLE"),
                ("minimum_material_effect_pp", "DOUBLE"),
                ("payload_json", "JSON"),
            ),
            rows=metric_definition_rows,
        ),
        _RelationSpec(
            layer="metrics",
            name="research_metric_observations",
            columns=(
                ("data_version", "VARCHAR"),
                ("analytics_run_id", "VARCHAR"),
                ("observation_id", "VARCHAR"),
                ("metric_id", "VARCHAR"),
                ("period_id", "VARCHAR"),
                ("period_grain", "VARCHAR"),
                ("period_start", "DATE"),
                ("period_end", "DATE"),
                ("period_status", "VARCHAR"),
                ("metric_value", "DOUBLE"),
                ("count", "BIGINT"),
                ("denominator", "BIGINT"),
                ("unknown_count", "BIGINT"),
                ("coverage", "DOUBLE"),
                ("known_only_value", "DOUBLE"),
                ("ci_low", "DOUBLE"),
                ("ci_high", "DOUBLE"),
                ("project_ids_json", "JSON"),
            ),
            rows=metric_observation_rows,
        ),
        _RelationSpec(
            layer="metrics",
            name="research_rolling_windows",
            columns=(
                ("data_version", "VARCHAR"),
                ("analytics_run_id", "VARCHAR"),
                ("rolling_window_id", "VARCHAR"),
                ("metric_id", "VARCHAR"),
                ("period_grain", "VARCHAR"),
                ("window_size", "INTEGER"),
                ("end_period_id", "VARCHAR"),
                ("count", "BIGINT"),
                ("denominator", "BIGINT"),
                ("metric_value", "DOUBLE"),
                ("unknown_count", "BIGINT"),
                ("coverage", "DOUBLE"),
                ("ci_low", "DOUBLE"),
                ("ci_high", "DOUBLE"),
                ("period_ids_json", "JSON"),
                ("project_ids_json", "JSON"),
            ),
            rows=rolling_window_rows,
        ),
        _RelationSpec(
            layer="metrics",
            name="research_comparisons",
            columns=(
                ("data_version", "VARCHAR"),
                ("analytics_run_id", "VARCHAR"),
                ("comparison_id", "VARCHAR"),
                ("metric_id", "VARCHAR"),
                ("recent_count", "BIGINT"),
                ("baseline_count", "BIGINT"),
                ("recent_denominator", "BIGINT"),
                ("baseline_denominator", "BIGINT"),
                ("recent_share", "DOUBLE"),
                ("baseline_share", "DOUBLE"),
                ("recent_coverage", "DOUBLE"),
                ("baseline_coverage", "DOUBLE"),
                ("share_change_pp", "DOUBLE"),
                ("difference_ci_low", "DOUBLE"),
                ("difference_ci_high", "DOUBLE"),
                ("p_value", "DOUBLE"),
                ("q_value", "DOUBLE"),
                ("precision_met", "BOOLEAN"),
                ("coverage_met", "BOOLEAN"),
                ("material_effect", "BOOLEAN"),
                ("comparable", "BOOLEAN"),
                ("payload_json", "JSON"),
            ),
            rows=comparison_rows,
        ),
        _RelationSpec(
            layer="metrics",
            name="research_trend_results",
            columns=(
                ("data_version", "VARCHAR"),
                ("analytics_run_id", "VARCHAR"),
                ("trend_id", "VARCHAR"),
                ("metric_id", "VARCHAR"),
                ("comparison_id", "VARCHAR"),
                ("period_grain", "VARCHAR"),
                ("direction", "VARCHAR"),
                ("coefficient", "DOUBLE"),
                ("standard_error", "DOUBLE"),
                ("p_value", "DOUBLE"),
                ("q_value", "DOUBLE"),
                ("robust_slope", "DOUBLE"),
                ("source_adjusted_direction", "VARCHAR"),
                ("developer_normalized_direction", "VARCHAR"),
                ("sensitivity_conflict", "BOOLEAN"),
                ("confounding_warning", "BOOLEAN"),
                ("evidence_grade", "VARCHAR"),
                ("payload_json", "JSON"),
            ),
            rows=trend_result_rows,
        ),
        _RelationSpec(
            layer="metrics",
            name="research_chart_datasets",
            columns=(
                ("data_version", "VARCHAR"),
                ("analytics_run_id", "VARCHAR"),
                ("dataset_id", "VARCHAR"),
                ("columns_json", "JSON"),
                ("rows_json", "JSON"),
                ("metric_ids_json", "JSON"),
            ),
            rows=chart_dataset_rows,
        ),
        _RelationSpec(
            layer="metrics",
            name="research_chart_specs",
            columns=(
                ("data_version", "VARCHAR"),
                ("analytics_run_id", "VARCHAR"),
                ("chart_id", "VARCHAR"),
                ("dataset_id", "VARCHAR"),
                ("family", "VARCHAR"),
                ("variant", "VARCHAR"),
                ("question", "VARCHAR"),
                ("renderer", "VARCHAR"),
                ("payload_json", "JSON"),
            ),
            rows=chart_spec_rows,
        ),
        _RelationSpec(
            layer="metrics",
            name="publications",
            columns=(
                ("data_version", "VARCHAR"),
                ("report_id", "VARCHAR"),
                ("report_type", "VARCHAR"),
                ("title", "VARCHAR"),
                ("period_start", "DATE"),
                ("period_end", "DATE"),
                ("project_count", "BIGINT"),
                ("claim_count", "BIGINT"),
                ("supported_claim_count", "BIGINT"),
                ("evidence_coverage", "DOUBLE"),
                ("summary", "VARCHAR"),
                ("selection_note", "VARCHAR"),
                ("limitations_json", "JSON"),
            ),
            rows=report_rows,
        ),
        _RelationSpec(
            layer="metrics",
            name="publication_projects",
            columns=(
                ("data_version", "VARCHAR"),
                ("report_id", "VARCHAR"),
                ("position", "INTEGER"),
                ("project_id", "VARCHAR"),
            ),
            rows=report_project_rows,
        ),
    ]


def _create_relation(
    connection: duckdb.DuckDBPyConnection,
    spec: _RelationSpec,
    parquet_path: Path,
) -> int:
    if not _RELATION_NAME.fullmatch(spec.name):
        raise ValueError(f"unsafe analytical relation name: {spec.name}")
    column_sql = ", ".join(f"{name} {column_type}" for name, column_type in spec.columns)
    connection.execute(f"CREATE TABLE {spec.name} ({column_sql})")
    if spec.rows:
        placeholders = ", ".join("?" for _ in spec.columns)
        connection.executemany(
            f"INSERT INTO {spec.name} VALUES ({placeholders})",
            spec.rows,
        )
    parquet_path.parent.mkdir(parents=True, exist_ok=True)
    escaped_path = parquet_path.as_posix().replace("'", "''")
    connection.execute(
        f"COPY {spec.name} TO '{escaped_path}' "
        "(FORMAT PARQUET, COMPRESSION ZSTD, ROW_GROUP_SIZE 100000)"
    )
    return connection.execute(f"SELECT count(*) FROM {spec.name}").fetchone()[0]


def _reconcile(
    *,
    connection: duckdb.DuckDBPyConnection,
    overview: OverviewPayload,
    analytics: AnalyticsPayload,
    reports: ReportsPayload,
    analysis_health: AnalysisHealthPayload,
) -> list[AnalyticalReconciliation]:
    evidence_coverage = _metric(
        analysis_health.metrics,
        "claim_evidence_coverage",
    )
    evidence_items = _metric(analysis_health.metrics, "evidence_items")
    expected_and_queries = (
        (
            "project_count",
            _metric(overview.metrics, "projects_total").numerator,
            "SELECT count(*) FROM canonical_projects",
        ),
        (
            "developer_count",
            _metric(overview.metrics, "developers_total").numerator,
            "SELECT count(*) FROM canonical_developers",
        ),
        (
            "approved_analysis_count",
            _metric(analysis_health.metrics, "published_analyses").numerator,
            "SELECT count(*) FROM enriched_project_analyses WHERE analysis_status = 'approved'",
        ),
        (
            "claim_count",
            evidence_coverage.denominator or 0,
            "SELECT count(*) FROM enriched_claims "
            "WHERE project_id IN (SELECT project_id FROM enriched_project_analyses "
            "WHERE analysis_status = 'approved')",
        ),
        (
            "supported_claim_count",
            evidence_coverage.numerator or 0,
            "SELECT count(*) FROM enriched_claims "
            "WHERE is_supported AND project_id IN "
            "(SELECT project_id FROM enriched_project_analyses "
            "WHERE analysis_status = 'approved')",
        ),
        (
            "evidence_count",
            evidence_items.numerator or 0,
            "SELECT count(*) FROM enriched_evidence "
            "WHERE project_id IN (SELECT project_id FROM enriched_project_analyses "
            "WHERE analysis_status = 'approved')",
        ),
        (
            "matrix_cell_count",
            sum(len(matrix.cells) for matrix in analytics.matrices),
            "SELECT count(*) FROM matrix_cells",
        ),
        (
            "eligible_matrix_cell_count",
            sum(matrix.eligible_cell_count for matrix in analytics.matrices),
            "SELECT count(*) FROM matrix_cells WHERE eligible_for_insight",
        ),
        (
            "trend_window_count",
            len(analytics.trend_windows),
            "SELECT count(*) FROM trend_window_coverage",
        ),
        (
            "research_period_population_count",
            len(analytics.research.period_populations),
            "SELECT count(*) FROM research_period_populations",
        ),
        (
            "research_metric_definition_count",
            len(analytics.research.metric_definitions),
            "SELECT count(*) FROM research_metric_definitions",
        ),
        (
            "research_metric_observation_count",
            len(analytics.research.observations),
            "SELECT count(*) FROM research_metric_observations",
        ),
        (
            "research_chart_spec_count",
            len(analytics.research.chart_specs),
            "SELECT count(*) FROM research_chart_specs",
        ),
        (
            "publication_count",
            len(reports.reports),
            "SELECT count(*) FROM publications",
        ),
        (
            "publication_project_count",
            sum(report.project_count for report in reports.reports),
            "SELECT count(*) FROM publication_projects",
        ),
    )
    reconciliations = [
        AnalyticalReconciliation(
            check_id=check_id,
            expected=expected,
            actual=connection.execute(query).fetchone()[0],
            passed=False,
        )
        for check_id, expected, query in expected_and_queries
    ]
    for reconciliation in reconciliations:
        reconciliation.passed = (
            abs(float(reconciliation.expected) - float(reconciliation.actual)) <= 1e-12
        )
    failures = [reconciliation for reconciliation in reconciliations if not reconciliation.passed]
    if failures:
        details = ", ".join(
            f"{failure.check_id}: expected {failure.expected}, got {failure.actual}"
            for failure in failures
        )
        raise ValueError(f"analytical snapshot reconciliation failed: {details}")
    return reconciliations


def _validate_snapshot(
    version_directory: Path,
    manifest: AnalyticalSnapshotManifest,
) -> None:
    catalog_path = version_directory / manifest.catalog.path
    if not catalog_path.is_file():
        raise FileNotFoundError(f"analytical catalog is missing: {catalog_path}")
    if catalog_path.stat().st_size != manifest.catalog.byte_count:
        raise ValueError(f"analytical catalog size mismatch: {catalog_path}")
    if _file_sha256(catalog_path) != manifest.catalog.sha256:
        raise ValueError(f"analytical catalog checksum mismatch: {catalog_path}")
    with duckdb.connect(catalog_path.as_posix(), read_only=True) as connection:
        for relation in manifest.relations:
            parquet_path = version_directory / relation.parquet_path
            if not parquet_path.is_file():
                raise FileNotFoundError(f"analytical parquet is missing: {parquet_path}")
            if parquet_path.stat().st_size != relation.byte_count:
                raise ValueError(f"analytical parquet size mismatch: {parquet_path}")
            if _file_sha256(parquet_path) != relation.sha256:
                raise ValueError(f"analytical parquet checksum mismatch: {parquet_path}")
            if not _RELATION_NAME.fullmatch(relation.relation_name):
                raise ValueError(f"unsafe analytical relation name: {relation.relation_name}")
            row_count = connection.execute(
                f"SELECT count(*) FROM {relation.relation_name}"
            ).fetchone()[0]
            if row_count != relation.row_count:
                raise ValueError(
                    f"analytical relation row count mismatch: {relation.relation_name}"
                )
    if any(not reconciliation.passed for reconciliation in manifest.reconciliations):
        raise ValueError("analytical manifest contains a failed reconciliation")


def validate_analytical_snapshot(manifest_path: Path) -> AnalyticalSnapshotManifest:
    manifest = AnalyticalSnapshotManifest.model_validate_json(
        manifest_path.read_text(encoding="utf-8")
    )
    _validate_snapshot(manifest_path.parent, manifest)
    return manifest


def _write_current_snapshot(
    *,
    output_root: Path,
    data_version: str,
) -> None:
    current = CurrentAnalyticalSnapshot(
        data_version=data_version,
        manifest_path=f"{data_version}/manifest.json",
    )
    _write_json(
        output_root / "current.json",
        current.model_dump(mode="json"),
    )


def _prune_obsolete_snapshots(*, output_root: Path, current_data_version: str) -> None:
    for candidate in output_root.iterdir():
        if candidate.name == current_data_version:
            continue
        if candidate.is_dir() and (
            candidate.name.startswith("data-")
            or (candidate.name.startswith(".data-") and candidate.name.endswith(".tmp"))
        ):
            shutil.rmtree(candidate)


def build_analytical_snapshot(
    *,
    serving_manifest_path: Path,
    output_root: Path,
) -> Path:
    """Persist one verified serving version as queryable DuckDB and Parquet layers."""
    serving_manifest = validate_serving_bundle(serving_manifest_path)
    serving_directory = serving_manifest_path.parent
    dataset = _load_payload(serving_directory / "canonical.json", CanonicalDataset)
    overview = _load_payload(serving_directory / "overview.json", OverviewPayload)
    analytics = _load_payload(serving_directory / "analytics.json", AnalyticsPayload)
    reports = _load_payload(serving_directory / "reports.json", ReportsPayload)
    analysis_health = _load_payload(
        serving_directory / "analysis-health.json",
        AnalysisHealthPayload,
    )
    data_health = _load_payload(
        serving_directory / "data-health.json",
        DataHealthPayload,
    )
    if dataset.data_version != serving_manifest.data_version:
        raise ValueError("canonical dataset version does not match the serving manifest")
    _assert_payload_versions(
        serving_manifest.data_version,
        overview,
        analytics,
        reports,
        analysis_health,
        data_health,
    )

    output_root.mkdir(parents=True, exist_ok=True)
    version_directory = output_root / serving_manifest.data_version
    manifest_path = version_directory / "manifest.json"
    if manifest_path.is_file():
        manifest = AnalyticalSnapshotManifest.model_validate_json(
            manifest_path.read_text(encoding="utf-8")
        )
        _validate_snapshot(version_directory, manifest)
        _write_current_snapshot(
            output_root=output_root,
            data_version=serving_manifest.data_version,
        )
        _prune_obsolete_snapshots(
            output_root=output_root,
            current_data_version=serving_manifest.data_version,
        )
        return manifest_path
    if version_directory.exists():
        raise FileExistsError(
            f"analytical version exists without a valid manifest: {version_directory}"
        )

    temporary_directory = output_root / f".{serving_manifest.data_version}.tmp"
    if temporary_directory.exists():
        shutil.rmtree(temporary_directory)
    temporary_directory.mkdir(parents=True, exist_ok=False)
    catalog_path = temporary_directory / "catalog.duckdb"
    relation_specs = [
        *_canonical_relations(dataset),
        *_enriched_relations(dataset),
        *_metrics_relations(
            dataset=dataset,
            overview=overview,
            analytics=analytics,
            reports=reports,
            analysis_health=analysis_health,
            data_health=data_health,
        ),
    ]
    try:
        relations: list[AnalyticalRelation] = []
        with duckdb.connect(catalog_path.as_posix()) as connection:
            connection.execute("PRAGMA threads=1")
            for spec in relation_specs:
                parquet_path = temporary_directory / spec.layer / f"{spec.name}.parquet"
                row_count = _create_relation(connection, spec, parquet_path)
                relations.append(
                    AnalyticalRelation(
                        layer=spec.layer,
                        relation_name=spec.name,
                        parquet_path=parquet_path.relative_to(temporary_directory).as_posix(),
                        row_count=row_count,
                        sha256=_file_sha256(parquet_path),
                        byte_count=parquet_path.stat().st_size,
                    )
                )
            reconciliations = _reconcile(
                connection=connection,
                overview=overview,
                analytics=analytics,
                reports=reports,
                analysis_health=analysis_health,
            )
            connection.execute("CHECKPOINT")
        manifest = AnalyticalSnapshotManifest(
            data_version=serving_manifest.data_version,
            generated_at=datetime.now(timezone.utc),
            duckdb_version=duckdb.__version__,
            catalog=AnalyticalCatalogFile(
                path="catalog.duckdb",
                sha256=_file_sha256(catalog_path),
                byte_count=catalog_path.stat().st_size,
            ),
            relations=relations,
            reconciliations=reconciliations,
        )
        _write_json(
            temporary_directory / "manifest.json",
            manifest.model_dump(mode="json"),
        )
        temporary_directory.replace(version_directory)
    except Exception:
        shutil.rmtree(temporary_directory, ignore_errors=True)
        raise

    _validate_snapshot(version_directory, manifest)
    _write_current_snapshot(
        output_root=output_root,
        data_version=serving_manifest.data_version,
    )
    _prune_obsolete_snapshots(
        output_root=output_root,
        current_data_version=serving_manifest.data_version,
    )
    return manifest_path

import copy
import json
from datetime import date, timedelta
from pathlib import Path

import pytest
from cid_insights.analytics import build_analytics_payload
from cid_insights.contracts.analysis import ProjectAnalysis
from cid_insights.contracts.review import TrendGuardrails
from cid_insights.contracts.serving import CanonicalDataset, CanonicalProject
from cid_insights.contracts.source import SourceRecord

ANALYSIS_FIXTURE = Path("tests/fixtures/analysis-bundle/project-analysis.json")
GUARDRAILS = TrendGuardrails(
    minimum_projects_per_cell=5,
    minimum_periods_for_line_chart=8,
    default_recent_window_days=90,
    default_comparison_window_days=90,
)


def _analysis(
    *,
    project_id: str,
    index: int,
    domain: str,
    ai_role: str,
    human_need: str = "productivity_and_efficiency",
    technical_domain: str = "application_software",
    technical_layer: str = "application",
) -> ProjectAnalysis:
    payload = copy.deepcopy(json.loads(ANALYSIS_FIXTURE.read_text(encoding="utf-8")))
    payload["analysis_id"] = f"analysis-{project_id}-{index}"
    payload["project_id"] = project_id
    payload["identity"]["project_name"] = f"Project {index}"
    payload["identity"]["developer_name"] = f"Developer {index}"
    payload["taxonomy"].update(
        {
            "primary_domain": domain,
            "secondary_domains": [],
            "primary_jtbd": "code_search",
            "capability_tags": ["search", "filtering"],
            "user_tags": ["developers"],
            "human_need_tags": [human_need],
            "technical_domain_tags": [technical_domain],
            "technical_layer_tags": [technical_layer],
            "technology_tags": ["python"],
            "taxonomy_suggestions": [],
        }
    )
    payload["product_model"].update(
        {
            "product_forms": ["web"],
            "ai_role": ai_role,
            "delivery_mode": ["cloud"],
        }
    )
    return ProjectAnalysis.model_validate(payload)


def _project(
    *,
    index: int,
    collected_on: date,
    domain: str,
    ai_role: str,
    human_need: str = "productivity_and_efficiency",
    technical_domain: str = "application_software",
    technical_layer: str = "application",
) -> CanonicalProject:
    suffix = f"{index:016x}"
    project_id = f"project-{suffix}"
    source_record = SourceRecord(
        source_record_id=f"record-{suffix}",
        source_snapshot_id="source-aaaaaaaaaaaaaaaa",
        source_revision="a" * 40,
        source_id="consumer",
        source_path="README.md",
        source_board="general",
        archived_source=False,
        line_start=index + 1,
        line_end=index + 1,
        collected_on=collected_on,
        developer_id=f"developer-{suffix}",
        developer_name=f"Developer {index}",
        developer_links=[],
        project_id=project_id,
        project_name=f"Project {index}",
        project_url=f"https://example.com/{index}",
        canonical_project_url=f"https://example.com/{index}",
        project_status="active",
        project_description=f"Project {index}",
        more_information_urls=[],
        raw_markdown=f"* Project {index}",
    )
    return CanonicalProject(
        project_id=project_id,
        project_name=f"Project {index}",
        developer_id=f"developer-{suffix}",
        developer_name=f"Developer {index}",
        primary_url=f"https://example.com/{index}",
        canonical_url=f"https://example.com/{index}",
        status="active",
        first_collected_on=collected_on,
        last_collected_on=collected_on,
        source_boards=["general"],
        source_records=[source_record],
        analysis_status="approved",
        latest_analysis=_analysis(
            project_id=project_id,
            index=index,
            domain=domain,
            ai_role=ai_role,
            human_need=human_need,
            technical_domain=technical_domain,
            technical_layer=technical_layer,
        ),
    )


def _dataset(projects: list[CanonicalProject]) -> CanonicalDataset:
    return CanonicalDataset(
        data_version="data-analytics-test",
        source_snapshot_id="source-aaaaaaaaaaaaaaaa",
        source_revision="a" * 40,
        taxonomy_version="2026.1",
        quality_policy_version="1.0",
        source_snapshot_generated_at="2026-04-19T23:55:00Z",
        generated_at="2026-04-20T00:00:00Z",
        projects=projects,
    )


def test_analytics_builds_explainable_matrices_rules_similarity_and_change() -> None:
    previous_projects = [
        _project(
            index=index,
            collected_on=date(2026, 1, 10 + index),
            domain="ai_tools" if index < 2 else "developer_tools",
            ai_role="core" if index < 2 else "none",
        )
        for index in range(10)
    ]
    recent_projects = [
        _project(
            index=10 + index,
            collected_on=date(2026, 4, 10 + index),
            domain="ai_tools" if index < 8 else "developer_tools",
            ai_role="core" if index < 8 else "none",
        )
        for index in range(10)
    ]

    analytics = build_analytics_payload(
        dataset=_dataset([*previous_projects, *recent_projects]),
        guardrails=GUARDRAILS,
        limitations=["test limitation"],
    )

    user_task_matrix = next(
        matrix for matrix in analytics.matrices if matrix.matrix_id == "target_user__primary_jtbd"
    )
    user_task_cell = next(
        cell
        for cell in user_task_matrix.cells
        if cell.x_value == "developers" and cell.y_value == "code_search"
    )
    assert user_task_cell.count == 20
    assert user_task_cell.share_of_x == 1
    assert user_task_cell.eligible_for_insight
    assert any(
        rule.antecedent_value == "developers"
        and rule.consequent_value == "code_search"
        and rule.support_count == 20
        and rule.confidence == 1
        for rule in analytics.association_rules
    )
    business_technology_matrix = next(
        matrix
        for matrix in analytics.matrices
        if matrix.matrix_id == "human_need__technical_domain"
    )
    business_technology_cell = next(
        cell
        for cell in business_technology_matrix.cells
        if cell.x_value == "productivity_and_efficiency" and cell.y_value == "application_software"
    )
    assert business_technology_cell.count == 20
    assert business_technology_cell.eligible_for_insight
    technical_scope_matrix = next(
        matrix
        for matrix in analytics.matrices
        if matrix.matrix_id == "technical_domain__technical_layer"
    )
    assert any(
        cell.x_value == "application_software"
        and cell.y_value == "application"
        and cell.count == 20
        for cell in technical_scope_matrix.cells
    )
    assert analytics.similar_projects
    assert [window.window for window in analytics.trend_windows] == [
        "recent",
        "comparison",
    ]
    assert all(window.analysis_coverage == 1 for window in analytics.trend_windows)
    assert all(window.eligible_for_comparison for window in analytics.trend_windows)
    assert all(similarity.shared_signals for similarity in analytics.similar_projects)
    assert (
        max(
            sum(
                similarity.project_id == project.project_id
                for similarity in analytics.similar_projects
            )
            for project in previous_projects
        )
        <= 5
    )

    domain_candidate = next(
        candidate
        for candidate in analytics.insight_candidates
        if candidate.dimension == "primary_domain" and candidate.value == "ai_tools"
    )
    assert domain_candidate.metrics.recent_count == 8
    assert domain_candidate.metrics.previous_count == 2
    assert domain_candidate.metrics.recent_share == 0.8
    assert domain_candidate.metrics.previous_share == 0.2
    assert domain_candidate.metrics.share_change == pytest.approx(0.6)
    assert domain_candidate.strength == "weak"
    assert "收录日期" in domain_candidate.limitations[0]
    assert "近期覆盖 10/10（100.0%）" in domain_candidate.limitations[1]
    assert "对照期覆盖 10/10（100.0%）" in domain_candidate.limitations[1]
    assert "研究样本选择" in domain_candidate.limitations[1]
    assert analytics.schema_version == "2.0"
    assert analytics.research.schema_version == "2.0"
    assert analytics.research.run.analytics_run_id.startswith("analytics-")
    assert analytics.research.temporal_semantics.reporting_timezone == "Asia/Shanghai"
    assert analytics.research.metric_definitions
    assert analytics.research.chart_specs
    assert analytics.research.run.metric_registry_version == "2026.2"
    assert analytics.research.run.statistical_method_version == "2.1"
    definition = analytics.research.metric_definitions[0]
    assert definition.numerator_definition.taxonomy_dimension == definition.dimension
    assert definition.numerator_definition.taxonomy_value == definition.dimension_value
    assert definition.denominator_definition.policy == "all_eligible_projects"
    assert definition.minimum_precision.minimum_denominator == 10
    assert any(
        item.period.grain == "iso_week" and item.total_project_count == 0
        for item in analytics.research.period_populations
    )
    snapshot_population = next(
        item for item in analytics.research.period_populations if item.period.grain == "snapshot"
    )
    assert snapshot_population.total_project_count == 20
    assert snapshot_population.analyzed_project_count == 20
    assert snapshot_population.developer_count == 20
    assert snapshot_population.source_board_project_counts == {"general": 20}
    assert any(spec.variant == "source_activity" for spec in analytics.research.chart_specs)
    assert {item.window_size for item in analytics.research.rolling_windows} >= {3, 4, 8, 12}
    assert all(
        item.period_ids[-1] == item.end_period_id for item in analytics.research.rolling_windows
    )
    datasets_by_id = {item.dataset_id: item for item in analytics.research.chart_datasets}
    assert all(
        not spec.drilldown or "project_ids" in datasets_by_id[spec.dataset_id].columns
        for spec in analytics.research.chart_specs
    )
    assert all(
        spec.provenance.analytics_run_id == analytics.research.run.analytics_run_id
        for spec in analytics.research.chart_specs
    )
    assert all(
        observation.denominator > 0
        for observation in analytics.research.observations
        if observation.period.grain != "snapshot"
    )
    assert all(
        observation.unknown_count <= observation.denominator
        for observation in analytics.research.observations
    )


def test_analytics_suppresses_small_samples_instead_of_emitting_insights() -> None:
    projects = [
        _project(
            index=index,
            collected_on=date(2026, 4, 10 + index),
            domain="ai_tools",
            ai_role="core",
        )
        for index in range(4)
    ]

    analytics = build_analytics_payload(
        dataset=_dataset(projects),
        guardrails=GUARDRAILS,
        limitations=["test limitation"],
    )

    assert analytics.insight_candidates == []
    assert analytics.association_rules == []
    assert all(matrix.eligible_cell_count == 0 for matrix in analytics.matrices)
    assert all(
        not matrix.cells or matrix.suppressed_cell_count > 0 for matrix in analytics.matrices
    )
    assert not all(window.eligible_for_comparison for window in analytics.trend_windows)


def test_analytics_requires_period_coverage_before_emitting_change_candidates() -> None:
    analyzed_projects = [
        _project(
            index=index,
            collected_on=(date(2026, 1, 10 + index) if index < 10 else date(2026, 4, index)),
            domain="ai_tools",
            ai_role="core",
        )
        for index in range(20)
    ]
    unanalyzed_projects = [
        _project(
            index=100 + index,
            collected_on=(date(2026, 1, 10 + index) if index < 10 else date(2026, 4, index)),
            domain="developer_tools",
            ai_role="none",
        ).model_copy(update={"analysis_status": "not_analyzed", "latest_analysis": None})
        for index in range(20)
    ]
    stricter_guardrails = GUARDRAILS.model_copy(
        update={"minimum_analysis_coverage_per_period": 0.6}
    )

    analytics = build_analytics_payload(
        dataset=_dataset([*analyzed_projects, *unanalyzed_projects]),
        guardrails=stricter_guardrails,
        limitations=["test limitation"],
    )

    assert analytics.insight_candidates == []
    assert {window.analysis_coverage for window in analytics.trend_windows} == {0.5}
    assert all(window.minimum_project_count_met for window in analytics.trend_windows)
    assert all(
        not window.minimum_analysis_coverage_met and not window.eligible_for_comparison
        for window in analytics.trend_windows
    )


def test_analytics_requires_balanced_time_segments_before_emitting_change_candidates() -> None:
    projects: list[CanonicalProject] = []
    index = 0
    for window_start in (date(2025, 12, 2), date(2026, 3, 2)):
        for offset in (0, 31, 61, 80):
            for _ in range(5):
                project = _project(
                    index=index,
                    collected_on=window_start + timedelta(days=offset),
                    domain="ai_tools",
                    ai_role="core",
                )
                if offset < 61:
                    project = project.model_copy(
                        update={"analysis_status": "not_analyzed", "latest_analysis": None}
                    )
                projects.append(project)
                index += 1

    analytics = build_analytics_payload(
        dataset=_dataset(projects),
        guardrails=GUARDRAILS,
        limitations=["test limitation"],
    )

    assert analytics.insight_candidates == []
    assert all(window.minimum_project_count_met for window in analytics.trend_windows)
    assert all(window.minimum_analysis_coverage_met for window in analytics.trend_windows)
    assert all(not window.temporal_balance_met for window in analytics.trend_windows)
    assert all(not window.eligible_for_comparison for window in analytics.trend_windows)
    assert any(
        not segment.minimum_analysis_coverage_met
        for window in analytics.trend_windows
        for segment in window.segments
    )

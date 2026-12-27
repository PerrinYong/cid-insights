from __future__ import annotations

import hashlib
import json
import re
import shutil
import statistics
import tempfile
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from cid_insights.analysis_catalog import load_latest_eligible_analysis_bundles
from cid_insights.analysis_jobs import analysis_input_fingerprint, source_record_input
from cid_insights.analytics import build_analytics_payload
from cid_insights.contracts.analysis import AgentRun, AnalysisBundle
from cid_insights.contracts.identity import IdentityReviewReport
from cid_insights.contracts.link_health import LinkHealthSnapshot, ProjectLinkHealth
from cid_insights.contracts.macro import MacroAgentRun, MacroEvidenceMap, MacroInsightReport
from cid_insights.contracts.metrics import SimilarProject
from cid_insights.contracts.research import ResearchAttemptOutcome
from cid_insights.contracts.review import QualityPolicy
from cid_insights.contracts.serving import (
    AnalysisHealthMetric,
    AnalysisHealthPayload,
    AnalysisReviewAudit,
    AnalysisRunRecord,
    CanonicalDataset,
    CanonicalProject,
    CountMetric,
    CurrentServingVersion,
    DataHealthPayload,
    Distribution,
    DistributionItem,
    LinkHealthEventSummary,
    MonthlyCollectionPoint,
    OverviewPayload,
    PresentationCoverageEntry,
    PresentationCoverageManifest,
    PresentationCoverageSummary,
    PresentationPayload,
    PrimaryLinkHealth,
    ProjectDetailPayload,
    ProjectDetailSimilarity,
    ProjectIndexPayload,
    ProjectLinkHealthSummary,
    ProjectListItem,
    ProjectObservationReport,
    ReportsPayload,
    ReviewStatus,
    ServingFile,
    ServingManifest,
    ServingMeta,
    ServingVersionSnapshot,
    UnstructuredSourceEntry,
    UsageStatus,
    VersionHistoryPayload,
)
from cid_insights.contracts.source import ParsedSourceSnapshot, SourceRecord
from cid_insights.current_snapshot import promote_current_snapshot, reuse_current_snapshot
from cid_insights.identity_review import (
    identity_review_fingerprint,
    identity_review_matches_source,
)
from cid_insights.link_health import link_health_snapshot_matches_source
from cid_insights.macro_insights import current_macro_directories
from cid_insights.source_records import representative_source_record

# Bump whenever deterministic serving payload semantics or presentation metadata change.
SERVING_GENERATOR_VERSION = "5.0"
FRONTEND_DATA_VERSION_PATTERN = re.compile(r"data-[0-9a-f]{20}")
BROWSER_PROJECTION_VERSION = "3.6"
BROWSER_PROJECT_PAGE_SIZE = 40
BROWSER_DRILLDOWN_SHARD_SIZE = 50
BROWSER_RESULT_PAGE_TARGET_BYTES = 420_000
BROWSER_MAX_DOCUMENT_BYTES = 500_000
BROWSER_INITIAL_DOCUMENT_MAX_BYTES = 500_000
BROWSER_FORBIDDEN_DOCUMENTS = frozenset(
    {
        "analytics.json",
        "canonical.json",
        "projects.json",
    }
)
BROWSER_FORBIDDEN_PATH_PARTS = frozenset({"observations", "association-rules"})
BROWSER_FORBIDDEN_NONEMPTY_KEYS = frozenset({"observations", "association_rules"})
UNSTRUCTURED_SOURCE_ISSUE_CODES = frozenset(
    {
        "invalid_project_entry",
        "missing_project_url",
        "project_missing_context",
    }
)
MAX_PUBLIC_UNSTRUCTURED_SOURCE_ENTRIES = 50
MAX_PUBLIC_SOURCE_ISSUE_MESSAGE_LENGTH = 1000
MAX_PUBLIC_SOURCE_MARKDOWN_LENGTH = 4000


def _json_bytes(value: dict) -> bytes:
    return (
        json.dumps(
            value,
            ensure_ascii=False,
            indent=2,
            sort_keys=True,
        )
        + "\n"
    ).encode()


def _write_json(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(_json_bytes(value))


def _write_compact_json(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(value, ensure_ascii=False, separators=(",", ":"), sort_keys=True) + "\n",
        encoding="utf-8",
    )


def _contains_forbidden_browser_material(value: object) -> bool:
    pending = [value]
    while pending:
        current = pending.pop()
        if isinstance(current, dict):
            if any(current.get(key) for key in BROWSER_FORBIDDEN_NONEMPTY_KEYS):
                return True
            pending.extend(current.values())
        elif isinstance(current, list):
            pending.extend(current)
    return False


def _data_version(
    *,
    parsed_snapshot: ParsedSourceSnapshot,
    taxonomy_version: str,
    quality_policy: QualityPolicy,
    analyses: dict[str, AnalysisBundle],
    link_health_snapshot: LinkHealthSnapshot | None,
    identity_review: IdentityReviewReport | None,
) -> str:
    source_records_fingerprint = hashlib.sha256(
        json.dumps(
            [
                record.model_dump(mode="json")
                for record in sorted(
                    parsed_snapshot.records,
                    key=lambda record: record.source_record_id,
                )
            ],
            ensure_ascii=False,
            sort_keys=True,
        ).encode()
    ).hexdigest()
    analysis_fingerprints = [
        hashlib.sha256(
            json.dumps(
                {
                    "analysis": bundle.analysis.model_dump(mode="json"),
                    "evidence": bundle.evidence.model_dump(mode="json"),
                    "agent_run": bundle.run.model_dump(mode="json"),
                    "source_snapshots": (
                        bundle.source_snapshots.model_dump(mode="json")
                        if bundle.source_snapshots is not None
                        else None
                    ),
                    "research_attempts": (
                        bundle.research_attempts.model_dump(mode="json")
                        if bundle.research_attempts is not None
                        else None
                    ),
                    "review_resolution": (
                        bundle.review_resolution.model_dump(mode="json")
                        if bundle.review_resolution is not None
                        else None
                    ),
                },
                ensure_ascii=False,
                sort_keys=True,
            ).encode()
        ).hexdigest()
        for bundle in analyses.values()
    ]
    identity = "\n".join(
        [
            SERVING_GENERATOR_VERSION,
            parsed_snapshot.source_revision,
            source_records_fingerprint,
            taxonomy_version,
            json.dumps(
                quality_policy.model_dump(mode="json"),
                sort_keys=True,
            ),
            link_health_snapshot.snapshot_id if link_health_snapshot else "no-link-health",
            identity_review_fingerprint(identity_review),
            *sorted(analysis_fingerprints),
        ]
    )
    return f"data-{hashlib.sha256(identity.encode()).hexdigest()[:20]}"


def build_canonical_dataset(
    *,
    parsed_snapshot: ParsedSourceSnapshot,
    analysis_root: Path,
    taxonomy_version: str,
    quality_policy: QualityPolicy,
    link_health_snapshot: LinkHealthSnapshot | None = None,
    identity_review: IdentityReviewReport | None = None,
) -> CanonicalDataset:
    analyses = load_latest_eligible_analysis_bundles(analysis_root, quality_policy)
    link_health_by_project = (
        {record.project_id: record for record in link_health_snapshot.records}
        if link_health_snapshot is not None
        else {}
    )
    grouped_records: dict[str, list[SourceRecord]] = {}
    for record in parsed_snapshot.records:
        grouped_records.setdefault(record.project_id, []).append(record)

    projects: list[CanonicalProject] = []
    for project_id, project_records in sorted(grouped_records.items()):
        representative = representative_source_record(project_records)
        collected_dates = [record.collected_on for record in project_records if record.collected_on]
        analysis_bundle = analyses.get(project_id)
        analysis_status = "not_analyzed"
        if analysis_bundle is not None:
            current_fingerprint = analysis_input_fingerprint(source_record_input(representative))
            analysis_status = (
                "approved"
                if analysis_bundle.run.source_fingerprint == current_fingerprint
                else "stale"
            )
        projects.append(
            CanonicalProject(
                project_id=project_id,
                project_name=representative.project_name,
                developer_id=representative.developer_id,
                developer_name=representative.developer_name,
                primary_url=representative.project_url,
                canonical_url=representative.canonical_project_url,
                status=representative.project_status,
                primary_link_health=_primary_link_health(link_health_by_project.get(project_id)),
                first_collected_on=min(collected_dates) if collected_dates else None,
                last_collected_on=max(collected_dates) if collected_dates else None,
                source_boards=sorted({record.source_board for record in project_records}),
                source_records=sorted(
                    project_records,
                    key=lambda record: (
                        record.source_path,
                        record.line_start,
                    ),
                ),
                analysis_status=analysis_status,
                latest_analysis=(analysis_bundle.analysis if analysis_bundle is not None else None),
                evidence=(analysis_bundle.evidence if analysis_bundle is not None else None),
                analysis_run=(analysis_bundle.run if analysis_bundle is not None else None),
                review_audit=(
                    AnalysisReviewAudit(
                        resolution=analysis_bundle.review_resolution.resolution,
                        initial_disposition=(
                            analysis_bundle.review_resolution.initial_disposition.value
                        ),
                        resolved_at=analysis_bundle.review_resolution.resolved_at,
                        content_changed=analysis_bundle.review_resolution.content_changed,
                    )
                    if analysis_bundle is not None and analysis_bundle.review_resolution is not None
                    else None
                ),
            )
        )

    return CanonicalDataset(
        data_version=_data_version(
            parsed_snapshot=parsed_snapshot,
            taxonomy_version=taxonomy_version,
            quality_policy=quality_policy,
            analyses=analyses,
            link_health_snapshot=link_health_snapshot,
            identity_review=identity_review,
        ),
        source_snapshot_id=parsed_snapshot.source_snapshot_id,
        source_revision=parsed_snapshot.source_revision,
        taxonomy_version=taxonomy_version,
        quality_policy_version=quality_policy.version,
        link_health_snapshot_id=(
            link_health_snapshot.snapshot_id if link_health_snapshot else None
        ),
        source_snapshot_generated_at=parsed_snapshot.parsed_at,
        generated_at=datetime.now(timezone.utc),
        projects=projects,
    )


def _project_list_item(project: CanonicalProject) -> ProjectListItem:
    analysis = project.latest_analysis
    representative_description = project.source_records[0].project_description
    return ProjectListItem(
        project_id=project.project_id,
        project_name=project.project_name,
        developer_name=project.developer_name,
        primary_url=project.primary_url,
        status=project.status,
        collected_on=project.last_collected_on,
        source_boards=project.source_boards,
        one_sentence=(
            analysis.editorial.one_sentence if analysis is not None else representative_description
        ),
        why_it_matters=analysis.editorial.why_it_matters if analysis is not None else None,
        analysis_status=project.analysis_status,
        primary_domain=analysis.taxonomy.primary_domain if analysis is not None else None,
        primary_jtbd=analysis.taxonomy.primary_jtbd if analysis is not None else None,
        user_tags=analysis.taxonomy.user_tags if analysis is not None else [],
        usage_contexts=(analysis.problem_model.usage_contexts if analysis is not None else []),
        product_forms=(analysis.product_model.product_forms if analysis is not None else []),
        ai_role=analysis.product_model.ai_role.value if analysis is not None else None,
        delivery_modes=analysis.product_model.delivery_mode if analysis is not None else [],
        human_need_tags=analysis.taxonomy.human_need_tags if analysis is not None else [],
        technical_domain_tags=(
            analysis.taxonomy.technical_domain_tags if analysis is not None else []
        ),
        technical_layer_tags=(
            analysis.taxonomy.technical_layer_tags if analysis is not None else []
        ),
        technology_tags=analysis.taxonomy.technology_tags if analysis is not None else [],
        pricing_models=(
            analysis.business_and_technology.pricing_model if analysis is not None else []
        ),
        monetization_status=(
            analysis.business_and_technology.commercial_model.monetization_status
            if analysis is not None
            and analysis.business_and_technology.commercial_model is not None
            else None
        ),
        open_source=(
            analysis.business_and_technology.open_source if analysis is not None else None
        ),
        evidence_coverage=(analysis.quality.evidence_coverage if analysis is not None else None),
        capability_tags=analysis.taxonomy.capability_tags if analysis is not None else [],
        key_takeaways=analysis.editorial.key_takeaways if analysis is not None else [],
        evidence_count=len(project.evidence.evidence) if project.evidence is not None else 0,
        inference_count=(
            sum(
                claim.kind.value in {"reasoned_inference", "editorial_interpretation"}
                for claim in analysis.claims
            )
            if analysis is not None
            else 0
        ),
        analysis_agent=project.analysis_run.agent if project.analysis_run is not None else None,
        analysis_model=project.analysis_run.model if project.analysis_run is not None else None,
        analysis_prompt_version=(
            project.analysis_run.prompt_version if project.analysis_run is not None else None
        ),
    )


def _primary_link_health(record: ProjectLinkHealth | None) -> PrimaryLinkHealth:
    if record is None:
        return PrimaryLinkHealth()
    if record.status == "healthy":
        status = "reachable"
    elif record.status == "restricted":
        status = "restricted"
    elif record.status == "unsafe":
        status = "unsafe"
    elif record.confirmed_unreachable:
        status = "confirmed_unreachable"
    else:
        status = "pending_recheck"
    return PrimaryLinkHealth(
        status=status,
        checked_at=record.checked_at,
        status_code=record.status_code,
    )


def _distribution(
    *,
    dimension: str,
    values: list[str],
) -> Distribution:
    counts = Counter(values)
    sample_size = sum(counts.values())
    return Distribution(
        dimension=dimension,
        sample_size=sample_size,
        items=[
            DistributionItem(
                value=value,
                label=value,
                count=count,
                share=count / sample_size if sample_size else 0,
            )
            for value, count in sorted(
                counts.items(),
                key=lambda item: (-item[1], item[0]),
            )
        ],
    )


def _monthly_collection(projects: list[CanonicalProject]) -> list[MonthlyCollectionPoint]:
    monthly_counts = Counter(
        project.first_collected_on.strftime("%Y-%m")
        for project in projects
        if project.first_collected_on
    )
    return [
        MonthlyCollectionPoint(month=month, count=count)
        for month, count in sorted(monthly_counts.items())
    ]


def _serving_meta(dataset: CanonicalDataset) -> ServingMeta:
    analyzed_count = sum(project.analysis_status == "approved" for project in dataset.projects)
    return ServingMeta(
        generated_at=dataset.generated_at,
        source_snapshot_generated_at=dataset.source_snapshot_generated_at,
        source_snapshot_id=dataset.source_snapshot_id,
        source_revision=dataset.source_revision,
        data_version=dataset.data_version,
        taxonomy_version=dataset.taxonomy_version,
        quality_policy_version=dataset.quality_policy_version,
        sample_size=len(dataset.projects),
        analyzed_sample_size=analyzed_count,
        limitations=[
            "收录日期表示项目进入上游列表的日期，不是项目发布日期。",
            (
                f"当前只有 {analyzed_count} 个项目具有通过自动质量审查的 Agent 分析；"
                "领域、用户与 AI 角色分布仅以这些项目为分母。"
            ),
            "公开资料不能证明项目收入、用户规模、商业成功或完整技术实现。",
        ],
    )


def _overview(dataset: CanonicalDataset) -> OverviewPayload:
    projects = dataset.projects
    meta = _serving_meta(dataset)
    project_items = [_project_list_item(project) for project in projects]
    dates = [
        project.first_collected_on for project in projects if project.first_collected_on is not None
    ]
    latest_date = max(dates) if dates else date.today()
    recent_cutoff = latest_date - timedelta(days=29)
    recent_count = sum(
        project.first_collected_on is not None and project.first_collected_on >= recent_cutoff
        for project in projects
    )
    active_count = sum(project.status.value == "active" for project in projects)
    analyzed_count = meta.analyzed_sample_size
    analyzed_projects = [
        project
        for project in projects
        if project.analysis_status == "approved" and project.latest_analysis is not None
    ]
    analyzed_claims = [
        claim for project in analyzed_projects for claim in project.latest_analysis.claims
    ]
    supported_claim_count = sum(bool(claim.evidence_ids) for claim in analyzed_claims)
    evidence_coverage = supported_claim_count / len(analyzed_claims) if analyzed_claims else 0

    return OverviewPayload(
        meta=meta,
        metrics=[
            CountMetric(
                metric_id="projects_total",
                label="项目总数",
                value=len(projects),
                numerator=len(projects),
                unit="count",
            ),
            CountMetric(
                metric_id="developers_total",
                label="开发者总数",
                value=len({project.developer_id for project in projects}),
                numerator=len({project.developer_id for project in projects}),
                unit="count",
            ),
            CountMetric(
                metric_id="recent_30_days",
                label="最近 30 天收录",
                value=recent_count,
                numerator=recent_count,
                unit="count",
            ),
            CountMetric(
                metric_id="active_projects",
                label="活跃项目",
                value=active_count,
                numerator=active_count,
                denominator=len(projects),
                unit="count",
            ),
            CountMetric(
                metric_id="analysis_coverage",
                label="分析覆盖率",
                value=analyzed_count / len(projects) if projects else 0,
                numerator=analyzed_count,
                denominator=len(projects),
                unit="ratio",
            ),
            CountMetric(
                metric_id="evidence_coverage",
                label="声明证据覆盖率",
                value=evidence_coverage,
                numerator=supported_claim_count,
                denominator=len(analyzed_claims),
                unit="ratio",
            ),
        ],
        latest_projects=sorted(
            project_items,
            key=lambda project: (
                project.collected_on or date.min,
                project.project_id,
            ),
            reverse=True,
        )[:12],
        highlighted_analyses=sorted(
            [_project_list_item(project) for project in analyzed_projects],
            key=lambda project: (
                project.collected_on or date.min,
                project.project_id,
            ),
            reverse=True,
        )[:6],
        distributions=[
            _distribution(
                dimension="source_board",
                values=[
                    source_board for project in projects for source_board in project.source_boards
                ],
            ),
            _distribution(
                dimension="status",
                values=[project.status.value for project in projects],
            ),
            _distribution(
                dimension="primary_domain",
                values=[
                    project.latest_analysis.taxonomy.primary_domain for project in analyzed_projects
                ],
            ),
            _distribution(
                dimension="ai_role",
                values=[
                    project.latest_analysis.product_model.ai_role.value
                    for project in analyzed_projects
                ],
            ),
        ],
        monthly_collection=_monthly_collection(projects),
    )


def _reports(
    dataset: CanonicalDataset,
    quality_policy: QualityPolicy,
) -> ReportsPayload:
    meta = _serving_meta(dataset)
    guardrails = quality_policy.publication_guardrails
    analyzed_projects = sorted(
        (
            project
            for project in dataset.projects
            if project.analysis_status == "approved" and project.latest_analysis is not None
        ),
        key=lambda project: (
            project.last_collected_on or date.min,
            project.project_id,
        ),
        reverse=True,
    )
    if len(analyzed_projects) < guardrails.minimum_projects_per_digest:
        return ReportsPayload(
            meta=meta,
            minimum_projects_per_report=guardrails.minimum_projects_per_digest,
            reports=[],
        )

    selected_projects = analyzed_projects[: guardrails.maximum_projects_per_digest]
    selected_claims = [
        claim for project in selected_projects for claim in project.latest_analysis.claims
    ]
    supported_claim_count = sum(bool(claim.evidence_ids) for claim in selected_claims)
    selected_dates = [
        project.last_collected_on
        for project in selected_projects
        if project.last_collected_on is not None
    ]
    domain_distribution = _distribution(
        dimension="primary_domain",
        values=[project.latest_analysis.taxonomy.primary_domain for project in selected_projects],
    )
    ai_role_distribution = _distribution(
        dimension="ai_role",
        values=[
            project.latest_analysis.product_model.ai_role.value for project in selected_projects
        ],
    )
    ai_project_count = sum(
        item.count for item in ai_role_distribution.items if item.value in {"core", "agentic"}
    )
    report = ProjectObservationReport(
        report_id=f"recent-analysis-digest-{dataset.data_version}",
        title="近期完成审核的项目观察",
        summary=(
            f"当前发布版本中，最近完成证据审核的 {len(selected_projects)} 个项目"
            f"覆盖 {len(domain_distribution.items)} 个主领域，其中 {ai_project_count} 个项目"
            "以 AI 为核心能力或采用 Agentic 工作流。以下内容只描述已审核样本，"
            "不代表完整生态分布。"
        ),
        selection_note=(
            f"按收录日期与项目 ID 倒序选择最近 {len(selected_projects)} 个"
            "通过质量审查的分析；收录日期不是项目发布日期。"
        ),
        period_start=min(selected_dates) if selected_dates else None,
        period_end=max(selected_dates) if selected_dates else None,
        project_count=len(selected_projects),
        claim_count=len(selected_claims),
        supported_claim_count=supported_claim_count,
        evidence_coverage=(supported_claim_count / len(selected_claims) if selected_claims else 0),
        domain_distribution=domain_distribution,
        ai_role_distribution=ai_role_distribution,
        projects=[_project_list_item(project) for project in selected_projects],
        limitations=[
            ("本报告只包含已完成 Agent 分析且通过质量审查的项目，未分析项目不进入构成计算。"),
            "收录日期表示项目进入上游列表的日期，不是项目发布日期。",
            "样本构成不用于推断市场规模、增长速度、商业成功或完整生态趋势。",
        ],
    )
    return ReportsPayload(
        meta=meta,
        minimum_projects_per_report=guardrails.minimum_projects_per_digest,
        reports=[report],
    )


def _usage_status(agent_run: AgentRun) -> UsageStatus:
    token_measurement = agent_run.usage.token_measurement
    cost_measurement = agent_run.usage.cost_measurement
    if token_measurement == "unavailable" and cost_measurement == "unavailable":
        return "unavailable"
    if "estimated" in {token_measurement, cost_measurement}:
        return "estimated"
    if "unavailable" in {token_measurement, cost_measurement}:
        return "partial"
    return "reported"


def _review_status(review_audit: AnalysisReviewAudit | None) -> ReviewStatus:
    if review_audit is None:
        return "not_reviewed"
    if review_audit.resolution == "metadata_correction":
        return "metadata_corrected"
    if review_audit.content_changed is True:
        return "reviewed_corrected"
    if review_audit.content_changed is False:
        return "reviewed_unchanged"
    return "reviewed_unknown"


def _analysis_health(
    dataset: CanonicalDataset,
    *,
    analysis_root: Path,
    quality_policy: QualityPolicy,
) -> AnalysisHealthPayload:
    meta = _serving_meta(dataset)
    analysis_bundles = load_latest_eligible_analysis_bundles(
        analysis_root,
        quality_policy,
    )
    analyzed_projects = [
        project
        for project in dataset.projects
        if (
            project.analysis_status == "approved"
            and project.latest_analysis is not None
            and project.evidence is not None
            and project.analysis_run is not None
        )
    ]
    run_records: list[AnalysisRunRecord] = []
    for project in analyzed_projects:
        attempt_ledger = analysis_bundles[project.project_id].research_attempts
        attempts = attempt_ledger.attempts if attempt_ledger is not None else []
        run_records.append(
            AnalysisRunRecord(
                project_id=project.project_id,
                project_name=project.project_name,
                completed_at=project.analysis_run.completed_at,
                duration_seconds=max(
                    0,
                    int(
                        (
                            project.analysis_run.completed_at - project.analysis_run.started_at
                        ).total_seconds()
                    ),
                ),
                source_count=len({str(source) for source in project.analysis_run.sources_visited}),
                claim_count=len(project.latest_analysis.claims),
                evidence_count=len(project.evidence.evidence),
                snapshot_evidence_count=sum(
                    evidence.source_snapshot_id is not None
                    for evidence in project.evidence.evidence
                ),
                evidence_coverage=project.latest_analysis.quality.evidence_coverage,
                model=project.analysis_run.model,
                reasoning_effort=project.analysis_run.reasoning_effort,
                service_tier=project.analysis_run.service_tier,
                prompt_version=project.analysis_run.prompt_version,
                attempt_history_available=attempt_ledger is not None,
                attempt_count=len(attempts),
                failed_attempt_count=sum(
                    attempt.outcome is ResearchAttemptOutcome.FAILED for attempt in attempts
                ),
                interrupted_attempt_count=sum(
                    attempt.outcome is ResearchAttemptOutcome.INTERRUPTED for attempt in attempts
                ),
                retry_authorization_count=(
                    len(attempt_ledger.retry_authorizations) if attempt_ledger is not None else 0
                ),
                total_tokens=project.analysis_run.usage.total_tokens,
                cost_usd=project.analysis_run.usage.cost_usd,
                usage_status=_usage_status(project.analysis_run),
                review_status=_review_status(project.review_audit),
            )
        )
    claims = [claim for project in analyzed_projects for claim in project.latest_analysis.claims]
    supported_claim_count = sum(bool(claim.evidence_ids) for claim in claims)
    durations = [record.duration_seconds for record in run_records]
    source_counts = [record.source_count for record in run_records]
    evidence_counts = [record.evidence_count for record in run_records]
    snapshot_evidence_count = sum(record.snapshot_evidence_count or 0 for record in run_records)
    evidence_count = sum(evidence_counts)
    usage_covered_count = sum(record.usage_status != "unavailable" for record in run_records)
    attempt_history_records = [record for record in run_records if record.attempt_history_available]
    attempt_count = sum(record.attempt_count for record in attempt_history_records)
    unsuccessful_attempt_count = sum(
        record.failed_attempt_count + record.interrupted_attempt_count
        for record in attempt_history_records
    )
    retried_analysis_count = sum(record.attempt_count > 1 for record in attempt_history_records)
    retry_authorization_count = sum(
        record.retry_authorization_count for record in attempt_history_records
    )
    reviewed_count = sum(
        record.review_status in {"reviewed_corrected", "reviewed_unchanged", "reviewed_unknown"}
        for record in run_records
    )
    comparable_review_count = sum(
        record.review_status in {"reviewed_corrected", "reviewed_unchanged"}
        for record in run_records
    )
    corrected_review_count = sum(
        record.review_status == "reviewed_corrected" for record in run_records
    )
    return AnalysisHealthPayload(
        meta=meta,
        metrics=[
            AnalysisHealthMetric(
                metric_id="published_analyses",
                label="正式分析",
                value=len(run_records),
                unit="count",
                numerator=len(run_records),
            ),
            AnalysisHealthMetric(
                metric_id="claim_evidence_coverage",
                label="声明证据覆盖率",
                value=supported_claim_count / len(claims) if claims else 0,
                unit="ratio",
                numerator=supported_claim_count,
                denominator=len(claims),
            ),
            AnalysisHealthMetric(
                metric_id="median_analysis_duration",
                label="记录中位耗时",
                value=statistics.median(durations) if durations else 0,
                unit="seconds",
                numerator=int(statistics.median(durations)) if durations else 0,
            ),
            AnalysisHealthMetric(
                metric_id="median_sources_per_analysis",
                label="每项中位来源数",
                value=statistics.median(source_counts) if source_counts else 0,
                unit="count",
                numerator=int(statistics.median(source_counts)) if source_counts else 0,
            ),
            AnalysisHealthMetric(
                metric_id="evidence_items",
                label="证据记录",
                value=evidence_count,
                unit="count",
                numerator=evidence_count,
            ),
            AnalysisHealthMetric(
                metric_id="evidence_snapshot_coverage",
                label="证据来源快照覆盖率",
                value=(snapshot_evidence_count / evidence_count if evidence_count else 0),
                unit="ratio",
                numerator=snapshot_evidence_count,
                denominator=evidence_count,
            ),
            AnalysisHealthMetric(
                metric_id="usage_telemetry_coverage",
                label="用量遥测覆盖率",
                value=usage_covered_count / len(run_records) if run_records else 0,
                unit="ratio",
                numerator=usage_covered_count,
                denominator=len(run_records),
            ),
            AnalysisHealthMetric(
                metric_id="attempt_history_coverage",
                label="研究尝试历史覆盖率",
                value=(len(attempt_history_records) / len(run_records) if run_records else 0),
                unit="ratio",
                numerator=len(attempt_history_records),
                denominator=len(run_records),
            ),
            AnalysisHealthMetric(
                metric_id="unsuccessful_attempt_rate",
                label="未成功研究尝试率",
                value=(unsuccessful_attempt_count / attempt_count if attempt_count else 0),
                unit="ratio",
                numerator=unsuccessful_attempt_count,
                denominator=attempt_count,
            ),
            AnalysisHealthMetric(
                metric_id="retried_analysis_rate",
                label="发生重试的分析占比",
                value=(
                    retried_analysis_count / len(attempt_history_records)
                    if attempt_history_records
                    else 0
                ),
                unit="ratio",
                numerator=retried_analysis_count,
                denominator=len(attempt_history_records),
            ),
            AnalysisHealthMetric(
                metric_id="retry_authorizations",
                label="Owner 追加尝试授权",
                value=retry_authorization_count,
                unit="count",
                numerator=retry_authorization_count,
            ),
            AnalysisHealthMetric(
                metric_id="human_review_rate",
                label="人工复核率",
                value=reviewed_count / len(run_records) if run_records else 0,
                unit="ratio",
                numerator=reviewed_count,
                denominator=len(run_records),
            ),
            AnalysisHealthMetric(
                metric_id="review_correction_rate",
                label="复核修正率",
                value=(
                    corrected_review_count / comparable_review_count
                    if comparable_review_count
                    else 0
                ),
                unit="ratio",
                numerator=corrected_review_count,
                denominator=comparable_review_count,
            ),
        ],
        distributions=[
            _distribution(
                dimension="agent_model",
                values=[record.model for record in run_records],
            ),
            _distribution(
                dimension="reasoning_effort",
                values=[record.reasoning_effort or "unrecorded" for record in run_records],
            ),
            _distribution(
                dimension="service_tier",
                values=[record.service_tier or "unrecorded" for record in run_records],
            ),
            _distribution(
                dimension="prompt_version",
                values=[record.prompt_version for record in run_records],
            ),
        ],
        recent_runs=sorted(
            run_records,
            key=lambda record: (record.completed_at, record.project_id),
            reverse=True,
        )[:12],
        limitations=[
            "仅统计当前发布版本中通过质量审查且输入仍然新鲜的分析资产。",
            "记录耗时来自 Agent Run 起止时间，包含研究与编辑过程，不等同于模型推理时长或计费时长。",
            (
                "用量遥测只采用宿主报告或带依据的人工估算；不可用时明确留空，"
                "不根据墙钟耗时反推 token 或费用。"
            ),
            (
                "研究尝试账本从 2026-07-29 起随新正式分析持久化；此前资产的失败、"
                "超时和重试历史保持未知，不回填为零。"
            ),
            (
                "证据来源快照覆盖率表示 Evidence 记录是否绑定了经过哈希校验的本地内容快照；"
                "只有来源 URL 而没有快照的旧资产仍可追溯，但来源变化后无法复核当时内容。"
            ),
            (
                "人工复核率只统计随正式分析资产持久化的 Review Resolution；"
                "契约上线前完成但未保留审计资产的历史复核不回填猜测值。"
            ),
            (
                "复核修正率的分母只包含具有可比较前后 Bundle 指纹的人工复核；"
                "旧运行或不完整输出会保留为已复核但无法判断是否修改。"
            ),
        ],
    )


def _data_health(
    *,
    dataset: CanonicalDataset,
    parsed_snapshot: ParsedSourceSnapshot,
    link_health_snapshot: LinkHealthSnapshot | None,
    identity_review: IdentityReviewReport | None,
) -> DataHealthPayload:
    meta = _serving_meta(dataset)
    detected_count = parsed_snapshot.detected_project_entry_count
    parsed_count = len(parsed_snapshot.records)
    parse_coverage = parsed_count / detected_count if detected_count else 1
    unstructured_source_issues = sorted(
        (
            issue
            for issue in parsed_snapshot.issues
            if issue.code in UNSTRUCTURED_SOURCE_ISSUE_CODES
        ),
        key=lambda issue: (
            issue.source_path,
            issue.line_number,
            issue.issue_id,
        ),
    )
    if len(unstructured_source_issues) != parsed_snapshot.unparsed_project_entry_count:
        raise ValueError(
            "unstructured source issue count does not match the parsed snapshot summary"
        )
    projects_by_id = {project.project_id: project.project_name for project in dataset.projects}
    if identity_review is None:
        reviewed_identity_candidate_count = 0
        identity_candidate_count = 0
        unresolved_identity_candidate_count = 0
        source_identity_conflict_count = sum(
            issue.code == "duplicate_project_identity" for issue in parsed_snapshot.issues
        )
        unresolved_source_identity_conflict_count = source_identity_conflict_count
        unmatched_source_identity_decision_count = 0
        active_source_identity_decision_count = 0
        raw_identity_count = len(dataset.projects)
    else:
        identity_summary = identity_review.summary
        identity_candidate_count = identity_summary.candidate_count
        unresolved_identity_candidate_count = identity_summary.unresolved_candidate_count
        reviewed_identity_candidate_count = (
            identity_candidate_count - unresolved_identity_candidate_count
        )
        source_identity_conflict_count = identity_summary.source_identity_conflict_count
        unresolved_source_identity_conflict_count = (
            identity_summary.unresolved_source_identity_conflict_count
        )
        unmatched_source_identity_decision_count = (
            identity_summary.unmatched_source_identity_decision_count
        )
        active_source_identity_decision_count = (
            identity_summary.active_source_identity_decision_count
        )
        raw_identity_count = identity_summary.raw_project_count
    if link_health_snapshot is None:
        checked_count = 0
        total_count = len(dataset.projects)
        reachable_count = 0
        reachable_denominator = 0
        confirmed_unreachable_count = 0
        provisional_unreachable_count = 0
        unsafe_count = 0
        recent_events: list[LinkHealthEventSummary] = []
    else:
        summary = link_health_snapshot.summary
        checked_count = summary.checked_project_count
        total_count = summary.total_project_count
        reachable_count = summary.reachable_project_count
        reachable_denominator = summary.reachable_project_count + summary.failing_project_count
        confirmed_unreachable_count = summary.confirmed_unreachable_count
        provisional_unreachable_count = summary.provisional_unreachable_count
        unsafe_count = summary.unsafe_url_count
        recent_events = [
            LinkHealthEventSummary(
                event_id=event.event_id,
                kind=event.kind,
                project_id=event.project_id,
                project_name=projects_by_id.get(event.project_id, event.project_id),
                url=event.url,
                occurred_at=event.occurred_at,
                current_status=event.current_status,
                consecutive_failures=event.consecutive_failures,
            )
            for event in sorted(
                link_health_snapshot.events,
                key=lambda event: (event.occurred_at, event.event_id),
                reverse=True,
            )[:12]
        ]
    return DataHealthPayload(
        meta=meta,
        link_health_snapshot_id=(
            link_health_snapshot.snapshot_id if link_health_snapshot else None
        ),
        metrics=[
            AnalysisHealthMetric(
                metric_id="source_parse_coverage",
                label="来源解析覆盖率",
                value=parse_coverage,
                unit="ratio",
                numerator=parsed_count,
                denominator=detected_count,
            ),
            AnalysisHealthMetric(
                metric_id="unparsed_source_entries",
                label="未结构化项目项",
                value=parsed_snapshot.unparsed_project_entry_count,
                unit="count",
                numerator=parsed_snapshot.unparsed_project_entry_count,
            ),
            AnalysisHealthMetric(
                metric_id="identity_candidate_review_coverage",
                label="身份候选复核覆盖率",
                value=(
                    reviewed_identity_candidate_count / identity_candidate_count
                    if identity_candidate_count
                    else 1
                ),
                unit="ratio",
                numerator=reviewed_identity_candidate_count,
                denominator=identity_candidate_count,
            ),
            AnalysisHealthMetric(
                metric_id="unresolved_identity_candidates",
                label="待复核身份候选",
                value=unresolved_identity_candidate_count,
                unit="count",
                numerator=unresolved_identity_candidate_count,
                denominator=identity_candidate_count,
            ),
            AnalysisHealthMetric(
                metric_id="source_identity_conflicts",
                label="已识别同 URL 身份冲突",
                value=source_identity_conflict_count,
                unit="count",
                numerator=source_identity_conflict_count,
                denominator=raw_identity_count,
            ),
            AnalysisHealthMetric(
                metric_id="unresolved_source_identity_conflicts",
                label="待裁决同 URL 身份冲突",
                value=unresolved_source_identity_conflict_count,
                unit="count",
                numerator=unresolved_source_identity_conflict_count,
                denominator=source_identity_conflict_count,
            ),
            AnalysisHealthMetric(
                metric_id="unmatched_source_identity_decisions",
                label="需更新的来源身份裁决",
                value=unmatched_source_identity_decision_count,
                unit="count",
                numerator=unmatched_source_identity_decision_count,
                denominator=active_source_identity_decision_count,
            ),
            AnalysisHealthMetric(
                metric_id="link_check_coverage",
                label="链接检查覆盖率",
                value=checked_count / total_count if total_count else 1,
                unit="ratio",
                numerator=checked_count,
                denominator=total_count,
            ),
            AnalysisHealthMetric(
                metric_id="reachable_link_share",
                label="站点存在率（含限制自动检查）",
                value=(reachable_count / reachable_denominator if reachable_denominator else 0),
                unit="ratio",
                numerator=reachable_count,
                denominator=reachable_denominator,
            ),
            AnalysisHealthMetric(
                metric_id="confirmed_unreachable_links",
                label="已确认失效链接",
                value=confirmed_unreachable_count,
                unit="count",
                numerator=confirmed_unreachable_count,
                denominator=checked_count,
            ),
            AnalysisHealthMetric(
                metric_id="provisional_unreachable_links",
                label="待复查异常链接",
                value=provisional_unreachable_count,
                unit="count",
                numerator=provisional_unreachable_count,
                denominator=checked_count,
            ),
            AnalysisHealthMetric(
                metric_id="unsafe_link_targets",
                label="安全跳过链接",
                value=unsafe_count,
                unit="count",
                numerator=unsafe_count,
                denominator=checked_count,
            ),
        ],
        project_links=[
            ProjectLinkHealthSummary(
                project_id=record.project_id,
                status=_primary_link_health(record).status,
                checked_at=record.checked_at,
            )
            for record in sorted(
                link_health_snapshot.records if link_health_snapshot is not None else [],
                key=lambda item: item.project_id,
            )
        ],
        recent_link_events=recent_events,
        unstructured_source_entries=[
            UnstructuredSourceEntry(
                issue_id=issue.issue_id,
                source_id=issue.source_id,
                source_path=issue.source_path,
                line_number=issue.line_number,
                severity=issue.severity,
                code=issue.code,
                message=issue.message[:MAX_PUBLIC_SOURCE_ISSUE_MESSAGE_LENGTH],
                raw_markdown=issue.raw_markdown[:MAX_PUBLIC_SOURCE_MARKDOWN_LENGTH],
                raw_markdown_truncated=(
                    len(issue.raw_markdown) > MAX_PUBLIC_SOURCE_MARKDOWN_LENGTH
                ),
            )
            for issue in unstructured_source_issues[:MAX_PUBLIC_UNSTRUCTURED_SOURCE_ENTRIES]
        ],
        unstructured_source_entries_truncated=(
            len(unstructured_source_issues) > MAX_PUBLIC_UNSTRUCTURED_SOURCE_ENTRIES
        ),
        limitations=[
            (
                "未结构化来源项保留上游文件、行号、原因和原文；系统不会为缺失 URL 的记录"
                "编造项目身份。"
            ),
            "链接健康采用有界轮询，不等同于一次运行内检查全部项目。",
            "3xx、401、403、405 与 429 视为站点存在但限制自动访问，不计为失效。",
            "待复查异常链接尚未达到连续失败门槛；只有确认失效才生成变化并触发项目重分析。",
            "本地、私有和保留网络目标会在发起 HTTP 请求前被安全跳过。",
            "项目别名只依据版本化人工决策合并；共享仓库不会自动视为同一产品。",
            "来源身份冲突表示同一主 URL 的项目名或开发者不一致，保留为质量问题而不静默覆盖。",
        ],
    )


def _build_manifest(version_directory: Path, data_version: str) -> ServingManifest:
    files = []
    for path in sorted(
        file_path
        for file_path in version_directory.rglob("*")
        if file_path.is_file() and file_path.name != "manifest.json"
    ):
        raw_bytes = path.read_bytes()
        files.append(
            ServingFile(
                path=path.relative_to(version_directory).as_posix(),
                sha256=hashlib.sha256(raw_bytes).hexdigest(),
                byte_count=len(raw_bytes),
            )
        )
    return ServingManifest(
        data_version=data_version,
        generated_at=datetime.now(timezone.utc),
        files=files,
    )


def _validate_serving_manifest(
    version_directory: Path,
    manifest: ServingManifest,
) -> None:
    for serving_file in manifest.files:
        file_path = version_directory / serving_file.path
        if not file_path.is_file():
            raise FileNotFoundError(f"serving file is missing: {file_path}")
        raw_bytes = file_path.read_bytes()
        if len(raw_bytes) != serving_file.byte_count:
            raise ValueError(f"serving file size mismatch: {file_path}")
        if hashlib.sha256(raw_bytes).hexdigest() != serving_file.sha256:
            raise ValueError(f"serving file checksum mismatch: {file_path}")


def validate_serving_bundle(manifest_path: Path) -> ServingManifest:
    """Load a serving manifest only after every declared file is verified."""
    manifest = ServingManifest.model_validate_json(manifest_path.read_text(encoding="utf-8"))
    _validate_serving_manifest(manifest_path.parent, manifest)
    return manifest


def _health_metric(
    payload: AnalysisHealthPayload | DataHealthPayload,
    metric_id: str,
) -> AnalysisHealthMetric:
    try:
        return next(metric for metric in payload.metrics if metric.metric_id == metric_id)
    except StopIteration as error:
        raise ValueError(
            f"{payload.meta.data_version} is missing required history metric: {metric_id}"
        ) from error


def _version_snapshot(
    *,
    overview: OverviewPayload,
    analysis_health: AnalysisHealthPayload,
    data_health: DataHealthPayload,
) -> ServingVersionSnapshot:
    data_versions = {
        overview.meta.data_version,
        analysis_health.meta.data_version,
        data_health.meta.data_version,
    }
    if len(data_versions) != 1:
        raise ValueError("version history source payloads reference different data versions")

    published_analyses = _health_metric(analysis_health, "published_analyses")
    claim_coverage = _health_metric(analysis_health, "claim_evidence_coverage")
    evidence_items = _health_metric(analysis_health, "evidence_items")
    evidence_snapshot_coverage = _health_metric(
        analysis_health,
        "evidence_snapshot_coverage",
    )
    human_review_rate = _health_metric(analysis_health, "human_review_rate")
    link_check_coverage = _health_metric(data_health, "link_check_coverage")
    analyzed_project_count = int(published_analyses.value)
    if analyzed_project_count != overview.meta.analyzed_sample_size:
        raise ValueError(f"{overview.meta.data_version} analyzed project counts do not reconcile")

    return ServingVersionSnapshot(
        data_version=overview.meta.data_version,
        generated_at=overview.meta.generated_at,
        source_snapshot_generated_at=overview.meta.source_snapshot_generated_at,
        source_revision=overview.meta.source_revision,
        taxonomy_version=overview.meta.taxonomy_version,
        quality_policy_version=overview.meta.quality_policy_version,
        project_count=overview.meta.sample_size,
        analyzed_project_count=analyzed_project_count,
        analysis_coverage=(
            analyzed_project_count / overview.meta.sample_size if overview.meta.sample_size else 0
        ),
        claim_count=claim_coverage.denominator or 0,
        evidence_count=int(evidence_items.value),
        claim_evidence_coverage=float(claim_coverage.value),
        evidence_snapshot_coverage=float(evidence_snapshot_coverage.value),
        human_review_rate=float(human_review_rate.value),
        link_check_coverage=float(link_check_coverage.value),
    )


def _version_history(
    *,
    overview: OverviewPayload,
    analysis_health: AnalysisHealthPayload,
    data_health: DataHealthPayload,
) -> VersionHistoryPayload:
    current_snapshot = _version_snapshot(
        overview=overview,
        analysis_health=analysis_health,
        data_health=data_health,
    )
    return VersionHistoryPayload(
        current_data_version=current_snapshot.data_version,
        versions=[current_snapshot],
        limitations=[
            "这里只描述当前已校验数据状态，不保留历史结果版本。",
            (
                "分析覆盖、声明、证据或链接检查可能受来源、质量规则或生成器影响，"
                "不能据此推断独立开发者生态趋势。"
            ),
        ],
    )


def _write_current_version(
    *,
    serving_root: Path,
    data_version: str,
) -> None:
    current_version = CurrentServingVersion(
        data_version=data_version,
        manifest_path=f"{data_version}/manifest.json",
    )
    current_temporary_path = serving_root / ".current.json.tmp"
    _write_json(
        current_temporary_path,
        current_version.model_dump(mode="json"),
    )
    current_temporary_path.replace(serving_root / "current.json")


def _promote_staged_directory(
    staged_directory: Path,
    version_directory: Path,
) -> None:
    """Publish a complete, unreferenced version before the current pointer changes."""
    try:
        staged_directory.replace(version_directory)
        return
    except PermissionError:
        # Windows file watchers can hold the parent directory open and reject a
        # directory rename even though individual files remain readable. The
        # version is still private at this point, so a checked copy preserves
        # the atomic boundary at the current.json pointer.
        if version_directory.exists():
            raise

    version_directory.mkdir(parents=False, exist_ok=False)
    try:
        for source_path in staged_directory.iterdir():
            destination_path = version_directory / source_path.name
            if source_path.is_dir():
                shutil.copytree(source_path, destination_path)
            else:
                shutil.copy2(source_path, destination_path)
    except Exception:
        shutil.rmtree(version_directory, ignore_errors=True)
        raise
    else:
        shutil.rmtree(staged_directory)


def _prune_obsolete_frontend_versions(
    *,
    public_data_root: Path,
    current_data_version: str,
) -> None:
    for candidate in public_data_root.iterdir():
        if (
            candidate.name == current_data_version
            or not FRONTEND_DATA_VERSION_PATTERN.fullmatch(candidate.name)
            or not candidate.is_dir()
            or candidate.is_symlink()
        ):
            continue
        try:
            shutil.rmtree(candidate)
        except PermissionError:
            # A local preview may still hold an obsolete directory open on
            # Windows. The current pointer is already valid, so retry cleanup
            # on the next idempotent publication instead of failing the release.
            continue


def _drilldown_shard_size(rows: list[dict]) -> int:
    """Use one stride per chart so the browser can derive the shard from the row index."""
    sizes = [
        len(json.dumps(row, ensure_ascii=False, separators=(",", ":")).encode("utf-8")) + 1
        for row in rows
    ]
    stride = BROWSER_DRILLDOWN_SHARD_SIZE
    while stride > 1 and any(
        sum(sizes[i : i + stride]) > BROWSER_RESULT_PAGE_TARGET_BYTES
        for i in range(0, len(rows), stride)
    ):
        stride //= 2
    return stride


def _chart_preview_spec(spec: dict, dataset: dict, displayed_rows: int) -> dict:
    """Snapshot bars have one metric per row. Other charts can share a metric across rows."""
    if not spec["chart_id"].startswith("chart-snapshot-") or displayed_rows == len(dataset["rows"]):
        return spec
    metrics = spec["metric_ids"]
    if metrics != dataset["metric_ids"] or len(metrics) != len(dataset["rows"]):
        raise ValueError(f"snapshot metric/row mismatch: {spec['chart_id']}")
    visible = metrics[:displayed_rows]
    provenance = spec["provenance"]
    versions = provenance["metric_versions"]
    return {
        **spec,
        "metric_ids": visible,
        "provenance": {
            **provenance,
            "metric_versions": {metric: versions[metric] for metric in visible},
        },
    }


def _write_bounded_result_pages(
    *,
    root: Path,
    relative_directory: Path,
    data_version: str,
    collection: str,
    items: list[dict],
) -> int:
    """Write complete result objects in independently cacheable browser-sized pages."""
    chunks: list[list[dict]] = []
    current: list[dict] = []
    current_size = 512
    for item in items:
        item_size = len(
            json.dumps(item, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode(
                "utf-8"
            )
        )
        if item_size + 1024 > BROWSER_MAX_DOCUMENT_BYTES:
            raise ValueError(f"single {collection} result exceeds browser document budget")
        if current and current_size + item_size > BROWSER_RESULT_PAGE_TARGET_BYTES:
            chunks.append(current)
            current = []
            current_size = 512
        current.append(item)
        current_size += item_size + 1
    if current or not chunks:
        chunks.append(current)

    page_count = len(chunks)
    for page_number, chunk in enumerate(chunks, start=1):
        _write_compact_json(
            root / relative_directory / "pages" / f"{page_number:03d}.json",
            {
                "schema_version": "1.0",
                "data_version": data_version,
                "collection": collection,
                "page": page_number,
                "page_count": page_count,
                "items": chunk,
            },
        )
    return page_count


def _bounded_project_search_shards(items: list[dict]) -> list[list[dict]]:
    """Split searchable projects by the exact compact JSON byte budget."""
    chunks: list[list[dict]] = []
    current: list[dict] = []
    for item in items:
        single_document = {"schema_version": "1.0", "projects": [item]}
        if (
            len(
                json.dumps(
                    single_document,
                    ensure_ascii=False,
                    separators=(",", ":"),
                    sort_keys=True,
                ).encode("utf-8")
            )
            + 1
            > BROWSER_MAX_DOCUMENT_BYTES
        ):
            raise ValueError("single project search result exceeds browser document budget")
        candidate = {"schema_version": "1.0", "projects": [*current, item]}
        candidate_size = (
            len(
                json.dumps(
                    candidate,
                    ensure_ascii=False,
                    separators=(",", ":"),
                    sort_keys=True,
                ).encode("utf-8")
            )
            + 1
        )
        if current and candidate_size > BROWSER_RESULT_PAGE_TARGET_BYTES:
            chunks.append(current)
            current = [item]
        else:
            current.append(item)
    if current or not chunks:
        chunks.append(current)
    return chunks


def _presentation_payload(
    *,
    config_path: Path,
    data_version: str,
    generated_at: str,
) -> PresentationPayload:
    if not config_path.is_file():
        raise FileNotFoundError(f"presentation registry is missing: {config_path}")
    config = json.loads(config_path.read_text(encoding="utf-8"))
    return PresentationPayload.model_validate(
        {
            **config,
            "data_version": data_version,
            "generated_at": generated_at,
        }
    )


def _load_macro_report_presentations(
    *,
    macro_insight_root: Path | None,
    data_version: str,
) -> list[dict]:
    if macro_insight_root is None or not macro_insight_root.is_dir():
        return []
    reports: list[dict] = []
    for directory in sorted(current_macro_directories(macro_insight_root).values()):
        report_path = directory / "macro-insight.json"
        evidence_path = directory / "metric-evidence-map.json"
        run_path = directory / "agent-run.json"
        if not all(path.is_file() for path in (report_path, evidence_path, run_path)):
            continue
        report = MacroInsightReport.model_validate_json(report_path.read_text(encoding="utf-8"))
        if report.validation_status != "validated" or report.data_version != data_version:
            continue
        evidence = MacroEvidenceMap.model_validate_json(evidence_path.read_text(encoding="utf-8"))
        run = MacroAgentRun.model_validate_json(run_path.read_text(encoding="utf-8"))
        if evidence.report_id != report.report_id or run.report_id != report.report_id:
            raise ValueError(f"macro report presentation bundle is inconsistent: {directory}")
        reports.append(
            {
                "schema_version": "1.0",
                "report": report.model_dump(mode="json"),
                "evidence": evidence.model_dump(mode="json"),
                "run": run.model_dump(mode="json"),
            }
        )
    return sorted(
        reports,
        key=lambda item: (
            item["report"]["period_end"],
            item["report"]["generated_at"],
            item["report"]["report_id"],
        ),
        reverse=True,
    )


def publish_frontend_bundle(
    *,
    serving_manifest_path: Path,
    public_data_root: Path,
    presentation_config_path: Path = Path("config/presentation/registry.json"),
    macro_insight_root: Path | None = None,
) -> Path:
    """Publish only browser-facing payloads from a verified serving bundle."""
    serving_directory = serving_manifest_path.parent
    manifest = validate_serving_bundle(serving_manifest_path)
    project_index = ProjectIndexPayload.model_validate_json(
        (serving_directory / "projects.json").read_text(encoding="utf-8")
    )
    browser_payload_paths = [
        Path("overview.json"),
        Path("reports.json"),
        Path("analysis-health.json"),
        Path("data-health.json"),
        Path("version-history.json"),
        *[Path("projects") / f"{project.project_id}.json" for project in project_index.projects],
    ]

    macro_presentations = _load_macro_report_presentations(
        macro_insight_root=macro_insight_root,
        data_version=manifest.data_version,
    )
    report_fingerprint = hashlib.sha256(
        json.dumps(macro_presentations, ensure_ascii=False, sort_keys=True).encode()
    ).hexdigest()
    version_directory = public_data_root / manifest.data_version
    previous = public_data_root / f".{manifest.data_version}.previous"
    if previous.exists() or previous.is_symlink():
        raise FileExistsError(f"Inspect interrupted browser projection swap: {previous}")
    if version_directory.is_symlink() or version_directory.is_junction():
        raise ValueError("browser projection directory must not be a link")
    published_manifest_path = version_directory / "manifest.json"
    if published_manifest_path.is_file():
        published_manifest = ServingManifest.model_validate_json(
            published_manifest_path.read_text(encoding="utf-8")
        )
        projection_path = version_directory / "projection.json"
        if projection_path.is_file():
            projection = json.loads(projection_path.read_text(encoding="utf-8"))
            if (
                projection.get("projection_version") == BROWSER_PROJECTION_VERSION
                and projection.get("report_fingerprint") == report_fingerprint
            ):
                _validate_serving_manifest(version_directory, published_manifest)
                _write_current_version(
                    serving_root=public_data_root,
                    data_version=manifest.data_version,
                )
                _prune_obsolete_frontend_versions(
                    public_data_root=public_data_root,
                    current_data_version=manifest.data_version,
                )
                return published_manifest_path
    elif version_directory.exists():
        raise FileExistsError(
            f"frontend data version exists without a valid manifest: {version_directory}"
        )

    temporary_directory = public_data_root / f".{manifest.data_version}.tmp"
    if temporary_directory.exists():
        shutil.rmtree(temporary_directory)
    temporary_directory.mkdir(parents=True, exist_ok=False)
    promoted = False
    try:
        for relative_path in browser_payload_paths:
            source_path = serving_directory / relative_path
            destination_path = temporary_directory / relative_path
            destination_path.parent.mkdir(parents=True, exist_ok=True)
            browser_payload = json.loads(source_path.read_text(encoding="utf-8"))
            destination_path.write_text(
                json.dumps(
                    browser_payload,
                    ensure_ascii=False,
                    separators=(",", ":"),
                    sort_keys=True,
                )
                + "\n",
                encoding="utf-8",
            )

        projects = sorted(
            project_index.projects,
            key=lambda project: (
                project.collected_on is None,
                -(project.collected_on.toordinal() if project.collected_on else 0),
                project.project_name.casefold(),
                project.project_id,
            ),
        )
        facet_fields = {
            "primary_domain": lambda item: [item.primary_domain],
            "user": lambda item: item.user_tags,
            "primary_jtbd": lambda item: [item.primary_jtbd],
            "product_form": lambda item: item.product_forms,
            "ai_role": lambda item: [item.ai_role],
            "status": lambda item: [item.status],
            "source_board": lambda item: item.source_boards,
            "delivery_mode": lambda item: item.delivery_modes,
            "human_need": lambda item: item.human_need_tags,
            "technical_domain": lambda item: item.technical_domain_tags,
            "technical_layer": lambda item: item.technical_layer_tags,
            "capability": lambda item: item.capability_tags,
            "technology": lambda item: item.technology_tags,
            "pricing_model": lambda item: item.pricing_models,
            "monetization_status": lambda item: [item.monetization_status],
            "open_source": lambda item: [item.open_source],
        }
        facets = {
            name: sorted({str(value) for project in projects for value in select(project) if value})
            for name, select in facet_fields.items()
        }
        page_count = max(
            1,
            (len(projects) + BROWSER_PROJECT_PAGE_SIZE - 1) // BROWSER_PROJECT_PAGE_SIZE,
        )
        project_search_shards = _bounded_project_search_shards(
            [project.model_dump(mode="json", exclude_none=True) for project in projects]
        )
        shard_count = len(project_search_shards)
        _write_compact_json(
            temporary_directory / "projection.json",
            {
                "schema_version": "1.0",
                "projection_version": BROWSER_PROJECTION_VERSION,
                "report_fingerprint": report_fingerprint,
                "data_version": manifest.data_version,
            },
        )
        _write_compact_json(
            temporary_directory / "projects" / "index.json",
            {
                "schema_version": "1.0",
                "meta": project_index.meta.model_dump(mode="json"),
                "total": len(projects),
                "page_size": BROWSER_PROJECT_PAGE_SIZE,
                "page_count": page_count,
                "search_shard_count": shard_count,
                "facets": facets,
            },
        )
        _write_compact_json(
            temporary_directory / "projects" / "references.json",
            {
                "schema_version": "1.0",
                "projects": [
                    {
                        "project_id": project.project_id,
                        "project_name": project.project_name,
                    }
                    for project in projects
                ],
            },
        )
        for index in range(page_count):
            page_projects = projects[
                index * BROWSER_PROJECT_PAGE_SIZE : (index + 1) * BROWSER_PROJECT_PAGE_SIZE
            ]
            _write_compact_json(
                temporary_directory / "projects" / "pages" / f"{index + 1:03d}.json",
                {
                    "schema_version": "1.0",
                    "meta": project_index.meta.model_dump(mode="json"),
                    "page": index + 1,
                    "page_size": BROWSER_PROJECT_PAGE_SIZE,
                    "total": len(projects),
                    "projects": [
                        project.model_dump(mode="json", exclude_none=True)
                        for project in page_projects
                    ],
                },
            )
        for index, shard_projects in enumerate(project_search_shards):
            _write_compact_json(
                temporary_directory / "projects" / "search" / f"{index + 1:03d}.json",
                {
                    "schema_version": "1.0",
                    "projects": shard_projects,
                },
            )

        analytics_payload = json.loads(
            (serving_directory / "analytics.json").read_text(encoding="utf-8")
        )
        research = analytics_payload["research"]
        research_candidates = research.get("insight_candidates", [])
        initial_research_candidates = research_candidates[:12]
        comparison_ids = {item.get("comparison_id") for item in initial_research_candidates}
        trend_ids = {
            item.get("trend_id")
            for item in initial_research_candidates
            if item.get("trend_id") is not None
        }

        def research_projection(*, include_signals: bool) -> dict:
            return {
                "schema_version": research["schema_version"],
                "run": research["run"],
                "temporal_semantics": research["temporal_semantics"],
                "period_populations": [],
                "metric_definitions": [],
                "observations": [],
                "series": [],
                "rolling_windows": [],
                "comparisons": (
                    [
                        item
                        for item in research.get("comparisons", [])
                        if item.get("comparison_id") in comparison_ids
                    ]
                    if include_signals
                    else []
                ),
                "trends": (
                    [
                        item
                        for item in research.get("trends", [])
                        if item.get("trend_id") in trend_ids
                    ]
                    if include_signals
                    else []
                ),
                "matrices": [],
                "insight_candidates": initial_research_candidates if include_signals else [],
                "chart_datasets": [],
                "chart_specs": [],
                "known_limitations": research.get("known_limitations", []),
            }

        def analytics_projection(
            *,
            matrices: list[dict] | None = None,
            include_signals: bool = False,
        ) -> dict:
            return {
                "schema_version": analytics_payload["schema_version"],
                "meta": analytics_payload["meta"],
                "guardrails": analytics_payload["guardrails"],
                "trend_windows": (
                    analytics_payload.get("trend_windows", []) if include_signals else []
                ),
                "matrices": matrices or [],
                "association_rules": [],
                "similar_projects": [],
                "insight_candidates": (
                    analytics_payload.get("insight_candidates", []) if include_signals else []
                ),
                "research": research_projection(include_signals=include_signals),
            }

        target_user_matrix = []
        for item in analytics_payload.get("matrices", []):
            if item.get("matrix_id") != "target_user__primary_jtbd":
                continue
            browser_matrix = dict(item)
            browser_matrix["cells"] = [
                {key: value for key, value in cell.items() if key != "project_ids"}
                for cell in item.get("cells", [])
            ]
            target_user_matrix.append(browser_matrix)
        _write_compact_json(
            temporary_directory / "analytics" / "overview.json",
            analytics_projection(matrices=target_user_matrix),
        )
        _write_compact_json(
            temporary_directory / "analytics" / "trends.json",
            analytics_projection(include_signals=True),
        )
        _write_compact_json(
            temporary_directory / "analytics" / "landscape.json",
            analytics_projection(matrices=target_user_matrix),
        )

        presentation = _presentation_payload(
            config_path=presentation_config_path,
            data_version=manifest.data_version,
            generated_at=analytics_payload["meta"]["generated_at"],
        )
        _write_compact_json(
            temporary_directory / "presentation.json",
            presentation.model_dump(mode="json"),
        )

        project_names_by_id = {
            project.project_id: project.project_name for project in project_index.projects
        }
        metric_definitions_by_id = {
            item["metric_id"]: item for item in research.get("metric_definitions", [])
        }
        comparisons_by_id = {
            item["comparison_id"]: item for item in research.get("comparisons", [])
        }
        trends_by_id = {item["trend_id"]: item for item in research.get("trends", [])}
        charts_by_metric: dict[str, list[str]] = defaultdict(list)
        for spec in research.get("chart_specs", []):
            for metric_id in spec.get("metric_ids", []):
                charts_by_metric[metric_id].append(spec["chart_id"])

        signal_summaries = []
        for candidate in research_candidates:
            metric = metric_definitions_by_id[candidate["metric_id"]]
            comparison = comparisons_by_id[candidate["comparison_id"]]
            trend = (
                trends_by_id.get(candidate.get("trend_id"))
                if candidate.get("trend_id") is not None
                else None
            )
            representative_projects = [
                {
                    "project_id": project_id,
                    "project_name": project_names_by_id.get(project_id, project_id),
                }
                for project_id in candidate.get("representative_project_ids", [])
            ]
            summary = {
                "insight_id": candidate["insight_id"],
                "question": candidate["question"],
                "metric_id": candidate["metric_id"],
                "metric_name": metric["public_name"],
                "dimension": metric.get("dimension"),
                "dimension_value": metric.get("dimension_value"),
                "direction": candidate["direction"],
                "evidence_grade": candidate["evidence_grade"],
                "recent_share": comparison["recent_share"],
                "baseline_share": comparison["baseline_share"],
                "share_change_pp": comparison["share_change_pp"],
                "representative_projects": representative_projects,
            }
            signal_summaries.append(summary)
            _write_compact_json(
                temporary_directory / "analytics" / "signals" / f"{candidate['insight_id']}.json",
                {
                    "schema_version": "1.0",
                    "data_version": manifest.data_version,
                    "candidate": candidate,
                    "metric": metric,
                    "comparison": comparison,
                    "trend": trend,
                    "chart_ids": sorted(set(charts_by_metric[candidate["metric_id"]])),
                    "representative_projects": representative_projects,
                },
            )
        _write_compact_json(
            temporary_directory / "analytics" / "signals" / "index.json",
            {
                "schema_version": "1.0",
                "data_version": manifest.data_version,
                "total": len(signal_summaries),
                "evidence_grade_counts": dict(
                    sorted(Counter(item["evidence_grade"] for item in signal_summaries).items())
                ),
                "dimension_counts": dict(
                    sorted(
                        Counter(
                            item["dimension"] or "not_applicable" for item in signal_summaries
                        ).items()
                    )
                ),
                "signals": signal_summaries,
            },
        )

        research_collections = {
            "metric-definitions": research.get("metric_definitions", []),
            "period-populations": research.get("period_populations", []),
            "observations": research.get("observations", []),
            "series": research.get("series", []),
            "rolling-windows": research.get("rolling_windows", []),
            "comparisons": research.get("comparisons", []),
            "trends": research.get("trends", []),
        }
        research_collection_index = []
        for collection, items in research_collections.items():
            browser_pages = collection != "observations"
            page_count_for_collection = (
                _write_bounded_result_pages(
                    root=temporary_directory,
                    relative_directory=Path("research") / collection,
                    data_version=manifest.data_version,
                    collection=collection,
                    items=items,
                )
                if browser_pages
                else 0
            )
            research_collection_index.append(
                {
                    "collection": collection,
                    "total": len(items),
                    "page_count": page_count_for_collection,
                    "route": f"/analytics/research/{collection}",
                    "publication": "browser_pages" if browser_pages else "analytics_only",
                }
            )
        _write_compact_json(
            temporary_directory / "research" / "index.json",
            {
                "schema_version": "1.0",
                "data_version": manifest.data_version,
                "analytics_run_id": research["run"]["analytics_run_id"],
                "collections": research_collection_index,
                "known_limitations": research.get("known_limitations", []),
            },
        )

        matrix_index = []
        for matrix in research.get("matrices", []):
            matrix_id = matrix["matrix_id"]
            cells = matrix.get("cells", [])
            matrix_page_count = _write_bounded_result_pages(
                root=temporary_directory,
                relative_directory=Path("analytics") / "matrices" / matrix_id,
                data_version=manifest.data_version,
                collection=matrix_id,
                items=cells,
            )
            matrix_index.append(
                {
                    "matrix_id": matrix_id,
                    "question": matrix["question"],
                    "x_dimension": matrix["x_dimension"],
                    "y_dimension": matrix["y_dimension"],
                    "sample_size": matrix["sample_size"],
                    "cell_count": len(cells),
                    "page_count": matrix_page_count,
                }
            )
        _write_compact_json(
            temporary_directory / "analytics" / "matrices" / "index.json",
            {
                "schema_version": "1.0",
                "data_version": manifest.data_version,
                "total": len(matrix_index),
                "matrices": matrix_index,
            },
        )

        association_rules = analytics_payload.get("association_rules", [])
        association_pair_counts: Counter[tuple[str, str]] = Counter()
        association_pair_projects: defaultdict[tuple[str, str], set[str]] = defaultdict(set)
        for rule in association_rules:
            pair = (rule["antecedent_dimension"], rule["consequent_dimension"])
            association_pair_counts[pair] += 1
            association_pair_projects[pair].update(rule.get("project_ids", []))
        association_pair_summaries = [
            {
                "antecedent_dimension": antecedent_dimension,
                "consequent_dimension": consequent_dimension,
                "rule_count": rule_count,
                "project_count": len(
                    association_pair_projects[(antecedent_dimension, consequent_dimension)]
                ),
            }
            for (antecedent_dimension, consequent_dimension), rule_count in sorted(
                association_pair_counts.items()
            )
        ]
        _write_compact_json(
            temporary_directory / "analytics" / "associations" / "index.json",
            {
                "schema_version": "1.0",
                "data_version": manifest.data_version,
                "total": len(association_rules),
                "publication": "aggregate_only",
                "pair_summaries": association_pair_summaries,
                "dimensions": sorted(
                    {
                        dimension
                        for rule in association_rules
                        for dimension in (
                            rule["antecedent_dimension"],
                            rule["consequent_dimension"],
                        )
                    }
                ),
            },
        )

        public_macro_presentations = [
            bundle for bundle in macro_presentations if bundle["report"]["report_type"] != "weekly"
        ]
        archived_weekly_report_count = len(macro_presentations) - len(public_macro_presentations)
        macro_report_summaries = []
        for bundle in public_macro_presentations:
            report = bundle["report"]
            claims = [
                *report["business_findings"],
                *report["technology_findings"],
                *report.get("social_findings", []),
                *report.get("cross_perspective_findings", []),
                *report.get("watch_signals", []),
                *report.get("counterevidence", []),
            ]
            macro_report_summaries.append(
                {
                    "report_id": report["report_id"],
                    "report_type": report["report_type"],
                    "title": report["title"],
                    "executive_summary": report["executive_summary"],
                    "period_start": report["period_start"],
                    "period_end": report["period_end"],
                    "generated_at": report["generated_at"],
                    "claim_count": len(claims),
                    "evidence_grade_counts": dict(
                        sorted(Counter(claim["evidence_grade"] for claim in claims).items())
                    ),
                }
            )
            _write_compact_json(
                temporary_directory / "macro-reports" / f"{report['report_id']}.json",
                bundle,
            )
        _write_compact_json(
            temporary_directory / "macro-reports" / "index.json",
            {
                "schema_version": "1.0",
                "data_version": manifest.data_version,
                "total": len(macro_report_summaries),
                "reports": macro_report_summaries,
            },
        )

        datasets_by_id = {item["dataset_id"]: item for item in research.get("chart_datasets", [])}
        chart_index = []
        chart_dataset_index = []
        published_chart_dataset_ids: set[str] = set()
        for spec in research.get("chart_specs", []):
            dataset = datasets_by_id[spec["dataset_id"]]
            browser_rows = []
            drilldown_rows = []
            browser_row_bytes = 0
            if dataset["dataset_id"] not in published_chart_dataset_ids:
                dataset_page_count = _write_bounded_result_pages(
                    root=temporary_directory,
                    relative_directory=(
                        Path("analytics") / "chart-datasets" / dataset["dataset_id"]
                    ),
                    data_version=manifest.data_version,
                    collection=dataset["dataset_id"],
                    items=dataset.get("rows", []),
                )
                chart_dataset_index.append(
                    {
                        "dataset_id": dataset["dataset_id"],
                        "row_count": len(dataset.get("rows", [])),
                        "page_count": dataset_page_count,
                        "columns": dataset.get("columns", []),
                    }
                )
                published_chart_dataset_ids.add(dataset["dataset_id"])
            else:
                dataset_page_count = next(
                    item["page_count"]
                    for item in chart_dataset_index
                    if item["dataset_id"] == dataset["dataset_id"]
                )
            for row_index, row in enumerate(dataset.get("rows", [])):
                browser_row = dict(row)
                project_ids = browser_row.pop("project_ids", [])
                row_bytes = len(
                    json.dumps(
                        browser_row,
                        ensure_ascii=False,
                        separators=(",", ":"),
                        sort_keys=True,
                    ).encode("utf-8")
                )
                if browser_rows and browser_row_bytes + row_bytes > 140_000:
                    break
                browser_rows.append(browser_row)
                browser_row_bytes += row_bytes + 1
                drilldown_rows.append({"row_index": row_index, "project_ids": project_ids})
            browser_dataset = dict(dataset)
            preview_spec = _chart_preview_spec(spec, dataset, len(browser_rows))
            browser_dataset["metric_ids"] = preview_spec["metric_ids"]
            browser_dataset["columns"] = [
                column for column in dataset.get("columns", []) if column != "project_ids"
            ]
            browser_dataset["rows"] = browser_rows
            chart_id = spec["chart_id"]
            shard_size = _drilldown_shard_size(drilldown_rows)
            chart_index.append(
                {
                    "chart_id": chart_id,
                    "family": spec["family"],
                    "question": spec["question"],
                    "title": spec["title"],
                    "subtitle": spec["subtitle"],
                    "metric_ids": preview_spec["metric_ids"],
                    "limitations": spec.get("limitations", []),
                    "dataset_id": dataset["dataset_id"],
                    "row_count": len(dataset.get("rows", [])),
                    "display_row_count": len(browser_rows),
                    "data_page_count": dataset_page_count,
                }
            )
            _write_compact_json(
                temporary_directory / "analytics" / "charts" / f"{chart_id}.json",
                {
                    "schema_version": "1.0",
                    "drilldown_shard_size": shard_size,
                    "full_row_count": len(dataset.get("rows", [])),
                    "data_page_count": dataset_page_count,
                    "spec": preview_spec,
                    "dataset": browser_dataset,
                },
            )
            for shard_start in range(0, len(drilldown_rows), shard_size):
                shard_number = shard_start // shard_size + 1
                _write_compact_json(
                    temporary_directory
                    / "analytics"
                    / "drilldowns"
                    / dataset["dataset_id"]
                    / f"{shard_number:03d}.json",
                    {
                        "schema_version": "1.0",
                        "dataset_id": dataset["dataset_id"],
                        "rows": drilldown_rows[shard_start : shard_start + shard_size],
                    },
                )
        _write_compact_json(
            temporary_directory / "analytics" / "charts" / "index.json",
            {
                "schema_version": "1.0",
                "data_version": manifest.data_version,
                "total": len(chart_index),
                "charts": chart_index,
            },
        )
        _write_compact_json(
            temporary_directory / "analytics" / "chart-datasets" / "index.json",
            {
                "schema_version": "1.0",
                "data_version": manifest.data_version,
                "total": len(chart_dataset_index),
                "datasets": chart_dataset_index,
            },
        )

        analysis_health_payload = json.loads(
            (serving_directory / "analysis-health.json").read_text(encoding="utf-8")
        )
        analysis_metrics = {
            metric["metric_id"]: metric for metric in analysis_health_payload.get("metrics", [])
        }
        claim_count = int(
            analysis_metrics.get("claim_evidence_coverage", {}).get("denominator") or 0
        )
        evidence_count = int(analysis_metrics.get("evidence_items", {}).get("value") or 0)
        digest_reports = json.loads(
            (serving_directory / "reports.json").read_text(encoding="utf-8")
        ).get("reports", [])
        coverage_entries = [
            PresentationCoverageEntry(
                result_type="projects",
                label="项目档案",
                total=len(projects),
                surfaced=len(projects),
                surface_route="/projects",
                presentation="main",
                note="每个项目均可进入独立详情页。",
            ),
            PresentationCoverageEntry(
                result_type="project_analyses",
                label="完整项目分析",
                total=project_index.meta.analyzed_sample_size,
                surfaced=project_index.meta.analyzed_sample_size,
                surface_route="/projects",
                presentation="deep",
                note="业务、产品、商业、技术、Claim 与 Evidence 在项目详情分层呈现。",
            ),
            PresentationCoverageEntry(
                result_type="claims",
                label="项目声明",
                total=claim_count,
                surfaced=claim_count,
                surface_route="/projects",
                presentation="research",
                note="声明随所属项目进入证据栏。",
            ),
            PresentationCoverageEntry(
                result_type="evidence",
                label="证据记录",
                total=evidence_count,
                surfaced=evidence_count,
                surface_route="/projects",
                presentation="research",
                note="证据随所属项目和声明提供来源入口。",
            ),
            PresentationCoverageEntry(
                result_type="metric_definitions",
                label="指标定义",
                total=len(research.get("metric_definitions", [])),
                surfaced=len(research.get("metric_definitions", [])),
                surface_route="/analytics/research/metric-definitions",
                presentation="research",
                note="完整分页研究目录。",
            ),
            PresentationCoverageEntry(
                result_type="period_populations",
                label="周期总体",
                total=len(research.get("period_populations", [])),
                surfaced=len(research.get("period_populations", [])),
                surface_route="/analytics/research/period-populations",
                presentation="research",
                note="完整分页研究目录。",
            ),
            PresentationCoverageEntry(
                result_type="observations",
                label="指标观测",
                total=len(research.get("observations", [])),
                surfaced=len(research.get("observations", [])),
                surface_route="/analytics/research/observations",
                presentation="research",
                note=(
                    "Web 公开指标口径、比较与图表；完整观测底表保存在 "
                    "Analytics、DuckDB / Parquet 与 RDS。"
                ),
            ),
            PresentationCoverageEntry(
                result_type="series",
                label="时间序列",
                total=len(research.get("series", [])),
                surfaced=len(research.get("series", [])),
                surface_route="/analytics/research/series",
                presentation="research",
                note="完整分页研究目录。",
            ),
            PresentationCoverageEntry(
                result_type="rolling_windows",
                label="滚动窗口",
                total=len(research.get("rolling_windows", [])),
                surfaced=len(research.get("rolling_windows", [])),
                surface_route="/analytics/research/rolling-windows",
                presentation="research",
                note="完整分页研究目录。",
            ),
            PresentationCoverageEntry(
                result_type="comparisons",
                label="周期比较",
                total=len(research.get("comparisons", [])),
                surfaced=len(research.get("comparisons", [])),
                surface_route="/analytics/research/comparisons",
                presentation="research",
                note="信号详情提供通俗比较，研究目录保留完整对象。",
            ),
            PresentationCoverageEntry(
                result_type="trends",
                label="趋势模型",
                total=len(research.get("trends", [])),
                surfaced=len(research.get("trends", [])),
                surface_route="/analytics/research/trends",
                presentation="research",
                note="信号详情与完整研究目录双入口。",
            ),
            PresentationCoverageEntry(
                result_type="matrices",
                label="关系矩阵",
                total=len(matrix_index),
                surfaced=len(matrix_index),
                surface_route="/analytics/relationships",
                presentation="deep",
                note="所有矩阵及全部单元格均按页可达。",
            ),
            PresentationCoverageEntry(
                result_type="association_rules",
                label="关联规则",
                total=len(association_rules),
                surfaced=len(association_rules),
                surface_route="/analytics/relationships/associations",
                presentation="research",
                note=(
                    "Web 汇总全部规则的维度组合与覆盖规模；完整规则保存在 "
                    "Analytics、DuckDB / Parquet 与 RDS。"
                ),
            ),
            PresentationCoverageEntry(
                result_type="similar_projects",
                label="相似项目关系",
                total=len(analytics_payload.get("similar_projects", [])),
                surfaced=len(analytics_payload.get("similar_projects", [])),
                surface_route="/projects",
                presentation="deep",
                note="相似关系随每个源项目详情呈现。",
            ),
            PresentationCoverageEntry(
                result_type="insight_candidates",
                label="研究信号",
                total=len(research_candidates),
                surfaced=len(research_candidates),
                surface_route="/analytics/trends",
                presentation="main",
                note="全部候选均可进入独立信号详情。",
            ),
            PresentationCoverageEntry(
                result_type="charts",
                label="研究图表",
                total=len(chart_index),
                surfaced=len(chart_index),
                surface_route="/analytics/research/charts",
                presentation="deep",
                note="每张图均保留表格替代路径和项目下钻。",
            ),
            PresentationCoverageEntry(
                result_type="chart_datasets",
                label="图表数据集",
                total=len(chart_dataset_index),
                surfaced=len(chart_dataset_index),
                surface_route="/analytics/research/charts",
                presentation="research",
                note="大数据集按页保留，图表默认只渲染浏览器可读子集。",
            ),
            PresentationCoverageEntry(
                result_type="reports",
                label="正式报告与项目观察",
                total=len(macro_report_summaries) + len(digest_reports),
                surfaced=len(macro_report_summaries) + len(digest_reports),
                surface_route="/reports",
                presentation="main",
                note="已验证宏观报告与确定性项目观察统一进入报告中心。",
            ),
            PresentationCoverageEntry(
                result_type="archived_weekly_reports",
                label="已归档周度报告",
                total=archived_weekly_report_count,
                surfaced=archived_weekly_report_count,
                surface_route="/admin/data-methodology",
                presentation="research",
                note="周度报告退出公共默认产品，但保留在权威存储与管理员研究目录。",
            ),
        ]
        coverage = PresentationCoverageManifest(
            data_version=manifest.data_version,
            generated_at=analytics_payload["meta"]["generated_at"],
            complete=True,
            entries=coverage_entries,
        )
        _write_compact_json(
            temporary_directory / "presentation-coverage.json",
            coverage.model_dump(mode="json"),
        )
        coverage_summary = PresentationCoverageSummary(
            data_version=coverage.data_version,
            generated_at=coverage.generated_at,
            complete=coverage.complete,
            result_type_count=len(coverage.entries),
            total=sum(entry.total for entry in coverage.entries),
            surfaced=sum(entry.surfaced for entry in coverage.entries),
        )
        _write_compact_json(
            temporary_directory / "presentation-coverage-summary.json",
            coverage_summary.model_dump(mode="json"),
        )
        published_manifest = _build_manifest(
            temporary_directory,
            manifest.data_version,
        )
        initial_documents = {
            "overview.json",
            "reports.json",
            "projects/index.json",
            "analytics/overview.json",
            "analytics/trends.json",
            "analytics/landscape.json",
            "presentation.json",
            "presentation-coverage-summary.json",
            "analytics/signals/index.json",
            "analytics/matrices/index.json",
            "analytics/associations/index.json",
            "analytics/charts/index.json",
            "analytics/chart-datasets/index.json",
            "macro-reports/index.json",
            "research/index.json",
        }
        for item in published_manifest.files:
            path_parts = Path(item.path).parts
            if item.path in BROWSER_FORBIDDEN_DOCUMENTS or any(
                part in BROWSER_FORBIDDEN_PATH_PARTS for part in path_parts
            ):
                raise ValueError(f"forbidden browser document: {item.path}")
            if item.byte_count > BROWSER_MAX_DOCUMENT_BYTES:
                raise ValueError(
                    f"browser document exceeds {BROWSER_MAX_DOCUMENT_BYTES} bytes: {item.path}"
                )
            document = json.loads((temporary_directory / item.path).read_text(encoding="utf-8"))
            if _contains_forbidden_browser_material(document):
                raise ValueError(
                    f"browser document contains forbidden analytics material: {item.path}"
                )
            if (
                item.path in initial_documents
                and item.byte_count > BROWSER_INITIAL_DOCUMENT_MAX_BYTES
            ):
                raise ValueError(
                    "initial browser document exceeds "
                    f"{BROWSER_INITIAL_DOCUMENT_MAX_BYTES} bytes: {item.path}"
                )
        _write_compact_json(
            temporary_directory / "manifest.json",
            published_manifest.model_dump(mode="json"),
        )
        public_data_root.mkdir(parents=True, exist_ok=True)
        if version_directory.exists():
            version_directory.rename(previous)
        _promote_staged_directory(temporary_directory, version_directory)
        promoted = True
        _validate_serving_manifest(version_directory, published_manifest)
        _write_current_version(
            serving_root=public_data_root,
            data_version=manifest.data_version,
        )
    except Exception:
        shutil.rmtree(temporary_directory, ignore_errors=True)
        if promoted:
            shutil.rmtree(version_directory, ignore_errors=True)
        if previous.exists():
            previous.rename(version_directory)
        raise

    if previous.exists():
        shutil.rmtree(previous)
    _prune_obsolete_frontend_versions(
        public_data_root=public_data_root,
        current_data_version=manifest.data_version,
    )
    return published_manifest_path


def build_serving_bundle(
    *,
    parsed_snapshot_path: Path,
    analysis_root: Path,
    serving_root: Path,
    taxonomy_version: str,
    quality_policy: QualityPolicy,
    link_health_snapshot_path: Path | None = None,
    identity_review_path: Path | None = None,
) -> Path:
    parsed_snapshot = ParsedSourceSnapshot.model_validate_json(
        parsed_snapshot_path.read_text(encoding="utf-8")
    )
    link_health_snapshot = (
        LinkHealthSnapshot.model_validate_json(
            link_health_snapshot_path.read_text(encoding="utf-8")
        )
        if link_health_snapshot_path is not None and link_health_snapshot_path.is_file()
        else None
    )
    identity_review = (
        IdentityReviewReport.model_validate_json(identity_review_path.read_text(encoding="utf-8"))
        if identity_review_path is not None and identity_review_path.is_file()
        else None
    )
    if link_health_snapshot is not None and not link_health_snapshot_matches_source(
        snapshot=link_health_snapshot,
        parsed_snapshot=parsed_snapshot,
    ):
        raise ValueError("link health snapshot does not match the parsed source snapshot")
    if identity_review is not None and not identity_review_matches_source(
        report=identity_review,
        parsed_snapshot=parsed_snapshot,
    ):
        raise ValueError("identity review does not match the parsed source snapshot")
    dataset = build_canonical_dataset(
        parsed_snapshot=parsed_snapshot,
        analysis_root=analysis_root,
        taxonomy_version=taxonomy_version,
        quality_policy=quality_policy,
        link_health_snapshot=link_health_snapshot,
        identity_review=identity_review,
    )
    manifest_path = reuse_current_snapshot(
        serving_root, dataset.data_version, validate_serving_bundle
    )
    if manifest_path is not None:
        return manifest_path

    serving_root.mkdir(parents=True, exist_ok=True)
    temporary_directory = Path(tempfile.mkdtemp(prefix=".staging-", dir=serving_root))
    try:
        meta = _serving_meta(dataset)
        overview = _overview(dataset)
        reports = _reports(dataset, quality_policy)
        analysis_health = _analysis_health(
            dataset,
            analysis_root=analysis_root,
            quality_policy=quality_policy,
        )
        data_health = _data_health(
            dataset=dataset,
            parsed_snapshot=parsed_snapshot,
            link_health_snapshot=link_health_snapshot,
            identity_review=identity_review,
        )
        analytics = build_analytics_payload(
            dataset=dataset,
            guardrails=quality_policy.trend_guardrails,
            limitations=meta.limitations,
        )
        version_history = _version_history(
            overview=overview,
            analysis_health=analysis_health,
            data_health=data_health,
        )
        similarities_by_project: dict[str, list[SimilarProject]] = defaultdict(list)
        for similarity in analytics.similar_projects:
            similarities_by_project[similarity.project_id].append(similarity)
        project_names = {project.project_id: project.project_name for project in dataset.projects}
        project_items = [_project_list_item(project) for project in dataset.projects]
        _write_json(
            temporary_directory / "canonical.json",
            dataset.model_dump(mode="json"),
        )
        _write_json(
            temporary_directory / "overview.json",
            overview.model_dump(mode="json"),
        )
        _write_json(
            temporary_directory / "projects.json",
            ProjectIndexPayload(
                meta=meta,
                projects=project_items,
            ).model_dump(mode="json", exclude_none=True),
        )
        _write_compact_json(
            temporary_directory / "analytics.json",
            analytics.model_dump(mode="json"),
        )
        _write_json(
            temporary_directory / "reports.json",
            reports.model_dump(mode="json"),
        )
        _write_json(
            temporary_directory / "analysis-health.json",
            analysis_health.model_dump(mode="json"),
        )
        _write_json(
            temporary_directory / "data-health.json",
            data_health.model_dump(mode="json"),
        )
        _write_json(
            temporary_directory / "version-history.json",
            version_history.model_dump(mode="json"),
        )
        for project in dataset.projects:
            _write_json(
                temporary_directory / "projects" / f"{project.project_id}.json",
                ProjectDetailPayload(
                    meta=meta,
                    project=project,
                    similar_projects=[
                        ProjectDetailSimilarity(
                            **similarity.model_dump(mode="python"),
                            similar_project_name=project_names[similarity.similar_project_id],
                        )
                        for similarity in similarities_by_project[project.project_id]
                    ],
                ).model_dump(mode="json"),
            )
        manifest = _build_manifest(temporary_directory, dataset.data_version)
        _write_json(
            temporary_directory / "manifest.json",
            manifest.model_dump(mode="json"),
        )
        _validate_serving_manifest(temporary_directory, manifest)
        return promote_current_snapshot(serving_root, temporary_directory, dataset.data_version)
    finally:
        shutil.rmtree(temporary_directory, ignore_errors=True)

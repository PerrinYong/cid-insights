from __future__ import annotations

import hashlib
import json
import re
import shutil
import tempfile
from calendar import monthrange
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from cid_insights.analysis_provenance import model_meets_minimum_family
from cid_insights.contracts.macro import (
    MacroAgentRun,
    MacroEvidenceMap,
    MacroInputDocument,
    MacroInsightBundle,
    MacroInsightJob,
    MacroInsightReport,
    MacroReportType,
    MacroStatisticReference,
)
from cid_insights.contracts.serving import ServingManifest
from cid_insights.model_policy import MACRO_INSIGHT_MODEL_POLICY

MACRO_AGENT_OUTPUT_FILENAMES = (
    "macro-insight.json",
    "metric-evidence-map.json",
    "agent-run.json",
)
MACRO_OUTPUT_FILENAMES = (*MACRO_AGENT_OUTPUT_FILENAMES, "macro-report.md")
MACRO_JOB_FILENAME = "macro-insight-job.json"
MACRO_PROMPT_VERSION = "macro-insight-2.8"
MACRO_REPORT_SCHEMA_VERSION = "2.1"
_TYPED_REFERENCE = re.compile(
    r"\{\{(metric|matrix|insight_candidate|comparison|rolling_window|trend|chart):([^:}]+):([^}]+)\}\}"
)
_CAUSAL_LANGUAGE = re.compile(r"导致|造成|驱动|证明|because of|caused by", re.IGNORECASE)
_UPWARD_LANGUAGE = re.compile(r"上升|增加|增长|提高|increas|grow", re.IGNORECASE)
_DOWNWARD_LANGUAGE = re.compile(r"下降|减少|降低|declin|decreas|drop", re.IGNORECASE)
_DIRECTIONAL_FIELDS = {
    "share_change_pp",
    "absolute_change",
    "count_change",
    "slope_per_period",
    "adjusted_slope",
    "unadjusted_slope",
}


def _sha256_bytes(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def _load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _collect_values(document: Any, field_name: str) -> set[str]:
    values: set[str] = set()
    if isinstance(document, dict):
        value = document.get(field_name)
        if isinstance(value, str):
            values.add(value)
        elif isinstance(value, list):
            values.update(item for item in value if isinstance(item, str))
        for nested_value in document.values():
            values.update(_collect_values(nested_value, field_name))
    elif isinstance(document, list):
        for item in document:
            values.update(_collect_values(item, field_name))
    return values


def _derive_period(
    *,
    report_type: MacroReportType,
    generated_on: date,
    period_start: date | None,
    period_end: date | None,
) -> tuple[date, date]:
    if period_end is not None:
        end = period_end
    elif report_type == "weekly":
        end = generated_on - timedelta(days=generated_on.weekday() + 1)
    elif report_type == "monthly":
        end = generated_on.replace(day=1) - timedelta(days=1)
    else:
        end = generated_on
    if period_start is not None:
        return period_start, end
    if report_type == "weekly":
        return end - timedelta(days=6), end
    if report_type == "monthly":
        return end.replace(day=1), end
    if report_type == "quarterly":
        quarter_start_month = ((end.month - 1) // 3) * 3 + 1
        return end.replace(month=quarter_start_month, day=1), end
    if report_type == "trend":
        return end - timedelta(days=364), end
    raise ValueError("topic reports require an explicit period_start")


def _stable_macro_ids(
    *,
    data_version: str,
    report_type: str,
    period_start: date,
    period_end: date,
    topic: str | None,
    analytics_run_id: str,
) -> tuple[str, str]:
    identity = "|".join(
        (
            data_version,
            report_type,
            period_start.isoformat(),
            period_end.isoformat(),
            topic or "",
            analytics_run_id,
            MACRO_PROMPT_VERSION,
            MACRO_REPORT_SCHEMA_VERSION,
        )
    )
    digest = hashlib.sha256(identity.encode("utf-8")).hexdigest()[:20]
    return f"macro-job-{digest}", f"macro-report-{digest}"


def prepare_macro_insight_job(
    *,
    repository_root: Path,
    serving_manifest_path: Path,
    output_root: Path,
    report_type: MacroReportType,
    period_start: date | None = None,
    period_end: date | None = None,
    topic: str | None = None,
    triggered_via: str = "pipeline_cli",
    requested_at: datetime | None = None,
) -> Path:
    repository_root = repository_root.resolve()
    serving_manifest_path = serving_manifest_path.resolve()
    manifest = ServingManifest.model_validate_json(
        serving_manifest_path.read_text(encoding="utf-8")
    )
    manifest_directory = serving_manifest_path.parent
    manifest_files = {item.path: item for item in manifest.files}

    input_documents: list[MacroInputDocument] = []
    documents: dict[str, Any] = {}
    for document_type, filename in (
        ("analytics", "analytics.json"),
        ("overview", "overview.json"),
        ("reports", "reports.json"),
    ):
        manifest_file = manifest_files.get(filename)
        if manifest_file is None:
            if document_type == "reports":
                continue
            raise ValueError(f"serving manifest is missing required file: {filename}")
        document_path = manifest_directory / filename
        content = document_path.read_bytes()
        if len(content) != manifest_file.byte_count:
            raise ValueError(f"{filename} byte_count differs from the serving manifest")
        if _sha256_bytes(content) != manifest_file.sha256:
            raise ValueError(f"{filename} checksum differs from the serving manifest")
        try:
            relative_path = document_path.relative_to(repository_root).as_posix()
        except ValueError as error:
            raise ValueError("serving inputs must be inside the repository") from error
        input_documents.append(
            MacroInputDocument(
                document_type=document_type,
                relative_path=relative_path,
                sha256=manifest_file.sha256,
                byte_count=manifest_file.byte_count,
            )
        )
        documents[document_type] = json.loads(content)

    analytics_meta = documents["analytics"].get("meta", {})
    research = documents["analytics"].get("research")
    if not isinstance(research, dict) or research.get("schema_version") != "2.0":
        raise ValueError("Macro Insight V2 requires Research Analytics 2.0 input")
    if report_type == "trend":
        closed_periods = [
            population["period"]
            for population in research.get("period_populations", [])
            if population["period"]["grain"] == "calendar_month"
            and population["period"]["status"] == "closed"
        ]
        if closed_periods:
            period_start = period_start or min(
                date.fromisoformat(period["start"]) for period in closed_periods
            )
            period_end = period_end or max(
                date.fromisoformat(period["end"]) for period in closed_periods
            )
    generated_on = manifest.generated_at.date()
    resolved_start, resolved_end = _derive_period(
        report_type=report_type,
        generated_on=generated_on,
        period_start=period_start,
        period_end=period_end,
    )
    research_run = research.get("run", {})
    macro_job_id, report_id = _stable_macro_ids(
        data_version=manifest.data_version,
        report_type=report_type,
        period_start=resolved_start,
        period_end=resolved_end,
        topic=topic,
        analytics_run_id=str(research_run["analytics_run_id"]),
    )
    report_candidates = sorted(
        research.get("insight_candidates", []),
        key=lambda item: (
            {"strong": 0, "moderate": 1, "watch": 2, "insufficient": 3}.get(
                item.get("evidence_grade"), 4
            ),
            item.get("insight_id", ""),
        ),
    )[:50]
    report_metric_ids = {
        item.get("metric_id") for item in report_candidates if item.get("metric_id")
    }
    report_observations = [
        observation
        for observation in research.get("observations", [])
        if report_type in {"weekly", "monthly"}
        and observation["period"]["grain"]
        == ("iso_week" if report_type == "weekly" else "calendar_month")
        and date.fromisoformat(observation["period"]["start"]) <= resolved_end
        and date.fromisoformat(observation["period"]["end"]) >= resolved_start
    ]
    compact_matrices = []
    for matrix in research.get("matrices", []):
        cells = sorted(
            matrix.get("cells", []),
            key=lambda cell: (
                -cell.get("count", 0),
                -cell.get("lift", 0),
                cell.get("x_value", ""),
                cell.get("y_value", ""),
            ),
        )[:20]
        compact_matrices.append(
            {
                **{key: value for key, value in matrix.items() if key != "cells"},
                "cells": [
                    {key: value for key, value in cell.items() if key != "project_ids"}
                    for cell in cells
                ],
            }
        )
    frozen_analytics = {
        "meta": analytics_meta,
        "research": {
            "schema_version": research.get("schema_version"),
            "run": research.get("run"),
            "temporal_semantics": research.get("temporal_semantics"),
            "period_populations": [
                population
                for population in research.get("period_populations", [])
                if date.fromisoformat(population["period"]["start"]) <= resolved_end
                and date.fromisoformat(population["period"]["end"]) >= resolved_start
            ],
            "observations": report_observations,
            "rolling_windows": [
                item
                for item in research.get("rolling_windows", [])
                if report_type == "trend" or item.get("metric_id") in report_metric_ids
            ],
            "comparisons": [
                item
                for item in research.get("comparisons", [])
                if item.get("material_effect")
                and (report_type == "trend" or item.get("metric_id") in report_metric_ids)
            ],
            "trends": [
                item
                for item in research.get("trends", [])
                if item.get("evidence_grade") != "insufficient"
                and (report_type == "trend" or item.get("metric_id") in report_metric_ids)
            ],
            "matrices": compact_matrices,
            "insight_candidates": report_candidates,
            "chart_specs": [
                item
                for item in research.get("chart_specs", [])
                if item.get("family") in {"forest", "matrix"}
                or bool(set(item.get("metric_ids", [])) & report_metric_ids)
            ],
            "known_limitations": research.get("known_limitations", []),
        },
    }
    frozen_content = (
        json.dumps(frozen_analytics, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
        + "\n"
    ).encode("utf-8")
    frozen_path = output_root.resolve() / macro_job_id / "input" / "research-pack.json"
    frozen_path.parent.mkdir(parents=True, exist_ok=True)
    if frozen_path.is_file() and frozen_path.read_bytes() != frozen_content:
        raise ValueError(f"macro research pack already differs: {macro_job_id}")
    frozen_path.write_bytes(frozen_content)
    input_documents = [
        document for document in input_documents if document.document_type != "analytics"
    ]
    input_documents.insert(
        0,
        MacroInputDocument(
            document_type="analytics",
            relative_path=frozen_path.relative_to(repository_root).as_posix(),
            sha256=_sha256_bytes(frozen_content),
            byte_count=len(frozen_content),
        ),
    )
    documents["analytics"] = frozen_analytics
    frozen_research = frozen_analytics["research"]
    output_directory = (output_root / macro_job_id / "output").resolve()
    try:
        relative_output_directory = output_directory.relative_to(repository_root).as_posix()
    except ValueError as error:
        raise ValueError("macro output root must be inside the repository") from error

    all_documents = list(documents.values())
    job = MacroInsightJob(
        schema_version="2.0",
        macro_job_id=macro_job_id,
        report_id=report_id,
        report_type=report_type,
        data_version=manifest.data_version,
        period_start=resolved_start,
        period_end=resolved_end,
        topic=topic,
        prompt_version=MACRO_PROMPT_VERSION,
        report_schema_version=MACRO_REPORT_SCHEMA_VERSION,
        taxonomy_version=str(analytics_meta.get("taxonomy_version", "unknown")),
        quality_policy_version=str(analytics_meta.get("quality_policy_version", "unknown")),
        input_documents=input_documents,
        allowed_metric_ids=sorted(
            {
                value
                for document in all_documents
                for value in _collect_values(document, "metric_id")
            }
        ),
        allowed_matrix_ids=sorted(
            {
                value
                for document in all_documents
                for value in _collect_values(document, "matrix_id")
            }
        ),
        allowed_insight_candidate_ids=sorted(
            {
                value
                for document in all_documents
                for value in _collect_values(document, "insight_id")
            }
        ),
        allowed_project_ids=sorted(
            {
                value
                for document in all_documents
                for field_name in ("project_id", "project_ids")
                for value in _collect_values(document, field_name)
            }
            | {
                value
                for document in all_documents
                for value in _collect_values(document, "similar_project_id")
            }
            | {
                value
                for item in report_candidates
                for value in item.get("representative_project_ids", [])
            }
        ),
        analytics_run_id=str(research_run["analytics_run_id"]),
        allowed_comparison_ids=sorted(
            _collect_values(frozen_research.get("comparisons", []), "comparison_id")
        ),
        allowed_rolling_window_ids=sorted(
            _collect_values(frozen_research.get("rolling_windows", []), "rolling_window_id")
        ),
        allowed_trend_ids=sorted(_collect_values(frozen_research.get("trends", []), "trend_id")),
        allowed_chart_ids=sorted(
            _collect_values(frozen_research.get("chart_specs", []), "chart_id")
        ),
        representative_project_sets=[
            {
                "insight_id": item.get("insight_id"),
                "project_ids": item.get("representative_project_ids", []),
            }
            for item in frozen_research.get("insight_candidates", [])
            if isinstance(item, dict)
        ],
        quality_summary={
            "sample_size": analytics_meta.get("sample_size"),
            "analyzed_sample_size": analytics_meta.get("analyzed_sample_size"),
            "analysis_coverage": (
                analytics_meta.get("analyzed_sample_size", 0) / analytics_meta.get("sample_size", 1)
                if analytics_meta.get("sample_size", 0)
                else 0.0
            ),
            "strong_trend_count": sum(
                item.get("evidence_grade") == "strong"
                for item in frozen_research.get("trends", [])
                if isinstance(item, dict)
            ),
        },
        methodology={
            "time_basis": research.get("temporal_semantics", {}).get("primary_time_basis"),
            "metric_registry_version": research_run.get("metric_registry_version"),
            "statistical_method_version": research_run.get("statistical_method_version"),
            "claim_policy": [
                "LLM 不重新计算或修改统计数字。",
                "所有数字通过 typed metric reference 由程序解析。",
                "统计观察、解释、假设和行动含义必须明确区分。",
            ],
        },
        known_limitations=list(frozen_research.get("known_limitations", [])),
        output_directory=relative_output_directory,
        triggered_via=triggered_via,
        requested_at=requested_at or datetime.now(timezone.utc),
        required_model=MACRO_INSIGHT_MODEL_POLICY.model,
        required_reasoning_effort=MACRO_INSIGHT_MODEL_POLICY.reasoning_effort,
        required_service_tier=MACRO_INSIGHT_MODEL_POLICY.service_tier,
    )
    job_directory = output_root.resolve() / macro_job_id
    job_path = job_directory / MACRO_JOB_FILENAME
    serialized = job.model_dump_json(indent=2) + "\n"
    if job_path.is_file():
        existing = MacroInsightJob.model_validate_json(job_path.read_text(encoding="utf-8"))
        comparable_existing = existing.model_copy(
            update={
                "requested_at": job.requested_at,
                "triggered_via": job.triggered_via,
            }
        )
        if comparable_existing != job:
            raise ValueError(f"macro job already exists with different inputs: {macro_job_id}")
    else:
        job_directory.mkdir(parents=True, exist_ok=True)
        job_path.write_text(serialized, encoding="utf-8")
    output_directory.mkdir(parents=True, exist_ok=True)
    return job_path


def load_macro_insight_bundle(*, job_path: Path, output_directory: Path) -> MacroInsightBundle:
    job = MacroInsightJob.model_validate_json(job_path.read_text(encoding="utf-8"))
    report_path = output_directory / "macro-insight.json"
    evidence_path = output_directory / "metric-evidence-map.json"
    run_path = output_directory / "agent-run.json"
    required_paths = [report_path, evidence_path, run_path]
    markdown_path = output_directory / "macro-report.md"
    if job.schema_version != "2.0":
        required_paths.append(markdown_path)
    for path in required_paths:
        if not path.is_file():
            raise FileNotFoundError(f"macro Insight output is missing: {path.name}")
    bundle = MacroInsightBundle(
        job=job,
        report=MacroInsightReport.model_validate_json(report_path.read_text(encoding="utf-8")),
        evidence=MacroEvidenceMap.model_validate_json(evidence_path.read_text(encoding="utf-8")),
        run=MacroAgentRun.model_validate_json(run_path.read_text(encoding="utf-8")),
    )
    if markdown_path.is_file():
        markdown = markdown_path.read_text(encoding="utf-8").strip()
        if not markdown or not markdown.startswith("# "):
            raise ValueError("macro-report.md must be non-empty and start with a level-one title")
        if markdown.splitlines()[0] != f"# {bundle.report.title}":
            raise ValueError("macro-report.md title must match macro-insight.json")
    return bundle


def _find_source_object(
    document: Any,
    reference: MacroStatisticReference,
) -> dict[str, Any] | None:
    id_field = {
        "metric": "metric_id",
        "matrix": "matrix_id",
        "insight_candidate": "insight_id",
        "comparison": "comparison_id",
        "rolling_window": "rolling_window_id",
        "trend": "trend_id",
        "chart": "chart_id",
    }[reference.source_kind]
    if isinstance(document, dict):
        if document.get(id_field) == reference.source_id:
            try:
                _resolve_field_path(document, reference.field_path)
            except ValueError:
                pass
            else:
                return document
        for value in document.values():
            match = _find_source_object(value, reference)
            if match is not None:
                return match
    elif isinstance(document, list):
        for item in document:
            match = _find_source_object(item, reference)
            if match is not None:
                return match
    return None


def _resolve_field_path(source_object: Any, field_path: str) -> Any:
    value = source_object
    for component in field_path.split("."):
        if isinstance(value, dict) and component in value:
            value = value[component]
        elif isinstance(value, list) and component.isdigit():
            value = value[int(component)]
        else:
            raise ValueError(f"cannot resolve macro statistic field path: {field_path}")
    return value


def _scalar_values_equal(actual: Any, observed: Any) -> bool:
    if isinstance(actual, bool) or isinstance(observed, bool):
        return actual is observed
    if isinstance(actual, (int, float)) and isinstance(observed, (int, float)):
        return abs(float(actual) - float(observed)) <= 1e-9
    return actual == observed


def _format_statistic(value: Any, field_path: str) -> str:
    if isinstance(value, bool):
        return "是" if value else "否"
    if isinstance(value, int):
        return f"{value:,}"
    if isinstance(value, float):
        leaf = field_path.rsplit(".", 1)[-1]
        if (
            leaf in {"share", "coverage", "value"}
            or leaf.endswith("_share")
            or leaf.endswith("_coverage")
        ):
            return f"{value:.1%}"
        if leaf.endswith("_pp"):
            return f"{value:+.1f} 个百分点"
        if leaf in {"p_value", "q_value"}:
            return f"{value:.3g}"
        return f"{value:.3g}"
    return str(value)


def _compile_claim_statement(
    *,
    claim: Any,
    references_by_source: dict[tuple[str, str, str], MacroStatisticReference],
) -> str:
    template = claim.statement_template or claim.statement
    if template is None:
        raise ValueError(f"macro claim has no statement template: {claim.claim_id}")

    def replace(match: re.Match[str]) -> str:
        source_kind, source_id, field_path = match.groups()
        reference = references_by_source.get((source_kind, source_id, field_path))
        if reference is None:
            raise ValueError(
                f"typed statistic reference is not mapped for {claim.claim_id}: {match.group(0)}"
            )
        return _format_statistic(reference.observed_value, reference.field_path)

    compiled = _TYPED_REFERENCE.sub(replace, template)
    if "{{" in compiled or "}}" in compiled:
        raise ValueError(f"unresolved typed statistic reference in {claim.claim_id}")
    return compiled


def _report_claims(report: MacroInsightReport) -> list[Any]:
    return [
        *report.business_findings,
        *report.technology_findings,
        *report.social_findings,
        *report.cross_perspective_findings,
        *report.watch_signals,
        *report.counterevidence,
    ]


def _compile_report(bundle: MacroInsightBundle) -> MacroInsightReport:
    references_by_source = {
        (item.source_kind, item.source_id, item.field_path): item
        for item in bundle.evidence.statistics
    }

    def compile_claims(claims: list[Any]) -> list[Any]:
        return [
            claim.model_copy(
                update={
                    "statement": _compile_claim_statement(
                        claim=claim, references_by_source=references_by_source
                    )
                }
            )
            for claim in claims
        ]

    return bundle.report.model_copy(
        update={
            "business_findings": compile_claims(bundle.report.business_findings),
            "technology_findings": compile_claims(bundle.report.technology_findings),
            "social_findings": compile_claims(bundle.report.social_findings),
            "cross_perspective_findings": compile_claims(bundle.report.cross_perspective_findings),
            "watch_signals": compile_claims(bundle.report.watch_signals),
            "counterevidence": compile_claims(bundle.report.counterevidence),
        }
    )


def render_macro_report(report: MacroInsightReport) -> str:
    sections = [
        ("业务、产品与商业模式", report.business_findings),
        ("技术实现与技术栈", report.technology_findings),
        ("社会需求与用户任务", report.social_findings),
        ("跨视角模式", report.cross_perspective_findings),
        ("后续观察信号", report.watch_signals),
        ("反证与替代解释", report.counterevidence),
    ]
    lines = [f"# {report.title}", "", "## 执行摘要", "", report.executive_summary]
    if report.data_health_summary:
        lines.extend(("", "## 数据健康", "", report.data_health_summary))
    for title, claims in sections:
        if not claims:
            continue
        lines.extend(("", f"## {title}", ""))
        for claim in claims:
            lines.extend(
                (
                    f"### {claim.headline}",
                    "",
                    claim.statement or "",
                    "",
                    f"证据等级：{claim.evidence_grade or '未分级'}。",
                )
            )
            caveats = [*claim.alternative_explanations, *claim.limitations, *claim.caveats]
            if caveats:
                lines.extend(("", "限制与替代解释："))
                lines.extend(f"- {item}" for item in caveats)
    if report.what_to_watch_next:
        lines.extend(("", "## 下一周期观察", ""))
        lines.extend(f"- {item}" for item in report.what_to_watch_next)
    lines.extend(("", "## 数据范围与限制", ""))
    lines.extend(f"- {item}" for item in report.limitations)
    return "\n".join(lines).rstrip() + "\n"


def validate_macro_insight_bundle(
    *,
    repository_root: Path,
    job_path: Path,
    output_directory: Path,
) -> MacroInsightBundle:
    repository_root = repository_root.resolve()
    bundle = load_macro_insight_bundle(
        job_path=job_path,
        output_directory=output_directory,
    )
    if not model_meets_minimum_family(bundle.run.model, "gpt-5.6"):
        raise ValueError("macro Insight model must be GPT-5.6 or later")
    if bundle.run.status != "success":
        raise ValueError("only successful macro Agent runs can be promoted")
    if bundle.report.validation_status != "pending_validation":
        raise ValueError("Agent-produced macro reports must await deterministic validation")
    if not (bundle.run.started_at <= bundle.report.generated_at <= bundle.run.completed_at):
        raise ValueError("macro report generated_at must fall within the Agent run")
    source_documents: dict[str, Any] = {}
    for input_document in bundle.job.input_documents:
        document_path = repository_root / input_document.relative_path
        # Jobs frozen before the layout migration still carry a versioned path.
        # The original digest and byte count remain mandatory, even on fallback.
        legacy_root = repository_root / "data/serving" / bundle.job.data_version
        if (
            not document_path.exists()
            and document_path.parent == legacy_root
            and document_path.name in {"overview.json", "reports.json", "analytics.json"}
        ):
            document_path = legacy_root.parent / "current" / document_path.name
        content = document_path.read_bytes()
        if len(content) != input_document.byte_count:
            raise ValueError(f"macro input byte_count changed: {input_document.relative_path}")
        if _sha256_bytes(content) != input_document.sha256:
            raise ValueError(f"macro input checksum changed: {input_document.relative_path}")
        source_documents[input_document.document_type] = json.loads(content)

    references_by_id = {
        reference.statistic_reference_id: reference for reference in bundle.evidence.statistics
    }
    claims_by_id = {claim.claim_id: claim for claim in _report_claims(bundle.report)}
    for reference in bundle.evidence.statistics:
        document = source_documents.get(reference.source_document_type)
        if document is None:
            raise ValueError(
                f"macro statistic references an unavailable document: "
                f"{reference.source_document_type}"
            )
        source_object = _find_source_object(document, reference)
        if source_object is None:
            raise ValueError(f"macro statistic source does not resolve: {reference.source_id}")
        actual_value = _resolve_field_path(source_object, reference.field_path)
        if isinstance(actual_value, (dict, list)):
            raise ValueError("macro statistic references must resolve to scalar values")
        if not _scalar_values_equal(actual_value, reference.observed_value):
            raise ValueError(
                f"macro statistic value differs from source: {reference.statistic_reference_id}"
            )

    for claim_evidence in bundle.evidence.claims:
        claim = claims_by_id[claim_evidence.claim_id]
        declared_source_ids = {
            *claim.metric_ids,
            *claim.matrix_ids,
            *claim.insight_candidate_ids,
            *claim.comparison_ids,
            *claim.rolling_window_ids,
            *claim.trend_ids,
            *claim.chart_ids,
        }
        mapped_source_ids = {
            references_by_id[reference_id].source_id
            for reference_id in claim_evidence.statistic_reference_ids
        }
        if not mapped_source_ids <= declared_source_ids:
            raise ValueError(f"macro claim evidence is not declared by {claim_evidence.claim_id}")
        if not set(claim_evidence.project_ids) <= set(claim.project_ids):
            raise ValueError(
                f"macro claim evidence adds undeclared projects to {claim_evidence.claim_id}"
            )
    referenced_statistic_ids = {
        reference_id
        for claim_evidence in bundle.evidence.claims
        for reference_id in claim_evidence.statistic_reference_ids
    }
    if referenced_statistic_ids != set(references_by_id):
        raise ValueError("every macro statistic reference must support a report claim")
    if bundle.job.schema_version == "2.0":
        if (
            bundle.job.analytics_run_id
            != source_documents["analytics"]["research"]["run"]["analytics_run_id"]
        ):
            raise ValueError("macro job analytics_run_id differs from frozen analytics input")
        for claim in _report_claims(bundle.report):
            template = claim.statement_template or ""
            if _CAUSAL_LANGUAGE.search(template) and not claim.external_evidence_ids:
                raise ValueError(
                    f"unsupported causal language in closed-book claim: {claim.claim_id}"
                )
            if any(term in template for term in ("显著上升", "强趋势", "明确趋势")) and (
                claim.evidence_grade != "strong"
            ):
                raise ValueError(
                    f"strong trend language requires strong evidence: {claim.claim_id}"
                )
            claim_evidence = next(
                item for item in bundle.evidence.claims if item.claim_id == claim.claim_id
            )
            directional_values = [
                float(references_by_id[reference_id].observed_value)
                for reference_id in claim_evidence.statistic_reference_ids
                if references_by_id[reference_id].field_path.split(".")[-1] in _DIRECTIONAL_FIELDS
                and isinstance(references_by_id[reference_id].observed_value, (int, float))
            ]
            if _UPWARD_LANGUAGE.search(template) and any(value < 0 for value in directional_values):
                raise ValueError(
                    f"upward language contradicts referenced direction: {claim.claim_id}"
                )
            if _DOWNWARD_LANGUAGE.search(template) and any(
                value > 0 for value in directional_values
            ):
                raise ValueError(
                    f"downward language contradicts referenced direction: {claim.claim_id}"
                )
        compiled_report = _compile_report(bundle)
        return bundle.model_copy(update={"report": compiled_report})
    return bundle


def macro_scope_key(
    report_type: str, period_start: date | None, period_end: date | None, topic: str | None
) -> str:
    """A rolling report keeps its slot when its cutoff, input version or report ID changes."""
    if report_type == "topic":
        # Topics are free text, not trusted filesystem names.
        return "topic-" + _sha256_bytes((topic or "").encode("utf-8"))[:20]
    if report_type == "trend" and period_start and period_end:
        if period_start.weekday() == 0 and period_end - period_start == timedelta(days=55):
            return "trend-8w"
        months = (period_end.year - period_start.year) * 12 + period_end.month - period_start.month
        if (
            period_start.day == 1
            and months == 5
            and period_end.day == monthrange(period_end.year, period_end.month)[1]
        ):
            return "trend-6m"
    return report_type


def macro_report_slot(report: MacroInsightReport) -> str:
    return macro_scope_key(report.report_type, report.period_start, report.period_end, report.topic)


def _validated_macro_reports(root: Path) -> dict[Path, MacroInsightReport]:
    reports = {}
    for path in sorted(root.glob("*/macro-insight.json")):
        if path.parent.is_symlink() or path.parent.is_junction():
            raise ValueError(f"macro report directory must not be a link: {path.parent}")
        payload = _load_json(path)
        if payload.get("validation_status") == "validated":
            reports[path.parent] = MacroInsightReport.model_validate(payload)
    return reports


def _report_order(report: MacroInsightReport) -> tuple[date, datetime, str]:
    return report.period_end, report.generated_at, report.report_id


def current_macro_directories(root: Path) -> dict[str, Path]:
    """Read both historical report-ID directories and current per-scope directories."""
    reports = _validated_macro_reports(root)
    current: dict[str, Path] = {}
    for directory, report in reports.items():
        slot = macro_report_slot(report)
        previous = current.get(slot)
        if previous is None or (_report_order(report), directory.name == slot) > (
            _report_order(reports[previous]),
            previous.name == slot,
        ):
            current[slot] = directory
    return current


def _preserve_research_pack(directory: Path, job_file: Path, pack: Path) -> None:
    """Keep the frozen statistics with the report when the workspace is retired."""
    target = directory / "research-pack.json"
    if not pack.exists() and not target.exists():
        return  # Legacy reports do not always have a frozen research pack.
    job = MacroInsightJob.model_validate_json(job_file.read_bytes())
    expected = next(doc for doc in job.input_documents if doc.document_type == "analytics")
    source = target if target.exists() else pack
    if source.is_symlink() or _sha256_bytes(source.read_bytes()) != expected.sha256:
        raise ValueError(f"frozen research pack checksum mismatch: {source}")
    if not target.exists():
        try:
            target.hardlink_to(pack)
        except OSError:
            with pack.open("rb") as src, target.open("xb") as dst:
                shutil.copyfileobj(src, dst)


def migrate_macro_directories(root: Path) -> dict[str, Path]:
    """Rename only the current legacy objects; never overwrite or prune during migration."""
    migrated = {}
    for slot, directory in current_macro_directories(root).items():
        job_id = _load_json(directory / "macro-insight.json")["macro_job_id"]
        pack = root.parent / "macro-runs" / job_id / "input/research-pack.json"
        _preserve_research_pack(directory, directory / MACRO_JOB_FILENAME, pack)
        destination = root / slot
        if destination.exists() or destination.is_symlink():
            continue
        if directory.name == _load_json(directory / "macro-insight.json")["report_id"]:
            directory.rename(destination)
            migrated[slot] = destination
    return migrated


def _install_macro_directory(destination: Path, content: dict[str, bytes]) -> None:
    # Keep staging and rollback paths outside the scanned reports root.
    destination.parent.mkdir(parents=True, exist_ok=True)
    workspace = Path(tempfile.mkdtemp(prefix=".macro-", dir=destination.parent.parent))
    staged, previous = workspace / "staged", workspace / "previous"
    try:
        staged.mkdir()
        for filename, payload in content.items():
            (staged / filename).write_bytes(payload)
        job_id = _load_json(staged / MACRO_JOB_FILENAME)["macro_job_id"]
        pack = destination.parent.parent / "macro-runs" / job_id / "input/research-pack.json"
        _preserve_research_pack(staged, staged / MACRO_JOB_FILENAME, pack)
        if destination.exists():
            destination.replace(previous)
        try:
            staged.replace(destination)
        except BaseException:
            if previous.exists() and not destination.exists():
                previous.replace(destination)
            raise
        if previous.exists():
            shutil.rmtree(previous)
    finally:
        # Preserve the only backup even if a failed rename could not be rolled back.
        if not previous.exists():
            shutil.rmtree(workspace)


def promote_macro_insight_bundle(
    *,
    repository_root: Path,
    job_path: Path,
    output_directory: Path,
    destination_root: Path,
) -> Path:
    bundle = validate_macro_insight_bundle(
        repository_root=repository_root,
        job_path=job_path,
        output_directory=output_directory,
    )
    validated_report = bundle.report.model_copy(update={"validation_status": "validated"})
    slot = macro_report_slot(validated_report)
    destination = destination_root / slot
    rendered_markdown = render_macro_report(validated_report)
    rendered_report = validated_report.model_dump_json(indent=2) + "\n"
    source_content = {
        MACRO_JOB_FILENAME: job_path.read_bytes(),
        "macro-insight.json": rendered_report.encode("utf-8"),
        "metric-evidence-map.json": output_directory.joinpath(
            "metric-evidence-map.json"
        ).read_bytes(),
        "agent-run.json": output_directory.joinpath("agent-run.json").read_bytes(),
        "macro-report.md": rendered_markdown.encode("utf-8"),
    }
    reports = _validated_macro_reports(destination_root)
    if destination.exists() and (
        destination not in reports or macro_report_slot(reports[destination]) != slot
    ):
        raise ValueError(f"macro report slot is occupied by a different object: {destination}")
    legacy = []
    for directory, existing in reports.items():
        if existing.report_id == validated_report.report_id and any(
            not (directory / name).is_file() or (directory / name).read_bytes() != payload
            for name, payload in source_content.items()
        ):
            raise ValueError(
                f"macro report already exists with different content: {existing.report_id}"
            )
        if macro_report_slot(existing) != slot:
            continue
        if _report_order(existing) > _report_order(validated_report):
            raise ValueError(f"refusing to replace a newer macro report: {existing.report_id}")
        if directory.name == existing.report_id:
            legacy.append(directory)
    if destination not in reports or reports[destination].report_id != validated_report.report_id:
        _install_macro_directory(destination, source_content)
    for directory in legacy:
        shutil.rmtree(directory)
    return destination

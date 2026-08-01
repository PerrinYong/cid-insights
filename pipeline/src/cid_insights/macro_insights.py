from __future__ import annotations

import hashlib
import json
import shutil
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
    MacroInsightReview,
    MacroReportType,
    MacroStatisticReference,
)
from cid_insights.contracts.serving import ServingManifest
from cid_insights.model_policy import MACRO_INSIGHT_MODEL_POLICY

MACRO_OUTPUT_FILENAMES = (
    "macro-insight.json",
    "macro-report.md",
    "metric-evidence-map.json",
    "agent-run.json",
)
MACRO_JOB_FILENAME = "macro-insight-job.json"
MACRO_REVIEW_FILENAME = "owner-review.json"
MACRO_PROMPT_VERSION = "macro-insight-1.2"
MACRO_REPORT_SCHEMA_VERSION = "1.0"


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
    end = period_end or generated_on
    if period_start is not None:
        return period_start, end
    if report_type == "weekly":
        return end - timedelta(days=6), end
    if report_type == "monthly":
        return end.replace(day=1), end
    if report_type == "quarterly":
        quarter_start_month = ((end.month - 1) // 3) * 3 + 1
        return end.replace(month=quarter_start_month, day=1), end
    raise ValueError("topic reports require an explicit period_start")


def _stable_macro_ids(
    *,
    data_version: str,
    report_type: str,
    period_start: date,
    period_end: date,
    topic: str | None,
) -> tuple[str, str]:
    identity = "|".join(
        (
            data_version,
            report_type,
            period_start.isoformat(),
            period_end.isoformat(),
            topic or "",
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

    generated_on = manifest.generated_at.date()
    resolved_start, resolved_end = _derive_period(
        report_type=report_type,
        generated_on=generated_on,
        period_start=period_start,
        period_end=period_end,
    )
    macro_job_id, report_id = _stable_macro_ids(
        data_version=manifest.data_version,
        report_type=report_type,
        period_start=resolved_start,
        period_end=resolved_end,
        topic=topic,
    )
    analytics_meta = documents["analytics"].get("meta", {})
    output_directory = (output_root / macro_job_id / "output").resolve()
    try:
        relative_output_directory = output_directory.relative_to(repository_root).as_posix()
    except ValueError as error:
        raise ValueError("macro output root must be inside the repository") from error

    all_documents = list(documents.values())
    job = MacroInsightJob(
        schema_version="1.1",
        macro_job_id=macro_job_id,
        report_id=report_id,
        report_type=report_type,
        data_version=manifest.data_version,
        period_start=resolved_start,
        period_end=resolved_end,
        topic=topic,
        prompt_version=MACRO_PROMPT_VERSION,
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
        ),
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
    report_path = output_directory / "macro-insight.json"
    evidence_path = output_directory / "metric-evidence-map.json"
    run_path = output_directory / "agent-run.json"
    markdown_path = output_directory / "macro-report.md"
    for path in (report_path, evidence_path, run_path, markdown_path):
        if not path.is_file():
            raise FileNotFoundError(f"macro Insight output is missing: {path.name}")
    markdown = markdown_path.read_text(encoding="utf-8").strip()
    if not markdown or not markdown.startswith("# "):
        raise ValueError("macro-report.md must be non-empty and start with a level-one title")
    bundle = MacroInsightBundle(
        job=MacroInsightJob.model_validate_json(job_path.read_text(encoding="utf-8")),
        report=MacroInsightReport.model_validate_json(report_path.read_text(encoding="utf-8")),
        evidence=MacroEvidenceMap.model_validate_json(evidence_path.read_text(encoding="utf-8")),
        run=MacroAgentRun.model_validate_json(run_path.read_text(encoding="utf-8")),
    )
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
    }[reference.source_kind]
    if isinstance(document, dict):
        if document.get(id_field) == reference.source_id:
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
    if bundle.run.status not in {"success", "needs_review"}:
        raise ValueError("failed macro Agent runs cannot be promoted")
    if bundle.report.review_status != "needs_review":
        raise ValueError("Agent-produced macro reports must enter Owner review")
    if not (bundle.run.started_at <= bundle.report.generated_at <= bundle.run.completed_at):
        raise ValueError("macro report generated_at must fall within the Agent run")
    source_documents: dict[str, Any] = {}
    for input_document in bundle.job.input_documents:
        document_path = repository_root / input_document.relative_path
        content = document_path.read_bytes()
        if len(content) != input_document.byte_count:
            raise ValueError(f"macro input byte_count changed: {input_document.relative_path}")
        if _sha256_bytes(content) != input_document.sha256:
            raise ValueError(f"macro input checksum changed: {input_document.relative_path}")
        source_documents[input_document.document_type] = json.loads(content)

    references_by_id = {
        reference.statistic_reference_id: reference for reference in bundle.evidence.statistics
    }
    claims_by_id = {
        claim.claim_id: claim
        for claim in (
            *bundle.report.business_findings,
            *bundle.report.technology_findings,
            *bundle.report.social_findings,
            *bundle.report.cross_perspective_findings,
            *bundle.report.watch_signals,
        )
    }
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
    return bundle


def macro_bundle_sha256(directory: Path) -> str:
    digest = hashlib.sha256()
    for filename in (MACRO_JOB_FILENAME, *MACRO_OUTPUT_FILENAMES):
        path = directory / filename
        digest.update(filename.encode("utf-8"))
        digest.update(b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()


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
    destination = destination_root / bundle.report.report_id
    source_paths = {
        MACRO_JOB_FILENAME: job_path,
        **{filename: output_directory / filename for filename in MACRO_OUTPUT_FILENAMES},
    }
    if destination.exists():
        for filename, source_path in source_paths.items():
            destination_path = destination / filename
            if (
                not destination_path.is_file()
                or source_path.read_bytes() != destination_path.read_bytes()
            ):
                raise ValueError(
                    f"macro report already exists with different content: {bundle.report.report_id}"
                )
        return destination
    destination.mkdir(parents=True)
    for filename, source_path in source_paths.items():
        shutil.copy2(source_path, destination / filename)
    return destination


def record_macro_insight_review(
    *,
    report_directory: Path,
    decision: str,
    reviewer: str,
    note: str | None = None,
) -> Path:
    """Record an immutable Owner decision without rewriting Agent-owned files."""

    report = MacroInsightReport.model_validate_json(
        report_directory.joinpath("macro-insight.json").read_text(encoding="utf-8")
    )
    if report.review_status != "needs_review":
        raise ValueError("only needs_review macro reports can receive an Owner decision")
    review = MacroInsightReview(
        report_id=report.report_id,
        decision=decision,
        reviewer=reviewer,
        decided_at=datetime.now(timezone.utc),
        report_bundle_sha256=macro_bundle_sha256(report_directory),
        note=note,
    )
    review_path = report_directory / MACRO_REVIEW_FILENAME
    if review_path.exists():
        existing = MacroInsightReview.model_validate_json(review_path.read_text(encoding="utf-8"))
        if (
            existing.report_id != review.report_id
            or existing.decision != review.decision
            or existing.reviewer != review.reviewer
            or existing.report_bundle_sha256 != review.report_bundle_sha256
            or existing.note != review.note
        ):
            raise ValueError("macro report already has a different Owner review decision")
        return review_path
    review_path.write_text(
        review.model_dump_json(indent=2) + "\n",
        encoding="utf-8",
    )
    return review_path

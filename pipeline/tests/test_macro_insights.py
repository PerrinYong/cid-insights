from __future__ import annotations

import hashlib
import json
from datetime import date
from pathlib import Path

import pytest
from cid_insights.macro_insights import (
    prepare_macro_insight_job,
    promote_macro_insight_bundle,
    record_macro_insight_review,
    validate_macro_insight_bundle,
)


def _write_json(path: Path, payload: dict[str, object]) -> tuple[str, int]:
    content = (json.dumps(payload, ensure_ascii=False, indent=2) + "\n").encode()
    path.write_bytes(content)
    return hashlib.sha256(content).hexdigest(), len(content)


def _serving_manifest(repository_root: Path) -> Path:
    version_root = repository_root / "data/serving/data-test"
    version_root.mkdir(parents=True)
    documents = {
        "analytics.json": {
            "schema_version": "1.0",
            "meta": {
                "generated_at": "2026-07-30T00:00:00Z",
                "source_snapshot_id": "source-test",
                "source_revision": "a" * 40,
                "data_version": "data-test",
                "taxonomy_version": "2026.1",
                "quality_policy_version": "1.0",
                "sample_size": 12,
                "analyzed_sample_size": 12,
                "limitations": [],
            },
            "matrices": [
                {
                    "matrix_id": "domain-technology",
                    "sample_size": 12,
                    "cells": [
                        {
                            "project_ids": ["project-example"],
                        }
                    ],
                }
            ],
            "insight_candidates": [],
        },
        "overview.json": {
            "metrics": [
                {
                    "metric_id": "project-count",
                    "label": "项目数",
                    "value": 12,
                }
            ]
        },
        "reports.json": {"reports": []},
    }
    files = []
    for filename, payload in documents.items():
        checksum, byte_count = _write_json(version_root / filename, payload)
        files.append(
            {
                "path": filename,
                "sha256": checksum,
                "byte_count": byte_count,
            }
        )
    manifest_path = version_root / "manifest.json"
    _write_json(
        manifest_path,
        {
            "schema_version": "1.0",
            "data_version": "data-test",
            "generated_at": "2026-07-30T00:00:00Z",
            "files": files,
        },
    )
    return manifest_path


def _write_macro_output(job_path: Path) -> Path:
    job = json.loads(job_path.read_text(encoding="utf-8"))
    output_directory = job_path.parent / "output"
    business_claim = {
        "claim_id": "macro-claim-business",
        "perspective": "business",
        "claim_type": "observed_structure",
        "headline": "当前样本包含十二个项目",
        "statement": "当前已编译且可用于本次宏观分析的项目样本数量为十二个。",
        "metric_ids": ["project-count"],
        "matrix_ids": [],
        "insight_candidate_ids": [],
        "project_ids": [],
        "confidence": 1.0,
        "caveats": ["这是收录样本，不代表完整市场规模。"],
    }
    technology_claim = {
        "claim_id": "macro-claim-technology",
        "perspective": "technology_stack",
        "claim_type": "observed_structure",
        "headline": "技术交叉分析覆盖十二个项目",
        "statement": "领域与技术矩阵的当前样本量为十二，可用于描述技术构成。",
        "metric_ids": [],
        "matrix_ids": ["domain-technology"],
        "insight_candidate_ids": [],
        "project_ids": ["project-example"],
        "confidence": 0.9,
        "caveats": ["样本量有限，不生成市场趋势判断。"],
    }
    _write_json(
        output_directory / "macro-insight.json",
        {
            "schema_version": "1.0",
            "report_id": job["report_id"],
            "macro_job_id": job["macro_job_id"],
            "data_version": job["data_version"],
            "generated_at": "2026-07-30T01:00:00Z",
            "report_type": job["report_type"],
            "period_start": job["period_start"],
            "period_end": job["period_end"],
            "topic": job["topic"],
            "title": "CID Insights 测试周报",
            "executive_summary": (
                "本报告用于验证宏观 Insight 的工程契约：业务与技术两个视角均需引用"
                "确定性统计依据，并明确样本边界、置信度和限制。"
            ),
            "business_findings": [business_claim],
            "technology_findings": [technology_claim],
            "social_findings": [],
            "cross_perspective_findings": [],
            "watch_signals": [],
            "limitations": ["测试数据只用于验证宏观 Insight 工程契约。"],
            "review_status": "needs_review",
        },
    )
    _write_json(
        output_directory / "metric-evidence-map.json",
        {
            "schema_version": "1.0",
            "report_id": job["report_id"],
            "statistics": [
                {
                    "statistic_reference_id": "stat-ref-project-count",
                    "source_document_type": "overview",
                    "source_kind": "metric",
                    "source_id": "project-count",
                    "field_path": "value",
                    "observed_value": 12,
                },
                {
                    "statistic_reference_id": "stat-ref-technology-matrix",
                    "source_document_type": "analytics",
                    "source_kind": "matrix",
                    "source_id": "domain-technology",
                    "field_path": "sample_size",
                    "observed_value": 12,
                },
            ],
            "claims": [
                {
                    "claim_id": "macro-claim-business",
                    "statistic_reference_ids": ["stat-ref-project-count"],
                    "project_ids": [],
                },
                {
                    "claim_id": "macro-claim-technology",
                    "statistic_reference_ids": ["stat-ref-technology-matrix"],
                    "project_ids": ["project-example"],
                },
            ],
        },
    )
    _write_json(
        output_directory / "agent-run.json",
        {
            "schema_version": "1.1",
            "macro_job_id": job["macro_job_id"],
            "report_id": job["report_id"],
            "data_version": job["data_version"],
            "agent": "codex",
            "model": "gpt-5.6-sol",
            "execution_surface": "codex_cli",
            "reasoning_effort": "medium",
            "service_tier": "standard",
            "orchestration_prompt": "prompts/macro-insight-run.md",
            "prompt_version": job["prompt_version"],
            "report_schema_version": "1.0",
            "started_at": "2026-07-30T00:30:00Z",
            "completed_at": "2026-07-30T01:00:00Z",
            "status": "needs_review",
            "usage": {
                "token_measurement": "unavailable",
                "cost_measurement": "unavailable",
            },
        },
    )
    (output_directory / "macro-report.md").write_text(
        "# CID Insights 测试周报\n\n业务与技术结论均绑定统计证据。\n",
        encoding="utf-8",
    )
    return output_directory


def test_macro_job_and_bundle_are_idempotent_and_reproducible(tmp_path: Path) -> None:
    manifest_path = _serving_manifest(tmp_path)
    output_root = tmp_path / "data/macro-runs"

    job_path = prepare_macro_insight_job(
        repository_root=tmp_path,
        serving_manifest_path=manifest_path,
        output_root=output_root,
        report_type="weekly",
        period_end=date(2026, 7, 30),
    )
    repeated_job_path = prepare_macro_insight_job(
        repository_root=tmp_path,
        serving_manifest_path=manifest_path,
        output_root=output_root,
        report_type="weekly",
        period_end=date(2026, 7, 30),
    )
    output_directory = _write_macro_output(job_path)

    bundle = validate_macro_insight_bundle(
        repository_root=tmp_path,
        job_path=job_path,
        output_directory=output_directory,
    )
    destination = promote_macro_insight_bundle(
        repository_root=tmp_path,
        job_path=job_path,
        output_directory=output_directory,
        destination_root=tmp_path / "data/macro-insights",
    )

    assert repeated_job_path == job_path
    assert bundle.job.required_model == "gpt-5.6-sol"
    assert bundle.job.required_reasoning_effort == "medium"
    assert bundle.job.required_service_tier == "standard"
    assert bundle.job.prompt_version == "macro-insight-1.2"
    assert bundle.report.business_findings
    assert bundle.report.technology_findings
    assert destination.joinpath("macro-insight.json").is_file()

    review_path = record_macro_insight_review(
        report_directory=destination,
        decision="approved",
        reviewer="owner",
        note="Reviewed against the frozen metrics.",
    )
    repeated_review_path = record_macro_insight_review(
        report_directory=destination,
        decision="approved",
        reviewer="owner",
        note="Reviewed against the frozen metrics.",
    )
    review = json.loads(review_path.read_text(encoding="utf-8"))
    assert repeated_review_path == review_path
    assert review["decision"] == "approved"
    assert review["report_bundle_sha256"]

    with pytest.raises(ValueError, match="different Owner review"):
        record_macro_insight_review(
            report_directory=destination,
            decision="rejected",
            reviewer="owner",
        )


def test_macro_bundle_rejects_a_changed_statistic(tmp_path: Path) -> None:
    manifest_path = _serving_manifest(tmp_path)
    job_path = prepare_macro_insight_job(
        repository_root=tmp_path,
        serving_manifest_path=manifest_path,
        output_root=tmp_path / "data/macro-runs",
        report_type="weekly",
    )
    output_directory = _write_macro_output(job_path)
    evidence_path = output_directory / "metric-evidence-map.json"
    evidence = json.loads(evidence_path.read_text(encoding="utf-8"))
    evidence["statistics"][0]["observed_value"] = 11
    _write_json(evidence_path, evidence)

    with pytest.raises(ValueError, match="differs from source"):
        validate_macro_insight_bundle(
            repository_root=tmp_path,
            job_path=job_path,
            output_directory=output_directory,
        )


def test_macro_bundle_rejects_an_ineligible_model(tmp_path: Path) -> None:
    manifest_path = _serving_manifest(tmp_path)
    job_path = prepare_macro_insight_job(
        repository_root=tmp_path,
        serving_manifest_path=manifest_path,
        output_root=tmp_path / "data/macro-runs",
        report_type="weekly",
    )
    output_directory = _write_macro_output(job_path)
    run_path = output_directory / "agent-run.json"
    run = json.loads(run_path.read_text(encoding="utf-8"))
    run["model"] = "deepseek-chat"
    _write_json(run_path, run)

    with pytest.raises(ValueError, match="model policy"):
        validate_macro_insight_bundle(
            repository_root=tmp_path,
            job_path=job_path,
            output_directory=output_directory,
        )


def test_macro_bundle_rejects_fast_service_tier(tmp_path: Path) -> None:
    manifest_path = _serving_manifest(tmp_path)
    job_path = prepare_macro_insight_job(
        repository_root=tmp_path,
        serving_manifest_path=manifest_path,
        output_root=tmp_path / "data/macro-runs",
        report_type="weekly",
    )
    output_directory = _write_macro_output(job_path)
    run_path = output_directory / "agent-run.json"
    run = json.loads(run_path.read_text(encoding="utf-8"))
    run["service_tier"] = "fast"
    _write_json(run_path, run)

    with pytest.raises(ValueError, match="model policy"):
        validate_macro_insight_bundle(
            repository_root=tmp_path,
            job_path=job_path,
            output_directory=output_directory,
        )

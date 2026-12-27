from __future__ import annotations

import hashlib
import json
import shutil
from datetime import date
from pathlib import Path

import pytest
from cid_insights.macro_insights import (
    _format_statistic,
    current_macro_directories,
    migrate_macro_directories,
    prepare_macro_insight_job,
    promote_macro_insight_bundle,
    validate_macro_insight_bundle,
)
from cid_insights_api.submission_artifacts import load_insight_report_submission


def _write_json(path: Path, payload: dict[str, object]) -> tuple[str, int]:
    content = (json.dumps(payload, ensure_ascii=False, indent=2) + "\n").encode()
    path.write_bytes(content)
    return hashlib.sha256(content).hexdigest(), len(content)


@pytest.mark.parametrize(
    ("field_path", "expected"),
    [
        ("row_share", "65.0%"),
        ("baseline_coverage", "65.0%"),
        ("recent_share", "65.0%"),
    ],
)
def test_macro_percentage_fields_are_rendered_for_humans(
    field_path: str,
    expected: str,
) -> None:
    assert _format_statistic(0.65, field_path) == expected


def _serving_manifest(repository_root: Path) -> Path:
    version_root = repository_root / "data/serving/data-test"
    version_root.mkdir(parents=True)
    documents = {
        "analytics.json": {
            "schema_version": "2.1",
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
            # Cross references can repeat a source kind's identifier before the
            # authoritative object. Resolution must also require the requested
            # field path, not merely accept the first matching identifier.
            "insight_candidates": [
                {
                    "insight_id": "overview-candidate",
                    "trend_id": "trend-project-share",
                }
            ],
            "research": {
                "schema_version": "2.0",
                "run": {
                    "analytics_run_id": "analytics-test",
                    "metric_registry_version": "2026.1",
                    "statistical_method_version": "2.0",
                },
                "temporal_semantics": {"primary_time_basis": "upstream_added_at"},
                "comparisons": [
                    {
                        "comparison_id": "comparison-project-share",
                        "metric_id": "calendar_month.primary_domain.ai_tools.share",
                        "recent_share": 0.5,
                        "baseline_share": 0.25,
                        "share_change_pp": 25.0,
                        "material_effect": True,
                        "comparable": True,
                        "evidence_grade": "strong",
                    }
                ],
                "trends": [
                    {
                        "trend_id": "trend-project-share",
                        "metric_id": "calendar_month.primary_domain.ai_tools.share",
                        "evidence_grade": "strong",
                        "q_value": 0.01,
                    }
                ],
                "matrices": [
                    {
                        "matrix_id": "domain-technology",
                        "x_dimension": "primary_domain",
                        "y_dimension": "technology",
                        "sample_size": 12,
                        "cells": [{"project_ids": ["project-example"]}],
                    }
                ],
                "chart_specs": [
                    {
                        "chart_id": "chart-project-share",
                        "family": "forest",
                        "metric_ids": ["calendar_month.primary_domain.ai_tools.share"],
                    }
                ],
                "insight_candidates": [
                    {
                        "insight_id": "insight-project-share",
                        "metric_id": "calendar_month.primary_domain.ai_tools.share",
                        "evidence_grade": "strong",
                        "representative_project_ids": ["project-example"],
                    }
                ],
                "known_limitations": ["测试研究包不代表真实市场。"],
            },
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
        "statement_template": (
            "近期样本中的对应占比为 "
            "{{comparison:comparison-project-share:recent_share}}，"
            "趋势校正值为 {{trend:trend-project-share:q_value}}，"
            "只能解释为收录样本构成。"
        ),
        "kind": "statistical_observation",
        "metric_ids": [],
        "matrix_ids": [],
        "insight_candidate_ids": [],
        "comparison_ids": ["comparison-project-share"],
        "trend_ids": ["trend-project-share"],
        "chart_ids": ["chart-project-share"],
        "project_ids": [],
        "external_evidence_ids": [],
        "evidence_grade": "strong",
        "alternative_explanations": ["样本来源构成可能影响观察结果。"],
        "limitations": ["这不是市场份额。"],
        "confidence": 1.0,
        "caveats": ["这是收录样本，不代表完整市场规模。"],
    }
    technology_claim = {
        "claim_id": "macro-claim-technology",
        "perspective": "technology_stack",
        "claim_type": "observed_structure",
        "headline": "技术交叉分析覆盖十二个项目",
        "statement_template": (
            "领域与技术矩阵的当前样本量为 "
            "{{matrix:domain-technology:sample_size}}，可用于描述技术构成。"
        ),
        "kind": "statistical_observation",
        "metric_ids": [],
        "matrix_ids": ["domain-technology"],
        "insight_candidate_ids": [],
        "project_ids": ["project-example"],
        "comparison_ids": [],
        "trend_ids": [],
        "chart_ids": [],
        "external_evidence_ids": [],
        "evidence_grade": "watch",
        "alternative_explanations": [],
        "limitations": ["样本量有限。"],
        "confidence": 0.9,
        "caveats": ["样本量有限，不生成市场趋势判断。"],
    }
    _write_json(
        output_directory / "macro-insight.json",
        {
            "schema_version": "2.1",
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
            "data_health_summary": "当前测试样本覆盖十二个项目，所有引用均来自冻结统计输入。",
            "business_findings": [business_claim],
            "technology_findings": [technology_claim],
            "social_findings": [],
            "cross_perspective_findings": [],
            "watch_signals": [],
            "counterevidence": [],
            "what_to_watch_next": ["观察后续完整周期中的方向一致性。"],
            "limitations": ["测试数据只用于验证宏观 Insight 工程契约。"],
            "validation_status": "pending_validation",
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
                    "source_document_type": "analytics",
                    "source_kind": "comparison",
                    "source_id": "comparison-project-share",
                    "field_path": "recent_share",
                    "observed_value": 0.5,
                },
                {
                    "statistic_reference_id": "stat-ref-technology-matrix",
                    "source_document_type": "analytics",
                    "source_kind": "matrix",
                    "source_id": "domain-technology",
                    "field_path": "sample_size",
                    "observed_value": 12,
                },
                {
                    "statistic_reference_id": "stat-ref-project-trend",
                    "source_document_type": "analytics",
                    "source_kind": "trend",
                    "source_id": "trend-project-share",
                    "field_path": "q_value",
                    "observed_value": 0.01,
                },
            ],
            "claims": [
                {
                    "claim_id": "macro-claim-business",
                    "statistic_reference_ids": [
                        "stat-ref-project-count",
                        "stat-ref-project-trend",
                    ],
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
            "schema_version": "2.0",
            "macro_job_id": job["macro_job_id"],
            "report_id": job["report_id"],
            "data_version": job["data_version"],
            "agent": "codex",
            "model": "gpt-6.3-astra",
            "execution_surface": "codex_cli",
            "reasoning_effort": "medium",
            "service_tier": "standard",
            "orchestration_prompt": "prompts/macro-insight-run.md",
            "prompt_version": job["prompt_version"],
            "report_schema_version": "2.1",
            "started_at": "2026-07-30T00:30:00Z",
            "completed_at": "2026-07-30T01:00:00Z",
            "status": "success",
            "usage": {
                "token_measurement": "unavailable",
                "cost_measurement": "unavailable",
            },
        },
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
    assert bundle.job.required_model == "gpt-6.3-astra"
    assert bundle.job.required_reasoning_effort == "medium"
    assert bundle.job.required_service_tier == "standard"
    assert bundle.job.prompt_version == "macro-insight-2.8"
    analytics_input = next(
        item for item in bundle.job.input_documents if item.document_type == "analytics"
    )
    assert analytics_input.relative_path.endswith("input/research-pack.json")
    assert bundle.job.analytics_run_id == "analytics-test"
    assert bundle.report.business_findings
    assert bundle.report.technology_findings
    assert destination.name == "weekly"
    assert (destination / "research-pack.json").read_bytes() == (
        tmp_path / analytics_input.relative_path
    ).read_bytes()
    assert destination.joinpath("macro-insight.json").is_file()
    assert destination.joinpath("macro-report.md").is_file()
    assert "50.0%" in destination.joinpath("macro-report.md").read_text(encoding="utf-8")
    promoted_report = json.loads(
        destination.joinpath("macro-insight.json").read_text(encoding="utf-8")
    )
    assert promoted_report["validation_status"] == "validated"
    submission = load_insight_report_submission(
        destination,
        analytics_run_id="analytics-weekly-2026-07-24-2026-07-30-data-test",
    )
    assert submission.report.validation_status == "validated"
    assert submission.agent_run.status == "success"


def _promote_report(manifest: Path, report_type: str, start: str, end: str, topic=None) -> Path:
    root = manifest.parents[3]
    job = prepare_macro_insight_job(
        repository_root=root,
        serving_manifest_path=manifest,
        output_root=root / "data/macro-runs",
        report_type=report_type,
        period_start=date.fromisoformat(start),
        period_end=date.fromisoformat(end),
        topic=topic,
    )
    return promote_macro_insight_bundle(
        repository_root=root,
        job_path=job,
        output_directory=_write_macro_output(job),
        destination_root=root / "data/macro-insights",
    )


def test_macro_slots_replace_only_the_same_window_or_topic(tmp_path: Path) -> None:
    manifest = _serving_manifest(tmp_path)
    weekly = _promote_report(manifest, "trend", "2026-06-01", "2026-07-26")
    monthly = _promote_report(manifest, "trend", "2026-01-01", "2026-06-30")
    long = _promote_report(manifest, "trend", "2023-01-01", "2026-06-30")
    topic = _promote_report(manifest, "topic", "2026-01-01", "2026-06-30", "../需求")
    other = _promote_report(manifest, "topic", "2026-01-01", "2026-06-30", "技术")
    assert (weekly.name, monthly.name, long.name) == ("trend-8w", "trend-6m", "trend")
    assert topic != other and topic.parent == other.parent == weekly.parent
    assert _promote_report(manifest, "trend", "2026-02-01", "2026-07-31") == monthly
    assert _promote_report(manifest, "topic", "2026-01-01", "2026-07-31", "../需求") == topic
    assert set(weekly.parent.iterdir()) == {weekly, monthly, long, topic, other}
    with pytest.raises(ValueError, match="newer macro report"):
        _promote_report(manifest, "trend", "2026-01-01", "2026-06-30")
    assert json.loads((monthly / "macro-insight.json").read_bytes())["period_end"] == "2026-07-31"


def test_frozen_macro_job_checks_hash_after_serving_migration(tmp_path: Path) -> None:
    manifest = _serving_manifest(tmp_path)
    job = prepare_macro_insight_job(
        repository_root=tmp_path,
        serving_manifest_path=manifest,
        output_root=tmp_path / "data/macro-runs",
        report_type="weekly",
        period_end=date(2026, 7, 30),
    )
    output = _write_macro_output(job)
    current = manifest.parent.rename(manifest.parent.parent / "current")
    validate_macro_insight_bundle(repository_root=tmp_path, job_path=job, output_directory=output)
    (current / "overview.json").write_text("{}")
    with pytest.raises(ValueError, match="changed"):
        validate_macro_insight_bundle(
            repository_root=tmp_path, job_path=job, output_directory=output
        )


def test_macro_migration_moves_only_current_legacy_and_never_overwrites(tmp_path: Path) -> None:
    manifest = _serving_manifest(tmp_path)
    directory = _promote_report(manifest, "monthly", "2026-06-01", "2026-06-30")
    root = directory.parent
    report_id = json.loads((directory / "macro-insight.json").read_bytes())["report_id"]
    legacy = directory.rename(root / report_id)
    assert current_macro_directories(root) == {"monthly": legacy}
    assert migrate_macro_directories(root) == {"monthly": directory}
    assert not legacy.exists()
    shutil.copytree(directory, legacy)
    assert migrate_macro_directories(root) == {}
    assert legacy.exists() and directory.exists()
    assert current_macro_directories(root) == {"monthly": directory}
    assert _promote_report(manifest, "monthly", "2026-07-01", "2026-07-31") == directory
    assert not legacy.exists()
    assert _promote_report(manifest, "monthly", "2026-07-01", "2026-07-31") == directory
    (directory / "macro-report.md").write_text("changed")
    with pytest.raises(ValueError, match="different content"):
        _promote_report(manifest, "monthly", "2026-07-01", "2026-07-31")


def test_macro_slot_preserves_current_report_on_rename_failure(tmp_path: Path, monkeypatch) -> None:
    manifest = _serving_manifest(tmp_path)
    directory = _promote_report(manifest, "weekly", "2026-07-13", "2026-07-19")
    original = {path.name: path.read_bytes() for path in directory.iterdir()}
    replace = Path.replace

    def fail_install(source, target):
        if source.name == "staged" and target == directory:
            raise PermissionError("file lock")
        return replace(source, target)

    monkeypatch.setattr(Path, "replace", fail_install)
    with pytest.raises(PermissionError, match="file lock"):
        _promote_report(manifest, "weekly", "2026-07-20", "2026-07-26")
    assert {path.name: path.read_bytes() for path in directory.iterdir()} == original
    assert not list(directory.parent.parent.glob(".macro-*"))


def test_macro_bundle_requires_the_report_schema_declared_by_the_job(tmp_path: Path) -> None:
    manifest_path = _serving_manifest(tmp_path)
    job_path = prepare_macro_insight_job(
        repository_root=tmp_path,
        serving_manifest_path=manifest_path,
        output_root=tmp_path / "data/macro-runs",
        report_type="weekly",
    )
    output_directory = _write_macro_output(job_path)
    report_path = output_directory / "macro-insight.json"
    report = json.loads(report_path.read_text(encoding="utf-8"))
    report["schema_version"] = "2.0"
    _write_json(report_path, report)

    with pytest.raises(ValueError, match="report schema version must match"):
        validate_macro_insight_bundle(
            repository_root=tmp_path,
            job_path=job_path,
            output_directory=output_directory,
        )


def test_report_submission_rejects_a_non_successful_agent_run(tmp_path: Path) -> None:
    manifest_path = _serving_manifest(tmp_path)
    job_path = prepare_macro_insight_job(
        repository_root=tmp_path,
        serving_manifest_path=manifest_path,
        output_root=tmp_path / "data/macro-runs",
        report_type="weekly",
    )
    output_directory = _write_macro_output(job_path)
    destination = promote_macro_insight_bundle(
        repository_root=tmp_path,
        job_path=job_path,
        output_directory=output_directory,
        destination_root=tmp_path / "data/macro-insights",
    )
    run_path = destination / "agent-run.json"
    run = json.loads(run_path.read_text(encoding="utf-8"))
    run["status"] = "needs_review"
    _write_json(run_path, run)

    with pytest.raises(ValueError, match="only successful Macro Agent runs"):
        load_insight_report_submission(destination, analytics_run_id="analytics-weekly-test")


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
    evidence["statistics"][0]["observed_value"] = 0.4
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


def test_macro_bundle_rejects_unmapped_typed_reference(tmp_path: Path) -> None:
    manifest_path = _serving_manifest(tmp_path)
    job_path = prepare_macro_insight_job(
        repository_root=tmp_path,
        serving_manifest_path=manifest_path,
        output_root=tmp_path / "data/macro-runs",
        report_type="weekly",
    )
    output_directory = _write_macro_output(job_path)
    report_path = output_directory / "macro-insight.json"
    report = json.loads(report_path.read_text(encoding="utf-8"))
    report["business_findings"][0]["statement_template"] = (
        "样本量为 {{metric:missing-metric:value}}。"
    )
    _write_json(report_path, report)

    with pytest.raises(ValueError, match="typed statistic reference is not mapped"):
        validate_macro_insight_bundle(
            repository_root=tmp_path,
            job_path=job_path,
            output_directory=output_directory,
        )


def test_macro_bundle_rejects_unsupported_causal_language(tmp_path: Path) -> None:
    manifest_path = _serving_manifest(tmp_path)
    job_path = prepare_macro_insight_job(
        repository_root=tmp_path,
        serving_manifest_path=manifest_path,
        output_root=tmp_path / "data/macro-runs",
        report_type="weekly",
    )
    output_directory = _write_macro_output(job_path)
    report_path = output_directory / "macro-insight.json"
    report = json.loads(report_path.read_text(encoding="utf-8"))
    report["business_findings"][0]["statement_template"] = (
        "AI 导致对应占比达到 {{comparison:comparison-project-share:recent_share}}。"
    )
    _write_json(report_path, report)

    with pytest.raises(ValueError, match="unsupported causal language"):
        validate_macro_insight_bundle(
            repository_root=tmp_path,
            job_path=job_path,
            output_directory=output_directory,
        )


def test_macro_bundle_rejects_direction_that_contradicts_statistic(tmp_path: Path) -> None:
    manifest_path = _serving_manifest(tmp_path)
    job_path = prepare_macro_insight_job(
        repository_root=tmp_path,
        serving_manifest_path=manifest_path,
        output_root=tmp_path / "data/macro-runs",
        report_type="weekly",
    )
    output_directory = _write_macro_output(job_path)
    report_path = output_directory / "macro-insight.json"
    report = json.loads(report_path.read_text(encoding="utf-8"))
    report["business_findings"][0]["statement_template"] = (
        "对应占比下降了 {{comparison:comparison-project-share:share_change_pp}} 个百分点。"
    )
    _write_json(report_path, report)
    evidence_path = output_directory / "metric-evidence-map.json"
    evidence = json.loads(evidence_path.read_text(encoding="utf-8"))
    evidence["statistics"][0]["field_path"] = "share_change_pp"
    evidence["statistics"][0]["observed_value"] = 25.0
    _write_json(evidence_path, evidence)

    with pytest.raises(ValueError, match="downward language contradicts referenced direction"):
        validate_macro_insight_bundle(
            repository_root=tmp_path,
            job_path=job_path,
            output_directory=output_directory,
        )

import json
import shutil
from pathlib import Path, PurePosixPath

import cid_insights.serving as serving_module
import pytest
from cid_insights.analysis_jobs import analysis_input_fingerprint, source_record_input
from cid_insights.contracts.analysis import AgentRun
from cid_insights.contracts.files import load_analysis_bundle
from cid_insights.contracts.identity import IdentityReviewReport, IdentityReviewSummary
from cid_insights.contracts.link_health import (
    LinkHealthSnapshot,
    LinkHealthSummary,
    ProjectLinkHealth,
)
from cid_insights.contracts.metrics import AnalyticsPayload
from cid_insights.contracts.research import (
    RESEARCH_ATTEMPT_LEDGER_FILENAME,
    ResearchAttempt,
    ResearchAttemptLedger,
    ResearchAttemptOutcome,
    ResearchRetryAuthorization,
)
from cid_insights.contracts.serving import (
    AnalysisHealthMetric,
    AnalysisHealthPayload,
    AnalysisReviewAudit,
    CountMetric,
    CurrentServingVersion,
    DataHealthPayload,
    OverviewPayload,
    PresentationCoverageManifest,
    PresentationPayload,
    ProjectIndexPayload,
    ReportsPayload,
    ServingManifest,
    VersionHistoryPayload,
)
from cid_insights.contracts.source import (
    IssueSeverity,
    ParsedSourceSnapshot,
    SourceParseIssue,
    SourceRecord,
)
from cid_insights.identity_review import project_identity_fingerprint
from cid_insights.quality import load_quality_policy
from cid_insights.serving import (
    FRONTEND_DATA_VERSION_PATTERN,
    _data_version,
    _primary_link_health,
    _promote_staged_directory,
    _review_status,
    _usage_status,
    build_serving_bundle,
    publish_frontend_bundle,
)
from cid_insights_api.submission_artifacts import load_web_release_submission

ANALYSIS_BUNDLE_FIXTURE = Path("tests/fixtures/analysis-bundle")
QUALITY_POLICY = load_quality_policy(Path("config/quality/defaults.json"))


def test_project_search_shards_follow_serialized_byte_budget() -> None:
    items = [
        {"project_id": f"project-{index}", "search_text": "中" * 100_000} for index in range(3)
    ]

    shards = serving_module._bounded_project_search_shards(items)

    assert len(shards) == 3
    assert [item for shard in shards for item in shard] == items
    for shard in shards:
        payload = {"schema_version": "1.0", "projects": shard}
        byte_count = len(
            (
                json.dumps(
                    payload,
                    ensure_ascii=False,
                    separators=(",", ":"),
                    sort_keys=True,
                )
                + "\n"
            ).encode("utf-8")
        )
        assert byte_count <= serving_module.BROWSER_RESULT_PAGE_TARGET_BYTES


def test_project_search_shard_rejects_one_oversized_project() -> None:
    with pytest.raises(ValueError, match="single project search result"):
        serving_module._bounded_project_search_shards(
            [{"project_id": "project-large", "search_text": "中" * 200_000}]
        )


def test_data_version_includes_research_source_snapshot_manifest() -> None:
    bundle = load_analysis_bundle(ANALYSIS_BUNDLE_FIXTURE)
    assert bundle.source_snapshots is not None
    parsed_snapshot = ParsedSourceSnapshot(
        source_snapshot_id="source-aaaaaaaaaaaaaaaa",
        source_revision="a" * 40,
        parsed_at="2026-07-29T00:00:00Z",
        detected_project_entry_count=1,
        records=[
            _source_record(
                project_id="project-deadbeef",
                project_name="示例项目",
                project_url="https://example.com",
                collected_on="2026-07-29",
                line_number=10,
            )
        ],
    )
    original_version = _data_version(
        parsed_snapshot=parsed_snapshot,
        taxonomy_version="2026.1",
        quality_policy=QUALITY_POLICY,
        analyses={bundle.analysis.project_id: bundle},
        link_health_snapshot=None,
        identity_review=None,
    )

    changed_bundle = bundle.model_copy(deep=True)
    assert changed_bundle.source_snapshots is not None
    changed_bundle.source_snapshots.snapshots[0].truncated = True
    changed_version = _data_version(
        parsed_snapshot=parsed_snapshot,
        taxonomy_version="2026.1",
        quality_policy=QUALITY_POLICY,
        analyses={changed_bundle.analysis.project_id: changed_bundle},
        link_health_snapshot=None,
        identity_review=None,
    )

    assert changed_version != original_version


@pytest.mark.parametrize("metric_type", [CountMetric, AnalysisHealthMetric])
def test_public_ratio_metrics_reject_values_that_do_not_match_their_fraction(
    metric_type,
) -> None:
    with pytest.raises(ValueError, match="ratio value must reconcile"):
        metric_type(
            metric_id="coverage",
            label="Coverage",
            value=0.5,
            unit="ratio",
            numerator=1,
            denominator=4,
        )


@pytest.mark.parametrize("metric_type", [CountMetric, AnalysisHealthMetric])
def test_public_ratio_metrics_require_a_valid_fraction(metric_type) -> None:
    with pytest.raises(ValueError, match="require numerator and denominator"):
        metric_type(
            metric_id="coverage",
            label="Coverage",
            value=0,
            unit="ratio",
            numerator=0,
        )

    with pytest.raises(ValueError, match="cannot exceed denominator"):
        metric_type(
            metric_id="coverage",
            label="Coverage",
            value=0,
            unit="ratio",
            numerator=2,
            denominator=1,
        )


@pytest.mark.parametrize("metric_type", [CountMetric, AnalysisHealthMetric])
@pytest.mark.parametrize("empty_value", [0, 1])
def test_public_ratio_metrics_accept_empty_dataset_conventions(
    metric_type,
    empty_value: int,
) -> None:
    metric = metric_type(
        metric_id="coverage",
        label="Coverage",
        value=empty_value,
        unit="ratio",
        numerator=0,
        denominator=0,
    )

    assert metric.value == empty_value


@pytest.mark.parametrize("metric_type", [CountMetric, AnalysisHealthMetric])
def test_public_ratio_metrics_reject_ambiguous_empty_values(metric_type) -> None:
    with pytest.raises(ValueError, match="empty ratio value"):
        metric_type(
            metric_id="coverage",
            label="Coverage",
            value=0.5,
            unit="ratio",
            numerator=0,
            denominator=0,
        )


@pytest.mark.parametrize("metric_type", [CountMetric, AnalysisHealthMetric])
def test_public_metrics_reject_negative_values(metric_type) -> None:
    with pytest.raises(ValueError, match="greater than or equal to 0"):
        metric_type(
            metric_id="project_count",
            label="Projects",
            value=-1,
            unit="count",
            numerator=0,
        )


def test_metadata_correction_is_not_counted_as_human_review() -> None:
    audit = AnalysisReviewAudit(
        resolution="metadata_correction",
        initial_disposition="approved",
        resolved_at="2026-07-29T00:30:00Z",
        content_changed=True,
    )

    assert _review_status(audit) == "metadata_corrected"


def test_primary_link_health_preserves_confirmation_and_safety_semantics() -> None:
    assert _primary_link_health(None).status == "not_checked"
    provisional = ProjectLinkHealth(
        project_id="project-deadbeef",
        url="https://example.com",
        status="unreachable",
        checked_at="2026-07-29T00:00:00Z",
        response_time_ms=10,
        error_kind="timeout",
        consecutive_failures=1,
    )
    confirmed = provisional.model_copy(
        update={"consecutive_failures": 3, "confirmed_unreachable": True}
    )
    unsafe = provisional.model_copy(
        update={"status": "unsafe", "confirmed_unreachable": False, "error_kind": "private_host"}
    )

    assert _primary_link_health(provisional).status == "pending_recheck"
    assert _primary_link_health(confirmed).status == "confirmed_unreachable"
    assert _primary_link_health(unsafe).status == "unsafe"


def test_usage_status_distinguishes_missing_partial_and_estimated_telemetry() -> None:
    agent_run_path = ANALYSIS_BUNDLE_FIXTURE / "agent-run.json"
    agent_run = AgentRun.model_validate_json(agent_run_path.read_text(encoding="utf-8"))

    assert _usage_status(agent_run) == "unavailable"

    agent_run.usage.token_measurement = "reported"
    agent_run.usage.total_tokens = 100
    assert _usage_status(agent_run) == "partial"

    agent_run.usage.cost_measurement = "estimated"
    agent_run.usage.cost_usd = 0.01
    agent_run.usage.note = "Estimated with a fixed model price version."
    assert _usage_status(agent_run) == "estimated"


def test_staged_version_falls_back_to_copy_when_directory_rename_is_locked(
    monkeypatch,
    tmp_path: Path,
) -> None:
    staged_directory = tmp_path / ".data-example.tmp"
    staged_directory.mkdir()
    (staged_directory / "overview.json").write_text('{"ready":true}\n', encoding="utf-8")
    nested_directory = staged_directory / "projects"
    nested_directory.mkdir()
    (nested_directory / "project-example.json").write_text(
        '{"project_id":"project-example"}\n',
        encoding="utf-8",
    )
    version_directory = tmp_path / "data-example"
    original_replace = Path.replace

    def replace_with_locked_directory(source_path: Path, target_path: Path) -> Path:
        if source_path == staged_directory:
            raise PermissionError("simulated Windows directory watcher lock")
        return original_replace(source_path, target_path)

    monkeypatch.setattr(Path, "replace", replace_with_locked_directory)

    _promote_staged_directory(staged_directory, version_directory)

    assert not staged_directory.exists()
    assert (version_directory / "overview.json").read_text(encoding="utf-8") == ('{"ready":true}\n')
    assert (version_directory / "projects" / "project-example.json").read_text(
        encoding="utf-8"
    ) == '{"project_id":"project-example"}\n'


def test_identity_review_is_published_as_data_health_and_versions_output(
    tmp_path: Path,
) -> None:
    parsed_snapshot = ParsedSourceSnapshot(
        source_snapshot_id="source-aaaaaaaaaaaaaaaa",
        source_revision="a" * 40,
        parsed_at="2026-07-29T00:00:00Z",
        detected_project_entry_count=1,
        records=[
            _source_record(
                project_id="project-deadbeef",
                project_name="示例项目",
                project_url="https://example.com",
                collected_on="2026-07-29",
                line_number=10,
            )
        ],
        issues=[
            SourceParseIssue(
                issue_id="issue-deadbeef",
                source_id="consumer",
                source_path="README.md",
                line_number=10,
                severity=IssueSeverity.WARNING,
                code="duplicate_project_identity",
                message="conflicting source identity",
                raw_markdown="* 示例项目",
            )
        ],
    )
    parsed_snapshot_path = tmp_path / "parsed-source-snapshot.json"
    parsed_snapshot_path.write_text(
        json.dumps(parsed_snapshot.model_dump(mode="json"), ensure_ascii=False),
        encoding="utf-8",
    )
    serving_root = tmp_path / "serving"
    without_review = build_serving_bundle(
        parsed_snapshot_path=parsed_snapshot_path,
        analysis_root=tmp_path / "analysis-artifacts",
        serving_root=serving_root,
        taxonomy_version="2026.1",
        quality_policy=QUALITY_POLICY,
    )
    previous_version = json.loads(without_review.read_text(encoding="utf-8"))["data_version"]
    identity_review = IdentityReviewReport(
        source_snapshot_id=parsed_snapshot.source_snapshot_id,
        source_revision=parsed_snapshot.source_revision,
        policy_version="test",
        generated_at="2026-07-29T01:00:00Z",
        summary=IdentityReviewSummary(
            source_record_count=1,
            raw_project_count=1,
            resolved_project_count=1,
            candidate_count=2,
            unresolved_candidate_count=1,
            active_merge_decision_count=1,
            active_keep_separate_decision_count=0,
            source_identity_conflict_count=1,
            unresolved_source_identity_conflict_count=1,
            active_source_identity_decision_count=1,
            unmatched_source_identity_decision_count=0,
            resolved_identity_fingerprint=project_identity_fingerprint(parsed_snapshot),
        ),
    )
    identity_review_path = tmp_path / "identity-review.json"
    identity_review_path.write_text(
        json.dumps(identity_review.model_dump(mode="json"), ensure_ascii=False),
        encoding="utf-8",
    )

    with_review = build_serving_bundle(
        parsed_snapshot_path=parsed_snapshot_path,
        analysis_root=tmp_path / "analysis-artifacts",
        serving_root=serving_root,
        taxonomy_version="2026.1",
        quality_policy=QUALITY_POLICY,
        identity_review_path=identity_review_path,
    )
    data_health = DataHealthPayload.model_validate_json(
        (with_review.parent / "data-health.json").read_text(encoding="utf-8")
    )
    metrics = {metric.metric_id: metric for metric in data_health.metrics}

    assert with_review == without_review
    assert previous_version != data_health.meta.data_version
    assert metrics["identity_candidate_review_coverage"].value == 0.5
    assert metrics["unresolved_identity_candidates"].value == 1
    assert metrics["source_identity_conflicts"].value == 1
    assert metrics["unresolved_source_identity_conflicts"].value == 1
    assert metrics["unmatched_source_identity_decisions"].value == 0


def test_unstructured_source_entries_are_published_with_source_context(
    tmp_path: Path,
) -> None:
    missing_url_issue = SourceParseIssue(
        issue_id="issue-deadbeef",
        source_id="archive_2018_2020",
        source_path="pages/README-2018-2020.md",
        line_number=1424,
        severity=IssueSeverity.WARNING,
        code="missing_project_url",
        message="project entry was not structured because the upstream project URL is empty",
        raw_markdown="* :x: [Key Master]()：iOS 密码管理工具",
    )
    parsed_snapshot = ParsedSourceSnapshot(
        source_snapshot_id="source-aaaaaaaaaaaaaaaa",
        source_revision="a" * 40,
        parsed_at="2026-07-29T00:00:00Z",
        detected_project_entry_count=2,
        unparsed_project_entry_count=1,
        records=[
            _source_record(
                project_id="project-deadbeef",
                project_name="示例项目",
                project_url="https://example.com",
                collected_on="2026-07-29",
                line_number=10,
            )
        ],
        issues=[missing_url_issue],
    )
    parsed_snapshot_path = tmp_path / "parsed-source-snapshot.json"
    parsed_snapshot_path.write_text(
        parsed_snapshot.model_dump_json(indent=2) + "\n",
        encoding="utf-8",
    )

    manifest_path = build_serving_bundle(
        parsed_snapshot_path=parsed_snapshot_path,
        analysis_root=tmp_path / "analysis-artifacts",
        serving_root=tmp_path / "serving",
        taxonomy_version="2026.1",
        quality_policy=QUALITY_POLICY,
    )
    data_health = DataHealthPayload.model_validate_json(
        (manifest_path.parent / "data-health.json").read_text(encoding="utf-8")
    )

    assert data_health.schema_version == "1.1"
    assert data_health.unstructured_source_entries_truncated is False
    assert [entry.model_dump(mode="json") for entry in data_health.unstructured_source_entries] == [
        {
            "issue_id": missing_url_issue.issue_id,
            "source_id": missing_url_issue.source_id,
            "source_path": missing_url_issue.source_path,
            "line_number": missing_url_issue.line_number,
            "severity": missing_url_issue.severity,
            "code": missing_url_issue.code,
            "message": missing_url_issue.message,
            "raw_markdown": missing_url_issue.raw_markdown,
            "raw_markdown_truncated": False,
        }
    ]
    metrics = {metric.metric_id: metric for metric in data_health.metrics}
    assert metrics["source_parse_coverage"].value == 0.5
    assert metrics["unparsed_source_entries"].value == 1


def _source_record(
    *,
    project_id: str,
    project_name: str,
    project_url: str,
    collected_on: str,
    line_number: int,
) -> SourceRecord:
    suffix = project_id.removeprefix("project-")
    return SourceRecord(
        source_record_id=f"record-{suffix}",
        source_snapshot_id="source-aaaaaaaaaaaaaaaa",
        source_revision="a" * 40,
        source_id="consumer",
        source_path="README.md",
        source_board="general",
        archived_source=False,
        line_start=line_number,
        line_end=line_number,
        collected_on=collected_on,
        developer_id=f"developer-{suffix}",
        developer_name=f"{project_name} Developer",
        developer_links=[],
        project_id=project_id,
        project_name=project_name,
        project_url=project_url,
        canonical_project_url=f"{project_url}/",
        project_status="active",
        project_description=f"{project_name} source description",
        more_information_urls=[],
        raw_markdown=f"* {project_name}",
    )


def test_drilldowns_bound_dense_later_shards_and_preserve_row_lookup() -> None:
    rows = [{"row_index": i, "project_ids": ["project-" + "a" * 20] * 500} for i in range(100)]
    for row in rows[:50]:
        row["project_ids"] = []
    assert serving_module._drilldown_shard_size(rows[:50]) == 50
    size = serving_module._drilldown_shard_size(rows)
    assert 0 < size < 50
    for i, row in enumerate(rows):
        start = i // size * size
        shard = rows[start : start + size]
        assert shard[i % size] == row
        assert len(json.dumps(shard).encode()) < serving_module.BROWSER_MAX_DOCUMENT_BYTES


def test_snapshot_preview_bounds_metadata_without_mutating_full_dataset() -> None:
    ids = [f"snapshot.pricing_model.price-{index}.share" for index in range(4000)]
    spec = {
        "chart_id": "chart-snapshot-pricing_model",
        "metric_ids": ids,
        "provenance": {"metric_versions": dict.fromkeys(ids, 2), "analytics_run_id": "run"},
    }
    dataset = {"rows": [{"category": key} for key in ids], "metric_ids": ids}
    preview = serving_module._chart_preview_spec(spec, dataset, 500)
    assert preview["metric_ids"] == ids[:500]
    assert list(preview["provenance"]["metric_versions"]) == ids[:500]
    assert preview["provenance"]["analytics_run_id"] == "run"
    assert len(spec["provenance"]["metric_versions"]) == len(dataset["rows"]) == 4000
    assert serving_module._chart_preview_spec(spec, dataset, 4000) == spec
    series = {**spec, "chart_id": "chart-series-pricing_model"}
    assert serving_module._chart_preview_spec(series, dataset, 500) == series
    with pytest.raises(ValueError, match="metric/row mismatch"):
        serving_module._chart_preview_spec(spec, {**dataset, "rows": []}, 1)


def test_serving_bundle_is_versioned_checksummed_and_idempotent(
    tmp_path: Path,
    monkeypatch,
) -> None:
    quality_policy = QUALITY_POLICY.model_copy(deep=True)
    quality_policy.publication_guardrails.minimum_projects_per_digest = 1
    parsed_snapshot = ParsedSourceSnapshot(
        source_snapshot_id="source-aaaaaaaaaaaaaaaa",
        source_revision="a" * 40,
        parsed_at="2026-07-29T00:00:00Z",
        detected_project_entry_count=2,
        records=[
            _source_record(
                project_id="project-deadbeef",
                project_name="示例项目",
                project_url="https://example.com",
                collected_on="2026-07-29",
                line_number=10,
            ),
            _source_record(
                project_id="project-cafebabe",
                project_name="未分析项目",
                project_url="https://other.example.com",
                collected_on="2026-07-01",
                line_number=20,
            ),
        ],
    )
    parsed_snapshot_path = tmp_path / "parsed-source-snapshot.json"
    parsed_snapshot_path.write_text(
        json.dumps(parsed_snapshot.model_dump(mode="json"), ensure_ascii=False),
        encoding="utf-8",
    )
    analysis_directory = (
        tmp_path / "analysis-artifacts" / "project-deadbeef" / "analysis-project-deadbeef-20260729"
    )
    shutil.copytree(ANALYSIS_BUNDLE_FIXTURE, analysis_directory)
    analysis_path = analysis_directory / "project-analysis.json"
    analysis = json.loads(analysis_path.read_text(encoding="utf-8"))
    analysis["project_id"] = "project-deadbeef"
    analysis["analysis_id"] = "analysis-project-deadbeef-20260729"
    analysis_path.write_text(
        json.dumps(analysis, ensure_ascii=False),
        encoding="utf-8",
    )
    for filename in ("evidence.json", "agent-run.json"):
        artifact_path = analysis_directory / filename
        artifact = json.loads(artifact_path.read_text(encoding="utf-8"))
        artifact["project_id"] = "project-deadbeef"
        if filename == "agent-run.json":
            artifact["source_fingerprint"] = analysis_input_fingerprint(
                source_record_input(parsed_snapshot.records[0])
            )
        artifact_path.write_text(
            json.dumps(artifact, ensure_ascii=False),
            encoding="utf-8",
        )
    source_snapshots_path = analysis_directory / "source-snapshots.json"
    source_snapshots = json.loads(source_snapshots_path.read_text(encoding="utf-8"))
    source_snapshots["project_id"] = "project-deadbeef"
    source_snapshots_path.write_text(
        json.dumps(source_snapshots, ensure_ascii=False),
        encoding="utf-8",
    )
    agent_run = json.loads((analysis_directory / "agent-run.json").read_text(encoding="utf-8"))
    (analysis_directory / "review-resolution.json").write_text(
        json.dumps(
            {
                "schema_version": "1.0",
                "job_id": agent_run["job_id"],
                "run_id": "test-run",
                "project_id": "project-deadbeef",
                "resolution": "requeue_after_review",
                "reviewer_note": "Corrected an explicit review request.",
                "initial_disposition": "review_required",
                "initial_reasons": ["Agent requested human review."],
                "initial_bundle_sha256": "a" * 64,
                "resolved_bundle_sha256": "b" * 64,
                "content_changed": True,
                "resolved_at": "2026-07-29T00:30:00Z",
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    research_attempts = ResearchAttemptLedger(
        job_id=agent_run["job_id"],
        run_id="test-run",
        project_id="project-deadbeef",
        base_max_attempts=1,
        attempt_timeout_minutes=120,
        attempts=[
            ResearchAttempt(
                attempt_number=1,
                started_at="2026-07-29T00:15:00Z",
                completed_at="2026-07-29T00:20:00Z",
                outcome=ResearchAttemptOutcome.INTERRUPTED,
                failure_code="attempt_timeout",
                failure_message="The research attempt exceeded its time budget.",
            ),
            ResearchAttempt(
                attempt_number=2,
                started_at="2026-07-29T00:21:00Z",
                completed_at="2026-07-29T00:30:00Z",
                outcome=ResearchAttemptOutcome.SUCCESS,
            ),
        ],
        retry_authorizations=[
            ResearchRetryAuthorization(
                authorized_at="2026-07-29T00:20:30Z",
                additional_attempts=1,
                note="Owner authorized one additional bounded attempt.",
            )
        ],
    )
    (analysis_directory / RESEARCH_ATTEMPT_LEDGER_FILENAME).write_text(
        research_attempts.model_dump_json(indent=2) + "\n",
        encoding="utf-8",
    )
    link_health_snapshot = LinkHealthSnapshot(
        snapshot_id="link-health-aaaaaaaaaaaaaaaaaaaa",
        source_snapshot_id=parsed_snapshot.source_snapshot_id,
        source_revision=parsed_snapshot.source_revision,
        policy_version="test",
        project_identity_fingerprint=project_identity_fingerprint(parsed_snapshot),
        generated_at="2026-07-29T00:30:00Z",
        records=[
            ProjectLinkHealth(
                project_id="project-deadbeef",
                url="https://example.com/",
                status="healthy",
                checked_at="2026-07-29T00:30:00Z",
                status_code=200,
                response_time_ms=10,
                consecutive_failures=0,
            ),
            ProjectLinkHealth(
                project_id="project-cafebabe",
                url="https://other.example.com/",
                status="unreachable",
                checked_at="2026-07-29T00:30:00Z",
                response_time_ms=20,
                error_kind="timeout",
                consecutive_failures=1,
            ),
        ],
        summary=LinkHealthSummary(
            total_project_count=2,
            checked_project_count=2,
            checked_this_run_count=2,
            reachable_project_count=1,
            failing_project_count=1,
            confirmed_unreachable_count=0,
            provisional_unreachable_count=1,
            unsafe_url_count=0,
            check_coverage=1,
            reachable_share=0.5,
        ),
    )
    link_health_snapshot_path = tmp_path / "link-health.json"
    link_health_snapshot_path.write_text(
        link_health_snapshot.model_dump_json(indent=2) + "\n",
        encoding="utf-8",
    )
    serving_root = tmp_path / "serving"

    manifest_path = build_serving_bundle(
        parsed_snapshot_path=parsed_snapshot_path,
        analysis_root=tmp_path / "analysis-artifacts",
        serving_root=serving_root,
        taxonomy_version="2026.1",
        quality_policy=quality_policy,
        link_health_snapshot_path=link_health_snapshot_path,
    )
    manifest = ServingManifest.model_validate_json(manifest_path.read_text(encoding="utf-8"))
    overview = OverviewPayload.model_validate_json(
        (manifest_path.parent / "overview.json").read_text(encoding="utf-8")
    )
    project_index = ProjectIndexPayload.model_validate_json(
        (manifest_path.parent / "projects.json").read_text(encoding="utf-8")
    )
    raw_project_index = json.loads(
        (manifest_path.parent / "projects.json").read_text(encoding="utf-8")
    )
    reports = ReportsPayload.model_validate_json(
        (manifest_path.parent / "reports.json").read_text(encoding="utf-8")
    )
    analysis_health = AnalysisHealthPayload.model_validate_json(
        (manifest_path.parent / "analysis-health.json").read_text(encoding="utf-8")
    )
    project_detail = json.loads(
        (manifest_path.parent / "projects/project-deadbeef.json").read_text(encoding="utf-8")
    )
    data_health = DataHealthPayload.model_validate_json(
        (manifest_path.parent / "data-health.json").read_text(encoding="utf-8")
    )
    version_history = VersionHistoryPayload.model_validate_json(
        (manifest_path.parent / "version-history.json").read_text(encoding="utf-8")
    )
    current = CurrentServingVersion.model_validate_json(
        (serving_root / "current.json").read_text(encoding="utf-8")
    )

    assert manifest.data_version == current.data_version
    assert current.manifest_path == "current/manifest.json"
    assert manifest_path == serving_root / current.manifest_path
    assert overview.meta.sample_size == 2
    assert overview.meta.analyzed_sample_size == 1
    assert overview.meta.source_snapshot_generated_at == parsed_snapshot.parsed_at
    assert overview.meta.generated_at >= overview.meta.source_snapshot_generated_at
    assert len(project_index.projects) == 2
    analyzed_project = next(
        project for project in project_index.projects if project.analysis_status == "approved"
    )
    unanalyzed_project = next(
        project for project in project_index.projects if project.analysis_status == "not_analyzed"
    )
    assert analyzed_project.usage_contexts == ["product_research"]
    assert analyzed_project.analysis_agent == "codex"
    assert analyzed_project.analysis_model == "gpt-5.6"
    assert analyzed_project.analysis_prompt_version == "project-research-2.0"
    assert unanalyzed_project.usage_contexts == []
    assert unanalyzed_project.analysis_model is None
    raw_unanalyzed_project = next(
        project
        for project in raw_project_index["projects"]
        if project["analysis_status"] == "not_analyzed"
    )
    assert "why_it_matters" not in raw_unanalyzed_project
    assert "analysis_model" not in raw_unanalyzed_project
    assert len(reports.reports) == 1
    assert reports.reports[0].project_count == 1
    assert reports.reports[0].claim_count == reports.reports[0].supported_claim_count
    assert reports.reports[0].evidence_coverage == 1
    assert reports.reports[0].projects[0].project_id == "project-deadbeef"
    assert analysis_health.meta.analyzed_sample_size == 1
    assert "research_attempts" not in project_detail["project"]
    assert project_detail["project"]["primary_link_health"]["status"] == "reachable"
    assert data_health.link_health_snapshot_id == link_health_snapshot.snapshot_id
    assert {item.project_id: item.status for item in data_health.project_links} == {
        "project-cafebabe": "pending_recheck",
        "project-deadbeef": "reachable",
    }
    data_health_metrics = {metric.metric_id: metric for metric in data_health.metrics}
    assert data_health_metrics["reachable_link_share"].label == "站点存在率（含限制自动检查）"
    assert data_health_metrics["provisional_unreachable_links"].value == 1
    assert data_health_metrics["provisional_unreachable_links"].denominator == 2
    assert version_history.current_data_version == manifest.data_version
    assert len(version_history.versions) == 1
    assert version_history.versions[0].project_count == 2
    assert version_history.versions[0].analyzed_project_count == 1
    assert version_history.versions[0].analysis_coverage == 0.5
    assert version_history.versions[0].claim_count == 3
    assert version_history.versions[0].evidence_snapshot_coverage == 1
    assert version_history.versions[0].source_snapshot_generated_at == parsed_snapshot.parsed_at
    assert (
        next(
            metric for metric in data_health.metrics if metric.metric_id == "source_parse_coverage"
        ).value
        == 1
    )
    assert analysis_health.recent_runs[0].project_id == "project-deadbeef"
    assert analysis_health.recent_runs[0].evidence_count == 2
    assert analysis_health.recent_runs[0].snapshot_evidence_count == 2
    assert analysis_health.recent_runs[0].reasoning_effort is None
    reasoning_distribution = next(
        distribution
        for distribution in analysis_health.distributions
        if distribution.dimension == "reasoning_effort"
    )
    assert [(item.value, item.count) for item in reasoning_distribution.items] == [
        ("unrecorded", 1)
    ]
    assert analysis_health.recent_runs[0].attempt_history_available is True
    assert analysis_health.recent_runs[0].attempt_count == 2
    assert analysis_health.recent_runs[0].interrupted_attempt_count == 1
    assert analysis_health.recent_runs[0].retry_authorization_count == 1
    assert analysis_health.recent_runs[0].usage_status == "unavailable"
    assert analysis_health.recent_runs[0].review_status == "reviewed_corrected"
    assert (
        next(
            metric
            for metric in analysis_health.metrics
            if metric.metric_id == "claim_evidence_coverage"
        ).value
        == 1
    )
    evidence_snapshot_coverage = next(
        metric
        for metric in analysis_health.metrics
        if metric.metric_id == "evidence_snapshot_coverage"
    )
    assert evidence_snapshot_coverage.value == 1
    assert evidence_snapshot_coverage.numerator == 2
    assert evidence_snapshot_coverage.denominator == 2
    assert (
        next(
            metric
            for metric in analysis_health.metrics
            if metric.metric_id == "usage_telemetry_coverage"
        ).value
        == 0
    )
    assert (
        next(
            metric
            for metric in analysis_health.metrics
            if metric.metric_id == "attempt_history_coverage"
        ).value
        == 1
    )
    assert (
        next(
            metric
            for metric in analysis_health.metrics
            if metric.metric_id == "unsuccessful_attempt_rate"
        ).value
        == 0.5
    )
    assert (
        next(
            metric
            for metric in analysis_health.metrics
            if metric.metric_id == "retried_analysis_rate"
        ).value
        == 1
    )
    assert (
        next(
            metric
            for metric in analysis_health.metrics
            if metric.metric_id == "retry_authorizations"
        ).value
        == 1
    )
    assert (
        next(
            metric for metric in analysis_health.metrics if metric.metric_id == "human_review_rate"
        ).value
        == 1
    )
    assert (
        next(
            metric
            for metric in analysis_health.metrics
            if metric.metric_id == "review_correction_rate"
        ).value
        == 1
    )
    assert {project.analysis_status for project in project_index.projects} == {
        "approved",
        "not_analyzed",
    }
    assert all((manifest_path.parent / file.path).is_file() for file in manifest.files)

    repeated_manifest_path = build_serving_bundle(
        parsed_snapshot_path=parsed_snapshot_path,
        analysis_root=tmp_path / "analysis-artifacts",
        serving_root=serving_root,
        taxonomy_version="2026.1",
        quality_policy=quality_policy,
        link_health_snapshot_path=link_health_snapshot_path,
    )

    assert repeated_manifest_path == manifest_path
    assert len([path for path in serving_root.iterdir() if path.is_dir()]) == 1

    public_data_root = tmp_path / "public-data"
    browser_manifest_path = publish_frontend_bundle(
        serving_manifest_path=manifest_path,
        public_data_root=public_data_root,
    )
    browser_manifest = ServingManifest.model_validate_json(
        browser_manifest_path.read_text(encoding="utf-8")
    )

    browser_paths = {file.path for file in browser_manifest.files}
    assert {
        "analysis-health.json",
        "data-health.json",
        "analytics/overview.json",
        "analytics/trends.json",
        "analytics/landscape.json",
        "analytics/associations/index.json",
        "analytics/chart-datasets/index.json",
        "analytics/charts/index.json",
        "analytics/matrices/index.json",
        "analytics/signals/index.json",
        "macro-reports/index.json",
        "overview.json",
        "presentation-coverage.json",
        "presentation-coverage-summary.json",
        "presentation.json",
        "projection.json",
        "projects/index.json",
        "projects/references.json",
        "projects/pages/001.json",
        "projects/search/001.json",
        "reports.json",
        "research/index.json",
        "version-history.json",
        "projects/project-deadbeef.json",
        "projects/project-cafebabe.json",
    }.issubset(browser_paths)
    assert "analytics.json" not in browser_paths
    assert "projects.json" not in browser_paths
    assert not any("observations" in PurePosixPath(path).parts for path in browser_paths)
    assert not any("association-rules" in PurePosixPath(path).parts for path in browser_paths)
    load_web_release_submission(browser_manifest_path)
    assert not (browser_manifest_path.parent / "canonical.json").exists()
    assert (browser_manifest_path.parent / "projects/project-cafebabe.json").is_file()
    presentation = PresentationPayload.model_validate_json(
        (browser_manifest_path.parent / "presentation.json").read_text(encoding="utf-8")
    )
    assert [module.module_id for module in presentation.modules] == [
        "overview",
        "projects",
        "analytics",
        "reports",
    ]
    coverage = PresentationCoverageManifest.model_validate_json(
        (browser_manifest_path.parent / "presentation-coverage.json").read_text(encoding="utf-8")
    )
    assert coverage.complete
    assert all(entry.surfaced == entry.total for entry in coverage.entries)
    assert all(
        file.byte_count <= serving_module.BROWSER_MAX_DOCUMENT_BYTES
        for file in browser_manifest.files
    )
    coverage_summary = json.loads(
        (browser_manifest_path.parent / "presentation-coverage-summary.json").read_text(
            encoding="utf-8"
        )
    )
    assert coverage_summary["complete"]
    assert coverage_summary["result_type_count"] == len(coverage.entries)
    assert coverage_summary["surfaced"] == coverage_summary["total"]
    browser_analytics = json.loads(
        (browser_manifest_path.parent / "analytics" / "trends.json").read_text(encoding="utf-8")
    )
    assert browser_analytics["research"]["observations"] == []
    assert browser_analytics["association_rules"] == []
    assert browser_analytics["similar_projects"] == []
    AnalyticsPayload.model_validate(browser_analytics)
    assert "chart_datasets" in browser_analytics["research"]
    assert "chart_specs" in browser_analytics["research"]
    obsolete_version_directory = public_data_root / f"data-{'a' * 20}"
    obsolete_version_directory.mkdir()
    (obsolete_version_directory / "stale.json").write_text("{}", encoding="utf-8")
    protected_directory = public_data_root / "data-owner-assets"
    protected_directory.mkdir()
    assert (
        publish_frontend_bundle(
            serving_manifest_path=manifest_path,
            public_data_root=public_data_root,
        )
        == browser_manifest_path
    )
    assert not obsolete_version_directory.exists()
    assert protected_directory.is_dir()
    locked_version_directory = public_data_root / f"data-{'b' * 20}"
    locked_version_directory.mkdir()
    real_rmtree = serving_module.shutil.rmtree

    def reject_locked_version(path, *arguments, **options):
        if Path(path) == locked_version_directory:
            raise PermissionError("simulated local preview lock")
        return real_rmtree(path, *arguments, **options)

    monkeypatch.setattr(serving_module.shutil, "rmtree", reject_locked_version)
    assert (
        publish_frontend_bundle(
            serving_manifest_path=manifest_path,
            public_data_root=public_data_root,
        )
        == browser_manifest_path
    )
    assert locked_version_directory.is_dir()
    monkeypatch.setattr(serving_module.shutil, "rmtree", real_rmtree)

    # Reports arrive after the statistical snapshot. The same data version must
    # refresh only the projection and keep its previous copy on a failed swap.
    before_reports = browser_manifest_path.read_bytes()
    with monkeypatch.context() as patch:
        patch.setattr(
            serving_module,
            "_load_macro_report_presentations",
            lambda **kwargs: [{"report": {"report_type": "weekly"}}],
        )
        with monkeypatch.context() as failure:

            def reject_swap(*args):
                raise PermissionError("test swap failure")

            failure.setattr(serving_module, "_promote_staged_directory", reject_swap)
            with pytest.raises(PermissionError, match="test swap failure"):
                publish_frontend_bundle(
                    serving_manifest_path=manifest_path, public_data_root=public_data_root
                )
            assert browser_manifest_path.read_bytes() == before_reports
        publish_frontend_bundle(
            serving_manifest_path=manifest_path, public_data_root=public_data_root
        )
        assert browser_manifest_path.read_bytes() != before_reports
        refreshed = json.loads(
            (browser_manifest_path.parent / "presentation-coverage.json").read_text("utf-8")
        )
        assert any(
            row["result_type"] == "archived_weekly_reports" and row["total"] == 1
            for row in refreshed["entries"]
        )

    changed_snapshot = parsed_snapshot.model_copy(deep=True)
    changed_snapshot.source_snapshot_id = "source-bbbbbbbbbbbbbbbb"
    changed_snapshot.source_revision = "b" * 40
    changed_snapshot.records[0].source_snapshot_id = changed_snapshot.source_snapshot_id
    changed_snapshot.records[0].source_revision = changed_snapshot.source_revision
    changed_snapshot.records[0].project_description = "项目说明发生实质变化"
    changed_snapshot_path = tmp_path / "changed-source-snapshot.json"
    changed_snapshot_path.write_text(
        json.dumps(changed_snapshot.model_dump(mode="json"), ensure_ascii=False),
        encoding="utf-8",
    )
    changed_manifest_path = build_serving_bundle(
        parsed_snapshot_path=changed_snapshot_path,
        analysis_root=tmp_path / "analysis-artifacts",
        serving_root=serving_root,
        taxonomy_version="2026.1",
        quality_policy=quality_policy,
    )
    changed_projects = ProjectIndexPayload.model_validate_json(
        (changed_manifest_path.parent / "projects.json").read_text(encoding="utf-8")
    )
    changed_analytics = AnalyticsPayload.model_validate_json(
        (changed_manifest_path.parent / "analytics.json").read_text(encoding="utf-8")
    )
    changed_reports = ReportsPayload.model_validate_json(
        (changed_manifest_path.parent / "reports.json").read_text(encoding="utf-8")
    )
    changed_analysis_health = AnalysisHealthPayload.model_validate_json(
        (changed_manifest_path.parent / "analysis-health.json").read_text(encoding="utf-8")
    )

    assert changed_manifest_path == manifest_path
    assert changed_projects.meta.data_version != current.data_version
    assert (
        next(
            project
            for project in changed_projects.projects
            if project.project_id == "project-deadbeef"
        ).analysis_status
        == "stale"
    )
    assert changed_analytics.meta.analyzed_sample_size == 0
    assert changed_analytics.association_rules == []
    assert changed_reports.reports == []
    assert changed_analysis_health.recent_runs == []
    changed_version_history = VersionHistoryPayload.model_validate_json(
        (changed_manifest_path.parent / "version-history.json").read_text(encoding="utf-8")
    )
    assert [snapshot.data_version for snapshot in changed_version_history.versions] == [
        changed_projects.meta.data_version,
    ]
    assert manifest_path.parent.name == "current"
    assert [snapshot.analyzed_project_count for snapshot in changed_version_history.versions] == [
        0,
    ]

    changed_browser_manifest_path = publish_frontend_bundle(
        serving_manifest_path=changed_manifest_path,
        public_data_root=public_data_root,
    )
    assert (changed_browser_manifest_path.parent / "projects/project-deadbeef.json").is_file()
    assert not browser_manifest_path.parent.exists()
    assert protected_directory.is_dir()

    monkeypatch.setattr(serving_module, "SERVING_GENERATOR_VERSION", "next-test-version")
    next_generator_manifest_path = build_serving_bundle(
        parsed_snapshot_path=parsed_snapshot_path,
        analysis_root=tmp_path / "analysis-artifacts",
        serving_root=serving_root,
        taxonomy_version="2026.1",
        quality_policy=quality_policy,
    )

    assert next_generator_manifest_path == manifest_path
    assert len([path for path in serving_root.iterdir() if path.is_dir()]) == 1
    next_version_history = VersionHistoryPayload.model_validate_json(
        (next_generator_manifest_path.parent / "version-history.json").read_text(encoding="utf-8")
    )
    assert len(next_version_history.versions) == 1
    assert next_version_history.current_data_version not in {
        current.data_version,
        changed_projects.meta.data_version,
    }
    assert (
        next_version_history.current_data_version
        == json.loads(next_generator_manifest_path.read_text(encoding="utf-8"))["data_version"]
    )


@pytest.mark.skipif(
    not Path("apps/web/public/data/current.json").is_file(),
    reason="requires the private compiled Web publication",
)
def test_repository_public_data_keeps_only_the_current_deployable_bundle() -> None:
    public_data_root = Path("apps/web/public/data")
    current = CurrentServingVersion.model_validate_json(
        (public_data_root / "current.json").read_text(encoding="utf-8")
    )
    retained_versions = {
        directory.name
        for directory in public_data_root.iterdir()
        if directory.is_dir() and FRONTEND_DATA_VERSION_PATTERN.fullmatch(directory.name)
    }

    assert retained_versions == {current.data_version}


def test_version_history_accepts_legacy_snapshots_without_source_time() -> None:
    history = VersionHistoryPayload.model_validate(
        {
            "current_data_version": "data-legacy",
            "versions": [
                {
                    "data_version": "data-legacy",
                    "generated_at": "2026-07-28T00:00:00Z",
                    "source_revision": "a" * 40,
                    "taxonomy_version": "2026.1",
                    "quality_policy_version": "1.1",
                    "project_count": 10,
                    "analyzed_project_count": 2,
                    "analysis_coverage": 0.2,
                    "claim_count": 4,
                    "evidence_count": 3,
                    "claim_evidence_coverage": 1.0,
                    "human_review_rate": 0.0,
                    "link_check_coverage": 0.5,
                }
            ],
            "limitations": [],
        }
    )

    assert history.versions[0].source_snapshot_generated_at is None
    assert history.versions[0].evidence_snapshot_coverage is None

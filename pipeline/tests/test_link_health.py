from __future__ import annotations

from datetime import datetime, timedelta, timezone
from urllib.error import HTTPError

import cid_insights.link_health as link_health
import pytest
from cid_insights.contracts.link_health import (
    LinkHealthPolicy,
    LinkHealthSnapshot,
    LinkProbeResult,
)
from cid_insights.contracts.source import ParsedSourceSnapshot, SourceRecord
from cid_insights.link_health import (
    build_link_health_snapshot,
    link_health_project_changes,
    link_health_snapshot_matches_source,
    probe_project_url,
)


def _record(project_id: str, url: str, line_number: int) -> SourceRecord:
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
        collected_on="2026-07-29",
        developer_id=f"developer-{suffix}",
        developer_name=f"Developer {suffix}",
        developer_links=[],
        project_id=project_id,
        project_name=f"Project {suffix}",
        project_url=url,
        canonical_project_url=url,
        project_status="active",
        project_description="Description",
        more_information_urls=[],
        raw_markdown=f"* Project {suffix}",
    )


def _snapshot() -> ParsedSourceSnapshot:
    return ParsedSourceSnapshot(
        source_snapshot_id="source-aaaaaaaaaaaaaaaa",
        source_revision="a" * 40,
        parsed_at="2026-07-29T00:00:00Z",
        detected_project_entry_count=2,
        records=[
            _record("project-aaaaaaaa", "https://a.example/", 10),
            _record("project-bbbbbbbb", "https://b.example/", 20),
        ],
    )


def _single_project_snapshot() -> ParsedSourceSnapshot:
    snapshot = _snapshot()
    return snapshot.model_copy(
        update={
            "detected_project_entry_count": 1,
            "records": snapshot.records[:1],
        }
    )


def _policy(**updates) -> LinkHealthPolicy:
    values = {
        "version": "test",
        "maximum_checks_per_run": 1,
        "concurrency": 1,
        "timeout_seconds": 1,
        "confirmation_failures": 2,
        "healthy_recheck_hours": 168,
        "confirmed_recheck_hours": 1,
    }
    values.update(updates)
    return LinkHealthPolicy.model_validate(values)


def _reconciled_link_health_snapshot() -> LinkHealthSnapshot:
    return LinkHealthSnapshot.model_validate(
        {
            "snapshot_id": "link-health-aaaaaaaaaaaaaaaa",
            "source_snapshot_id": "source-aaaaaaaaaaaaaaaa",
            "source_revision": "a" * 40,
            "policy_version": "test",
            "generated_at": "2026-07-29T00:00:00Z",
            "records": [
                {
                    "project_id": "project-aaaaaaaa",
                    "url": "https://a.example/",
                    "status": "healthy",
                    "checked_at": "2026-07-29T00:00:00Z",
                    "status_code": 200,
                    "response_time_ms": 1,
                    "consecutive_failures": 0,
                },
                {
                    "project_id": "project-bbbbbbbb",
                    "url": "https://b.example/",
                    "status": "restricted",
                    "checked_at": "2026-07-29T00:00:00Z",
                    "status_code": 403,
                    "response_time_ms": 1,
                    "consecutive_failures": 0,
                },
                {
                    "project_id": "project-cccccccc",
                    "url": "https://c.example/",
                    "status": "unreachable",
                    "checked_at": "2026-07-29T00:00:00Z",
                    "response_time_ms": 1,
                    "error_kind": "timeout",
                    "consecutive_failures": 1,
                },
                {
                    "project_id": "project-dddddddd",
                    "url": "http://127.0.0.1/",
                    "status": "unsafe",
                    "checked_at": "2026-07-29T00:00:00Z",
                    "response_time_ms": 0,
                    "error_kind": "unsafe_url",
                    "consecutive_failures": 0,
                },
            ],
            "events": [],
            "summary": {
                "total_project_count": 4,
                "checked_project_count": 4,
                "checked_this_run_count": 4,
                "reachable_project_count": 2,
                "failing_project_count": 1,
                "confirmed_unreachable_count": 0,
                "provisional_unreachable_count": 1,
                "unsafe_url_count": 1,
                "check_coverage": 1,
                "reachable_share": 2 / 3,
            },
        }
    )


def test_link_failure_requires_two_runs_and_recovery_creates_an_event() -> None:
    parsed_snapshot = _single_project_snapshot()
    now = datetime(2026, 7, 29, tzinfo=timezone.utc)

    def unreachable_probe(_url: str, _policy: LinkHealthPolicy) -> LinkProbeResult:
        return LinkProbeResult(
            status="unreachable",
            response_time_ms=20,
            error_kind="timeout",
            error_message="timed out",
        )

    first = build_link_health_snapshot(
        parsed_snapshot=parsed_snapshot,
        previous_snapshot=None,
        policy=_policy(),
        probe=unreachable_probe,
        now=now,
    )

    assert first.summary.checked_this_run_count == 1
    assert first.summary.check_coverage == 1
    assert first.summary.provisional_unreachable_count == 1
    assert first.records[0].consecutive_failures == 1
    assert not first.records[0].confirmed_unreachable
    assert first.events == []

    second = build_link_health_snapshot(
        parsed_snapshot=parsed_snapshot,
        previous_snapshot=first,
        policy=_policy(),
        probe=unreachable_probe,
        now=now + timedelta(hours=2),
    )

    assert second.records[0].confirmed_unreachable
    assert second.summary.provisional_unreachable_count == 0
    assert [event.kind for event in second.events] == ["confirmed_unreachable"]
    changes = link_health_project_changes(
        snapshot=second,
        parsed_snapshot=parsed_snapshot,
    )
    assert [change.kind.value for change in changes] == ["link_unreachable"]
    assert changes[0].current_source_record_id == "record-aaaaaaaa"

    def healthy_probe(_url: str, _policy: LinkHealthPolicy) -> LinkProbeResult:
        return LinkProbeResult(
            status="healthy",
            status_code=200,
            final_url="https://a.example/",
            response_time_ms=10,
        )

    recovered = build_link_health_snapshot(
        parsed_snapshot=parsed_snapshot,
        previous_snapshot=second,
        policy=_policy(),
        probe=healthy_probe,
        now=now + timedelta(hours=4),
    )

    assert recovered.records[0].consecutive_failures == 0
    assert recovered.summary.provisional_unreachable_count == 0
    assert [event.kind for event in recovered.events] == ["recovered"]
    assert [
        change.kind.value
        for change in link_health_project_changes(
            snapshot=recovered,
            parsed_snapshot=parsed_snapshot,
        )
    ] == ["link_recovered"]


def test_unexpected_probe_failure_is_isolated_to_one_project() -> None:
    def broken_probe(_url: str, _policy: LinkHealthPolicy) -> LinkProbeResult:
        raise RuntimeError("adapter crashed")

    snapshot = build_link_health_snapshot(
        parsed_snapshot=_snapshot(),
        previous_snapshot=None,
        policy=_policy(maximum_checks_per_run=2, concurrency=2),
        probe=broken_probe,
        now=datetime(2026, 7, 29, tzinfo=timezone.utc),
    )

    assert snapshot.summary.checked_this_run_count == 2
    assert snapshot.summary.failing_project_count == 2
    assert snapshot.summary.provisional_unreachable_count == 2
    assert {record.error_kind for record in snapshot.records} == {"probe_failure"}


def test_new_confirmations_are_bounded_per_run() -> None:
    def unreachable_probe(_url: str, _policy: LinkHealthPolicy) -> LinkProbeResult:
        return LinkProbeResult(
            status="unreachable",
            response_time_ms=1,
            error_kind="timeout",
        )

    now = datetime(2026, 7, 29, tzinfo=timezone.utc)
    policy = _policy(
        maximum_checks_per_run=2,
        maximum_new_confirmations_per_run=1,
    )
    first = build_link_health_snapshot(
        parsed_snapshot=_snapshot(),
        previous_snapshot=None,
        policy=policy,
        probe=unreachable_probe,
        now=now,
    )
    second = build_link_health_snapshot(
        parsed_snapshot=_snapshot(),
        previous_snapshot=first,
        policy=policy,
        probe=unreachable_probe,
        now=now + timedelta(hours=2),
    )

    assert sum(record.confirmed_unreachable for record in second.records) == 1
    assert second.summary.provisional_unreachable_count == 1
    assert [event.kind for event in second.events] == ["confirmed_unreachable"]


def test_provisional_failures_are_rechecked_and_reset_after_policy_change() -> None:
    parsed_snapshot = _single_project_snapshot()
    now = datetime(2026, 7, 29, tzinfo=timezone.utc)

    def unreachable_probe(_url: str, _policy: LinkHealthPolicy) -> LinkProbeResult:
        return LinkProbeResult(
            status="unreachable",
            status_code=404,
            response_time_ms=1,
            error_kind="http_error",
        )

    first = build_link_health_snapshot(
        parsed_snapshot=parsed_snapshot,
        previous_snapshot=None,
        policy=_policy(version="old"),
        probe=unreachable_probe,
        now=now,
    )
    migrated = build_link_health_snapshot(
        parsed_snapshot=parsed_snapshot,
        previous_snapshot=first,
        policy=_policy(version="new"),
        probe=unreachable_probe,
        now=now + timedelta(minutes=1),
    )

    assert migrated.summary.checked_this_run_count == 1
    assert migrated.records[0].probe_policy_version == "new"
    assert migrated.records[0].consecutive_failures == 1
    assert not migrated.records[0].confirmed_unreachable
    assert migrated.events == []


def test_unchecked_projects_take_priority_over_policy_migration_rechecks() -> None:
    parsed_snapshot = _snapshot()
    now = datetime(2026, 7, 29, tzinfo=timezone.utc)

    first = build_link_health_snapshot(
        parsed_snapshot=parsed_snapshot,
        previous_snapshot=None,
        policy=_policy(version="old"),
        probe=lambda _url, _policy: LinkProbeResult(
            status="unreachable",
            status_code=404,
            response_time_ms=1,
            error_kind="http_error",
        ),
        now=now,
    )
    migrated = build_link_health_snapshot(
        parsed_snapshot=parsed_snapshot,
        previous_snapshot=first,
        policy=_policy(version="new"),
        probe=lambda _url, _policy: LinkProbeResult(
            status="healthy",
            status_code=200,
            response_time_ms=1,
        ),
        now=now + timedelta(minutes=1),
    )

    records = {record.project_id: record for record in migrated.records}
    assert records["project-aaaaaaaa"].probe_policy_version == "old"
    assert records["project-aaaaaaaa"].status == "unreachable"
    assert records["project-bbbbbbbb"].probe_policy_version == "new"
    assert records["project-bbbbbbbb"].status == "healthy"


def test_policy_change_does_not_preempt_unchecked_projects_to_recheck_healthy_links() -> None:
    parsed_snapshot = _snapshot()
    now = datetime(2026, 7, 29, tzinfo=timezone.utc)
    calls = 0

    def healthy_probe(_url: str, _policy: LinkHealthPolicy) -> LinkProbeResult:
        nonlocal calls
        calls += 1
        return LinkProbeResult(
            status="healthy",
            status_code=200,
            response_time_ms=1,
        )

    first = build_link_health_snapshot(
        parsed_snapshot=parsed_snapshot,
        previous_snapshot=None,
        policy=_policy(version="old"),
        probe=healthy_probe,
        now=now,
    )
    unchanged = build_link_health_snapshot(
        parsed_snapshot=parsed_snapshot,
        previous_snapshot=first,
        policy=_policy(version="new"),
        probe=healthy_probe,
        now=now + timedelta(minutes=1),
    )

    records = {record.project_id: record for record in unchanged.records}
    assert calls == 2
    assert unchanged.summary.checked_this_run_count == 1
    assert records["project-aaaaaaaa"].probe_policy_version == "old"
    assert records["project-bbbbbbbb"].probe_policy_version == "new"


def test_confirmed_failures_remain_confirmed_when_the_probe_policy_changes() -> None:
    parsed_snapshot = _single_project_snapshot()
    now = datetime(2026, 7, 29, tzinfo=timezone.utc)

    def unreachable_probe(_url: str, _policy: LinkHealthPolicy) -> LinkProbeResult:
        return LinkProbeResult(
            status="unreachable",
            status_code=410,
            response_time_ms=1,
            error_kind="http_error",
        )

    first = build_link_health_snapshot(
        parsed_snapshot=parsed_snapshot,
        previous_snapshot=None,
        policy=_policy(version="old"),
        probe=unreachable_probe,
        now=now,
    )
    confirmed = build_link_health_snapshot(
        parsed_snapshot=parsed_snapshot,
        previous_snapshot=first,
        policy=_policy(version="old"),
        probe=unreachable_probe,
        now=now + timedelta(hours=2),
    )
    migrated = build_link_health_snapshot(
        parsed_snapshot=parsed_snapshot,
        previous_snapshot=confirmed,
        policy=_policy(version="new"),
        probe=unreachable_probe,
        now=now + timedelta(hours=4),
    )

    assert migrated.records[0].probe_policy_version == "new"
    assert migrated.records[0].consecutive_failures == 3
    assert migrated.records[0].confirmed_unreachable
    assert migrated.events == []


def test_legacy_summary_derives_the_provisional_failure_count() -> None:
    summary = link_health.LinkHealthSummary.model_validate(
        {
            "total_project_count": 4,
            "checked_project_count": 4,
            "checked_this_run_count": 0,
            "reachable_project_count": 1,
            "failing_project_count": 3,
            "confirmed_unreachable_count": 1,
            "unsafe_url_count": 0,
            "check_coverage": 1,
            "reachable_share": 0.25,
        }
    )

    assert summary.provisional_unreachable_count == 2


def test_summary_rejects_unreconciled_failure_counts() -> None:
    with pytest.raises(ValueError, match="must reconcile"):
        link_health.LinkHealthSummary(
            total_project_count=4,
            checked_project_count=4,
            checked_this_run_count=0,
            reachable_project_count=1,
            failing_project_count=3,
            confirmed_unreachable_count=1,
            provisional_unreachable_count=1,
            unsafe_url_count=0,
            check_coverage=1,
            reachable_share=0.25,
        )


@pytest.mark.parametrize(
    ("summary_updates", "expected_error"),
    [
        ({"checked_project_count": 3}, "checked project count"),
        ({"total_project_count": 3}, "total project count"),
        ({"checked_this_run_count": 5}, "checked this run count"),
        ({"reachable_project_count": 1}, "reachable project count"),
        (
            {
                "failing_project_count": 2,
                "provisional_unreachable_count": 2,
            },
            "failing project count",
        ),
        (
            {
                "confirmed_unreachable_count": 1,
                "provisional_unreachable_count": 0,
            },
            "confirmed unreachable count",
        ),
        ({"unsafe_url_count": 0}, "unsafe URL count"),
        ({"check_coverage": 0.75}, "check coverage"),
        ({"reachable_share": 0.5}, "reachable share"),
    ],
)
def test_snapshot_rejects_summary_values_that_do_not_match_records(
    summary_updates: dict[str, int | float],
    expected_error: str,
) -> None:
    payload = _reconciled_link_health_snapshot().model_dump(mode="json")
    payload["summary"].update(summary_updates)

    with pytest.raises(ValueError, match=expected_error):
        LinkHealthSnapshot.model_validate(payload)


def test_snapshot_rejects_duplicate_project_records() -> None:
    payload = _reconciled_link_health_snapshot().model_dump(mode="json")
    payload["records"][3]["project_id"] = payload["records"][0]["project_id"]

    with pytest.raises(ValueError, match="unique project IDs"):
        LinkHealthSnapshot.model_validate(payload)


@pytest.mark.parametrize("check_coverage", [0, 1])
def test_empty_snapshot_accepts_link_health_1_0_coverage_conventions(
    check_coverage: int,
) -> None:
    payload = _reconciled_link_health_snapshot().model_dump(mode="json")
    payload["records"] = []
    payload["summary"] = {
        "total_project_count": 0,
        "checked_project_count": 0,
        "checked_this_run_count": 0,
        "reachable_project_count": 0,
        "failing_project_count": 0,
        "confirmed_unreachable_count": 0,
        "provisional_unreachable_count": 0,
        "unsafe_url_count": 0,
        "check_coverage": check_coverage,
        "reachable_share": None,
    }

    LinkHealthSnapshot.model_validate(payload)


def test_probe_rejects_private_network_targets_without_requesting_them() -> None:
    result = probe_project_url("http://127.0.0.1/internal", _policy())

    assert result.status == "unsafe"
    assert result.error_kind == "unsafe_url"


def test_dns_resolution_to_private_network_is_rejected(monkeypatch) -> None:
    monkeypatch.setattr(
        link_health.socket,
        "getaddrinfo",
        lambda *_args, **_kwargs: [
            (
                link_health.socket.AF_INET,
                link_health.socket.SOCK_STREAM,
                6,
                "",
                ("10.0.0.10", 443),
            )
        ],
    )

    result = probe_project_url(
        "https://public.example/",
        _policy(maximum_attempts_per_check=1),
    )

    assert result.status == "unsafe"
    assert result.error_kind == "unsafe_url"


def test_request_url_encodes_non_ascii_paths_without_double_encoding() -> None:
    assert link_health._request_url(
        "https://example.com/计划单/%E5%B7%B2%E7%BC%96%E7%A0%81?q=中文"
    ) == (
        "https://example.com/%E8%AE%A1%E5%88%92%E5%8D%95/"
        "%E5%B7%B2%E7%BC%96%E7%A0%81?q=%E4%B8%AD%E6%96%87"
    )


@pytest.mark.parametrize("head_status_code", [400, 404, 405, 501])
def test_probe_falls_back_to_bounded_get_when_head_is_not_supported(
    monkeypatch,
    head_status_code: int,
) -> None:
    requests = []

    class StubResponse:
        status = 200

        def geturl(self) -> str:
            return "https://example.com/"

        def __enter__(self):
            return self

        def __exit__(self, *_args) -> None:
            return None

    class StubOpener:
        def open(self, request, *, timeout):
            assert timeout == 1
            requests.append(request)
            if request.get_method() == "HEAD":
                raise HTTPError(
                    request.full_url,
                    head_status_code,
                    "HEAD unsupported",
                    hdrs=None,
                    fp=None,
                )
            return StubResponse()

    monkeypatch.setattr(link_health, "_validate_public_http_url", lambda _url: None)
    monkeypatch.setattr(link_health, "build_opener", lambda *_handlers: StubOpener())

    result = link_health._probe_project_url_once("https://example.com/", _policy())

    assert result.status == "healthy"
    assert result.status_code == 200
    assert [request.get_method() for request in requests] == ["HEAD", "GET"]
    assert requests[1].get_header("Range") == "bytes=0-0"


def test_probe_does_not_fall_back_to_get_for_a_confirmed_gone_response(monkeypatch) -> None:
    requests = []

    class StubOpener:
        def open(self, request, *, timeout):
            assert timeout == 1
            requests.append(request)
            raise HTTPError(
                request.full_url,
                410,
                "Gone",
                hdrs=None,
                fp=None,
            )

    monkeypatch.setattr(link_health, "_validate_public_http_url", lambda _url: None)
    monkeypatch.setattr(link_health, "build_opener", lambda *_handlers: StubOpener())

    result = link_health._probe_project_url_once("https://example.com/", _policy())

    assert result.status == "unreachable"
    assert result.status_code == 410
    assert [request.get_method() for request in requests] == ["HEAD"]


def test_probe_retries_only_transient_failures(monkeypatch) -> None:
    results = iter(
        [
            LinkProbeResult(
                status="unreachable",
                status_code=503,
                response_time_ms=1,
                error_kind="http_error",
            ),
            LinkProbeResult(
                status="healthy",
                status_code=200,
                response_time_ms=1,
            ),
        ]
    )
    call_count = 0

    def probe_once(_url: str, _policy: LinkHealthPolicy) -> LinkProbeResult:
        nonlocal call_count
        call_count += 1
        return next(results)

    monkeypatch.setattr(link_health, "_probe_project_url_once", probe_once)

    result = probe_project_url(
        "https://example.com/",
        _policy(maximum_attempts_per_check=2, retry_backoff_seconds=0),
    )

    assert result.status == "healthy"
    assert call_count == 2


def test_link_health_snapshot_rejects_changed_project_identity_set() -> None:
    parsed_snapshot = _snapshot()
    healthy_snapshot = build_link_health_snapshot(
        parsed_snapshot=parsed_snapshot,
        previous_snapshot=None,
        policy=_policy(maximum_checks_per_run=2),
        probe=lambda _url, _policy: LinkProbeResult(
            status="healthy",
            status_code=200,
            response_time_ms=1,
        ),
        now=datetime(2026, 7, 29, tzinfo=timezone.utc),
    )
    identity_changed_snapshot = parsed_snapshot.model_copy(deep=True)
    identity_changed_snapshot.records[1].project_id = "project-cccccccc"

    assert link_health_snapshot_matches_source(
        snapshot=healthy_snapshot,
        parsed_snapshot=parsed_snapshot,
    )
    assert not link_health_snapshot_matches_source(
        snapshot=healthy_snapshot,
        parsed_snapshot=identity_changed_snapshot,
    )

from __future__ import annotations

import hashlib
import ipaddress
import json
import socket
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urljoin, urlsplit, urlunsplit
from urllib.request import (
    HTTPRedirectHandler,
    Request,
    build_opener,
)

from cid_insights.contracts.link_health import (
    LinkHealthEvent,
    LinkHealthPolicy,
    LinkHealthSnapshot,
    LinkHealthSummary,
    LinkProbeResult,
    ProjectLinkHealth,
)
from cid_insights.contracts.source import (
    ChangeKind,
    ParsedSourceSnapshot,
    ProjectChange,
    SourceRecord,
)
from cid_insights.identity import stable_identifier
from cid_insights.identity_review import project_identity_fingerprint
from cid_insights.source_records import representative_source_records

LinkProbe = Callable[[str, LinkHealthPolicy], LinkProbeResult]
SYNTHETIC_PUBLIC_DNS_NETWORKS = (ipaddress.ip_network("198.18.0.0/15"),)


class UnsafeLinkError(ValueError):
    pass


def load_link_health_policy(path: Path) -> LinkHealthPolicy:
    return LinkHealthPolicy.model_validate_json(path.read_text(encoding="utf-8"))


def load_link_health_snapshot(path: Path | None) -> LinkHealthSnapshot | None:
    if path is None or not path.is_file():
        return None
    return LinkHealthSnapshot.model_validate_json(path.read_text(encoding="utf-8"))


def link_health_snapshot_matches_source(
    *,
    snapshot: LinkHealthSnapshot,
    parsed_snapshot: ParsedSourceSnapshot,
) -> bool:
    if (
        snapshot.source_snapshot_id != parsed_snapshot.source_snapshot_id
        or snapshot.source_revision != parsed_snapshot.source_revision
    ):
        return False
    current_records = representative_source_records(parsed_snapshot)
    if (
        snapshot.project_identity_fingerprint != project_identity_fingerprint(parsed_snapshot)
        or snapshot.summary.total_project_count != len(current_records)
        or snapshot.summary.checked_project_count != len(snapshot.records)
    ):
        return False
    return all(
        record.project_id in current_records
        and record.url == current_records[record.project_id].canonical_project_url
        for record in snapshot.records
    )


def _validate_public_http_url(url: str) -> None:
    parsed = urlsplit(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise UnsafeLinkError("only public HTTP and HTTPS URLs can be checked")
    if parsed.username or parsed.password:
        raise UnsafeLinkError("URLs containing credentials are not checked")
    hostname = parsed.hostname.rstrip(".").lower()
    if hostname == "localhost" or hostname.endswith(".local"):
        raise UnsafeLinkError("local hostnames are not checked")
    try:
        literal_address = ipaddress.ip_address(hostname)
    except ValueError:
        literal_address = None
    if literal_address is not None and not literal_address.is_global:
        raise UnsafeLinkError("non-public IP address literals are not checked")
    try:
        addresses = {
            ipaddress.ip_address(address[4][0])
            for address in socket.getaddrinfo(
                hostname,
                parsed.port or (443 if parsed.scheme == "https" else 80),
                type=socket.SOCK_STREAM,
            )
        }
    except socket.gaierror as error:
        raise URLError(error) from error
    if not addresses or any(
        not address.is_global
        and not any(address in network for network in SYNTHETIC_PUBLIC_DNS_NETWORKS)
        for address in addresses
    ):
        raise UnsafeLinkError("URL resolves to a non-public network address")


class _SafeRedirectHandler(HTTPRedirectHandler):
    http_error_308 = HTTPRedirectHandler.http_error_302

    def redirect_request(self, request, file_pointer, code, message, headers, new_url):
        target_url = urljoin(request.full_url, new_url)
        _validate_public_http_url(target_url)
        if code == 308 and request.get_method() in {"GET", "HEAD"}:
            return Request(
                target_url.replace(" ", "%20"),
                headers=dict(request.header_items()),
                origin_req_host=request.origin_req_host,
                unverifiable=True,
                method=request.get_method(),
            )
        return super().redirect_request(
            request,
            file_pointer,
            code,
            message,
            headers,
            target_url,
        )


def _request_url(url: str) -> str:
    parsed = urlsplit(url)
    return urlunsplit(
        (
            parsed.scheme,
            parsed.netloc,
            quote(parsed.path, safe="/%:@"),
            quote(parsed.query, safe="=&%:@/?+"),
            "",
        )
    )


def _probe_project_url_once(url: str, policy: LinkHealthPolicy) -> LinkProbeResult:
    started_at = time.perf_counter()
    try:
        _validate_public_http_url(url)
        opener = build_opener(_SafeRedirectHandler())
        request_url = _request_url(url)
        request = Request(
            request_url,
            headers={"User-Agent": policy.user_agent},
            method="HEAD",
        )
        try:
            response = opener.open(request, timeout=policy.timeout_seconds)
        except HTTPError as error:
            if error.code not in policy.head_fallback_status_codes:
                raise
            request = Request(
                request_url,
                headers={
                    "User-Agent": policy.user_agent,
                    "Range": "bytes=0-0",
                },
                method="GET",
            )
            response = opener.open(request, timeout=policy.timeout_seconds)
        with response:
            status_code = response.status
            final_url = response.geturl()
        status = "restricted" if status_code in policy.restricted_status_codes else "healthy"
        return LinkProbeResult(
            status=status,
            status_code=status_code,
            final_url=final_url,
            response_time_ms=round((time.perf_counter() - started_at) * 1000),
        )
    except HTTPError as error:
        status = (
            "restricted"
            if error.code in policy.restricted_status_codes or 300 <= error.code < 400
            else "unreachable"
        )
        return LinkProbeResult(
            status=status,
            status_code=error.code,
            final_url=error.geturl(),
            response_time_ms=round((time.perf_counter() - started_at) * 1000),
            error_kind=None if status == "restricted" else "http_error",
            error_message=None if status == "restricted" else str(error)[:300],
        )
    except UnsafeLinkError as error:
        return LinkProbeResult(
            status="unsafe",
            response_time_ms=round((time.perf_counter() - started_at) * 1000),
            error_kind="unsafe_url",
            error_message=str(error)[:300],
        )
    except (TimeoutError, URLError, OSError) as error:
        return LinkProbeResult(
            status="unreachable",
            response_time_ms=round((time.perf_counter() - started_at) * 1000),
            error_kind=type(error).__name__.lower(),
            error_message=str(error)[:300],
        )


def probe_project_url(url: str, policy: LinkHealthPolicy) -> LinkProbeResult:
    started_at = time.perf_counter()
    result: LinkProbeResult | None = None
    for attempt in range(policy.maximum_attempts_per_check):
        result = _probe_project_url_once(url, policy)
        retryable = result.status == "unreachable" and (
            result.status_code is None or result.status_code >= 500
        )
        if not retryable or attempt == policy.maximum_attempts_per_check - 1:
            break
        time.sleep(policy.retry_backoff_seconds * (attempt + 1))
    if result is None:
        raise RuntimeError("link probe did not execute")
    return result.model_copy(
        update={"response_time_ms": round((time.perf_counter() - started_at) * 1000)}
    )


def _is_due(
    record: ProjectLinkHealth,
    *,
    now: datetime,
    policy: LinkHealthPolicy,
) -> bool:
    interval_hours = (
        policy.confirmed_recheck_hours
        if record.confirmed_unreachable or record.status == "unreachable"
        else policy.healthy_recheck_hours
    )
    return record.checked_at <= now - timedelta(hours=interval_hours)


def _selected_project_ids(
    *,
    current_records: dict[str, SourceRecord],
    previous_records: dict[str, ProjectLinkHealth],
    now: datetime,
    policy: LinkHealthPolicy,
) -> list[str]:
    candidates: list[tuple[int, datetime, str]] = []
    for project_id, source_record in current_records.items():
        previous = previous_records.get(project_id)
        if previous is not None and previous.url != source_record.canonical_project_url:
            previous = None
        if previous is None:
            candidates.append((0, datetime.min.replace(tzinfo=timezone.utc), project_id))
        elif (
            previous.status == "unreachable"
            and not previous.confirmed_unreachable
            and previous.probe_policy_version != policy.version
        ):
            candidates.append((1, previous.checked_at, project_id))
        elif _is_due(previous, now=now, policy=policy):
            priority = 1 if previous.status == "unreachable" else 2
            candidates.append((priority, previous.checked_at, project_id))
    candidates.sort()
    return [
        project_id
        for _priority, _checked_at, project_id in candidates[: policy.maximum_checks_per_run]
    ]


def _failure_baseline(
    previous: ProjectLinkHealth | None,
    *,
    policy: LinkHealthPolicy,
) -> ProjectLinkHealth | None:
    if previous is None:
        return None
    if previous.probe_policy_version == policy.version or previous.confirmed_unreachable:
        return previous
    return None


def _updated_record(
    *,
    source_record: SourceRecord,
    previous: ProjectLinkHealth | None,
    probe: LinkProbeResult,
    checked_at: datetime,
    policy: LinkHealthPolicy,
    allow_confirmation: bool,
) -> ProjectLinkHealth:
    comparable_previous = _failure_baseline(previous, policy=policy)
    consecutive_failures = (
        (comparable_previous.consecutive_failures if comparable_previous else 0) + 1
        if probe.status == "unreachable"
        else 0
    )
    return ProjectLinkHealth(
        project_id=source_record.project_id,
        url=source_record.canonical_project_url,
        status=probe.status,
        checked_at=checked_at,
        probe_policy_version=policy.version,
        status_code=probe.status_code,
        final_url=probe.final_url,
        response_time_ms=probe.response_time_ms,
        error_kind=probe.error_kind,
        error_message=probe.error_message,
        consecutive_failures=consecutive_failures,
        confirmed_unreachable=(
            probe.status == "unreachable"
            and consecutive_failures >= policy.confirmation_failures
            and (
                bool(comparable_previous and comparable_previous.confirmed_unreachable)
                or allow_confirmation
            )
        ),
    )


def _event_for_transition(
    *,
    previous: ProjectLinkHealth | None,
    current: ProjectLinkHealth,
) -> LinkHealthEvent | None:
    if current.confirmed_unreachable and not (previous and previous.confirmed_unreachable):
        kind = "confirmed_unreachable"
    elif (
        previous and previous.confirmed_unreachable and current.status in {"healthy", "restricted"}
    ):
        kind = "recovered"
    elif current.status == "unsafe" and not (previous and previous.status == "unsafe"):
        kind = "unsafe_url"
    else:
        return None
    return LinkHealthEvent(
        event_id=stable_identifier(
            "link-event",
            kind,
            current.project_id,
            current.url,
            current.checked_at.isoformat(),
        ),
        kind=kind,
        project_id=current.project_id,
        url=current.url,
        occurred_at=current.checked_at,
        previous_status=previous.status if previous else None,
        current_status=current.status,
        consecutive_failures=current.consecutive_failures,
    )


def build_link_health_snapshot(
    *,
    parsed_snapshot: ParsedSourceSnapshot,
    previous_snapshot: LinkHealthSnapshot | None,
    policy: LinkHealthPolicy,
    probe: LinkProbe = probe_project_url,
    now: datetime | None = None,
) -> LinkHealthSnapshot:
    checked_at = now or datetime.now(timezone.utc)
    current_source_records = representative_source_records(parsed_snapshot)
    previous_records = {
        record.project_id: record
        for record in (previous_snapshot.records if previous_snapshot else [])
        if (
            record.project_id in current_source_records
            and record.url == current_source_records[record.project_id].canonical_project_url
        )
    }
    selected_project_ids = _selected_project_ids(
        current_records=current_source_records,
        previous_records=previous_records,
        now=checked_at,
        policy=policy,
    )
    probe_results: dict[str, LinkProbeResult] = {}
    with ThreadPoolExecutor(max_workers=policy.concurrency) as executor:
        future_projects = {
            executor.submit(
                probe,
                current_source_records[project_id].canonical_project_url,
                policy,
            ): project_id
            for project_id in selected_project_ids
        }
        for future in as_completed(future_projects):
            project_id = future_projects[future]
            try:
                probe_results[project_id] = future.result()
            except Exception as error:  # isolate unexpected adapter failures per project
                probe_results[project_id] = LinkProbeResult(
                    status="unreachable",
                    response_time_ms=0,
                    error_kind="probe_failure",
                    error_message=str(error)[:300],
                )

    records_by_project = dict(previous_records)
    events: list[LinkHealthEvent] = []
    remaining_confirmation_slots = policy.maximum_new_confirmations_per_run
    for project_id in selected_project_ids:
        previous_record = previous_records.get(project_id)
        probe_result = probe_results[project_id]
        comparable_previous = _failure_baseline(previous_record, policy=policy)
        would_confirm = (
            probe_result.status == "unreachable"
            and (comparable_previous.consecutive_failures if comparable_previous else 0) + 1
            >= policy.confirmation_failures
            and not (comparable_previous and comparable_previous.confirmed_unreachable)
        )
        allow_confirmation = not would_confirm or remaining_confirmation_slots > 0
        updated = _updated_record(
            source_record=current_source_records[project_id],
            previous=previous_record,
            probe=probe_result,
            checked_at=checked_at,
            policy=policy,
            allow_confirmation=allow_confirmation,
        )
        if would_confirm and updated.confirmed_unreachable:
            remaining_confirmation_slots -= 1
        records_by_project[project_id] = updated
        event = _event_for_transition(
            previous=previous_record,
            current=updated,
        )
        if event is not None:
            events.append(event)

    records = sorted(records_by_project.values(), key=lambda record: record.project_id)
    reachable_count = sum(record.status in {"healthy", "restricted"} for record in records)
    failing_count = sum(record.status == "unreachable" for record in records)
    unsafe_count = sum(record.status == "unsafe" for record in records)
    checked_denominator = reachable_count + failing_count
    summary = LinkHealthSummary(
        total_project_count=len(current_source_records),
        checked_project_count=len(records),
        checked_this_run_count=len(selected_project_ids),
        reachable_project_count=reachable_count,
        failing_project_count=failing_count,
        confirmed_unreachable_count=sum(record.confirmed_unreachable for record in records),
        provisional_unreachable_count=sum(
            record.status == "unreachable" and not record.confirmed_unreachable
            for record in records
        ),
        unsafe_url_count=unsafe_count,
        check_coverage=(
            len(records) / len(current_source_records) if current_source_records else 1
        ),
        reachable_share=(reachable_count / checked_denominator if checked_denominator else None),
    )
    snapshot_payload = {
        "source_snapshot_id": parsed_snapshot.source_snapshot_id,
        "policy_version": policy.version,
        "project_identity_fingerprint": project_identity_fingerprint(parsed_snapshot),
        "records": [record.model_dump(mode="json") for record in records],
    }
    snapshot_digest = hashlib.sha256(
        json.dumps(
            snapshot_payload,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        ).encode()
    ).hexdigest()[:20]
    return LinkHealthSnapshot(
        snapshot_id=f"link-health-{snapshot_digest}",
        source_snapshot_id=parsed_snapshot.source_snapshot_id,
        source_revision=parsed_snapshot.source_revision,
        policy_version=policy.version,
        project_identity_fingerprint=project_identity_fingerprint(parsed_snapshot),
        generated_at=checked_at,
        records=records,
        events=sorted(events, key=lambda event: event.event_id),
        summary=summary,
    )


def link_health_project_changes(
    *,
    snapshot: LinkHealthSnapshot,
    parsed_snapshot: ParsedSourceSnapshot,
) -> list[ProjectChange]:
    current_records = representative_source_records(parsed_snapshot)
    changes: list[ProjectChange] = []
    for event in snapshot.events:
        source_record = current_records.get(event.project_id)
        if source_record is None:
            continue
        if event.kind == "confirmed_unreachable":
            kind = ChangeKind.LINK_UNREACHABLE
        elif event.kind == "recovered":
            kind = ChangeKind.LINK_RECOVERED
        else:
            continue
        changes.append(
            ProjectChange(
                change_id=stable_identifier(
                    "change",
                    kind.value,
                    event.project_id,
                    event.event_id,
                ),
                kind=kind,
                project_id=event.project_id,
                current_source_record_id=source_record.source_record_id,
                changed_fields=["project_url"],
            )
        )
    return changes

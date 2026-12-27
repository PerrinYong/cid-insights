from __future__ import annotations

import argparse
import gzip
import hashlib
import http.client
import ipaddress
import json
import os
import socket
import tempfile
import time
import urllib.error
import urllib.request
from datetime import date
from pathlib import Path
from typing import Any

from cid_insights.contracts.base import ContractModel
from cid_insights.identity_review import (
    apply_project_identity_policy,
    load_project_identity_policy,
)
from cid_insights.source_markdown import parse_upstream_snapshot
from cid_insights.upstream import capture_upstream_snapshot, load_source_manifest

from cid_insights_api.contracts import (
    NormalizedSnapshotSubmission,
    WebReleaseDocumentBatchSubmission,
    WebReleaseUploadPlan,
    WebReleaseUploadPlanRequest,
    canonical_json_bytes,
)
from cid_insights_api.submission_artifacts import (
    iter_web_release_document_batches,
    load_analytics_submission,
    load_insight_report_submission,
    load_normalized_snapshot_submission,
    load_project_insight_submission,
    load_raw_snapshot_submission,
    load_web_release_submission,
)

normalized_snapshot_submission = load_normalized_snapshot_submission
project_insight_submission = load_project_insight_submission
raw_snapshot_submission = load_raw_snapshot_submission
analytics_submission = load_analytics_submission
insight_report_submission = load_insight_report_submission
web_release_submission = load_web_release_submission

SUBMISSION_ATTEMPT_LIMIT = 5
SUBMISSION_RETRY_BASE_DELAY_SECONDS = 0.25
SUBMISSION_GZIP_THRESHOLD_BYTES = 1024
SUBMISSION_GZIP_LEVEL = 6


class _OriginPinnedHttpsConnection(http.client.HTTPSConnection):
    def __init__(self, host: str, *, connect_ip: str, **kwargs: Any) -> None:
        self._connect_ip = connect_ip
        super().__init__(host, **kwargs)

    def connect(self) -> None:
        self.sock = socket.create_connection(
            (self._connect_ip, self.port),
            self.timeout,
            self.source_address,
        )
        if self._tunnel_host:
            self._tunnel()
        self.sock = self._context.wrap_socket(self.sock, server_hostname=self.host)


class _OriginPinnedHttpsHandler(urllib.request.HTTPSHandler):
    def __init__(self, connect_ip: str) -> None:
        super().__init__()
        self._connect_ip = connect_ip

    def https_open(self, request: urllib.request.Request):
        def connection_factory(host: str, **kwargs: Any):
            return _OriginPinnedHttpsConnection(
                host,
                connect_ip=self._connect_ip,
                **kwargs,
            )

        return self.do_open(connection_factory, request)


def _open_request(request: urllib.request.Request, *, timeout: int):
    connect_ip = os.environ.get("CID_API_CONNECT_IP", "").strip()
    if not connect_ip:
        return urllib.request.urlopen(request, timeout=timeout)
    ipaddress.ip_address(connect_ip)
    if not request.full_url.startswith("https://"):
        raise ValueError("CID_API_CONNECT_IP requires an HTTPS CID_API_BASE_URL")
    opener = urllib.request.build_opener(
        urllib.request.ProxyHandler({}),
        _OriginPinnedHttpsHandler(connect_ip),
    )
    return opener.open(request, timeout=timeout)


def _request_timeout_seconds() -> int:
    raw_value = os.environ.get("CID_API_REQUEST_TIMEOUT_SECONDS", "600")
    try:
        timeout = int(raw_value)
    except ValueError as error:
        raise ValueError("CID_API_REQUEST_TIMEOUT_SECONDS must be an integer") from error
    if not 1 <= timeout <= 3600:
        raise ValueError("CID_API_REQUEST_TIMEOUT_SECONDS must be between 1 and 3600")
    return timeout


def submit(
    *,
    api_base_url: str,
    token: str,
    route: str,
    idempotency_key: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    raw_payload = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    encoded_payload = (
        gzip.compress(raw_payload, compresslevel=SUBMISSION_GZIP_LEVEL)
        if len(raw_payload) >= SUBMISSION_GZIP_THRESHOLD_BYTES
        else raw_payload
    )
    content_encoding = "gzip" if encoded_payload is not raw_payload else "identity"
    archive = (
        route == "/api/v1/submissions/analytics"
        and content_encoding == "gzip"
        and os.environ.get("CID_ANALYTICS_GZIP_ARCHIVE") == "1"
    )
    request = urllib.request.Request(
        f"{api_base_url.rstrip('/')}{route}",
        data=encoded_payload,
        method="POST",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/gzip" if archive else "application/json; charset=utf-8",
            "Content-Encoding": "identity" if archive else content_encoding,
            "Idempotency-Key": idempotency_key,
            "User-Agent": "cid-insights-upload/1.0",
        },
    )
    for attempt in range(SUBMISSION_ATTEMPT_LIMIT):
        try:
            with _open_request(request, timeout=_request_timeout_seconds()) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as error:
            detail = error.read().decode("utf-8", errors="replace")
            if error.code < 500 or attempt + 1 == SUBMISSION_ATTEMPT_LIMIT:
                raise RuntimeError(
                    f"CID API rejected the submission ({error.code}): {detail}"
                ) from error
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            if attempt + 1 == SUBMISSION_ATTEMPT_LIMIT:
                raise
        time.sleep(SUBMISSION_RETRY_BASE_DELAY_SECONDS * (2**attempt))
    raise AssertionError("submission retry loop exhausted without returning or raising")


def _required_environment(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise ValueError(f"{name} is required")
    return value


def _submit_contract(
    contract: ContractModel,
    *,
    route: str,
    resource_id: str,
    idempotency_key: str | None,
) -> dict[str, Any]:
    return submit(
        api_base_url=_required_environment("CID_API_BASE_URL"),
        token=_required_environment("CID_API_WRITE_TOKEN"),
        route=route,
        idempotency_key=idempotency_key or resource_id,
        payload=contract.model_dump(mode="json"),
    )


def _web_release_batch_idempotency_key(
    batch: WebReleaseDocumentBatchSubmission,
) -> str:
    payload_sha256 = hashlib.sha256(canonical_json_bytes(batch.model_dump(mode="json"))).hexdigest()
    return f"web-release-documents-{payload_sha256}"


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Upload validated CID data to the online API")
    subparsers = parser.add_subparsers(dest="command", required=True)
    for name in (
        "raw",
        "normalized",
        "project-insight",
        "analytics",
        "report",
        "web-release",
    ):
        command = subparsers.add_parser(name)
        command.add_argument("path", type=Path)
        command.add_argument("--idempotency-key")
        if name == "analytics":
            command.add_argument(
                "--run-type",
                choices=("current", "weekly", "monthly", "trend", "quarterly", "topic"),
                default="current",
            )
            command.add_argument("--period-start", type=date.fromisoformat)
            command.add_argument("--period-end", type=date.fromisoformat)
        if name == "web-release":
            command.add_argument("--analytics-run-id")
            command.add_argument("--report-id", action="append", default=[])
        if name == "report":
            command.add_argument("--analytics-run-id")
    for name in ("capture-raw", "capture-source"):
        capture = subparsers.add_parser(name)
        capture.add_argument(
            "--source-manifest",
            type=Path,
            default=Path("config/sources/sources.json"),
        )
        capture.add_argument("--idempotency-key")
        if name == "capture-source":
            capture.add_argument(
                "--identity-policy",
                type=Path,
                default=Path("config/identity/project-decisions.json"),
            )
    return parser


def main() -> None:
    arguments = _build_parser().parse_args()
    if arguments.command in {"capture-raw", "capture-source"}:
        with tempfile.TemporaryDirectory(prefix="cid-upstream-upload-") as temporary:
            snapshots_root = Path(temporary)
            snapshot = capture_upstream_snapshot(
                manifest=load_source_manifest(arguments.source_manifest),
                snapshots_root=snapshots_root,
            )
            contract = load_raw_snapshot_submission(
                Path(temporary) / snapshot.snapshot_id / "snapshot.json"
            )
            raw_receipt = _submit_contract(
                contract,
                route="/api/v1/submissions/raw-snapshots",
                resource_id=snapshot.snapshot_id,
                idempotency_key=arguments.idempotency_key,
            )
            if arguments.command == "capture-source":
                parsed = apply_project_identity_policy(
                    parse_upstream_snapshot(
                        snapshot=snapshot,
                        snapshots_root=snapshots_root,
                    ),
                    load_project_identity_policy(arguments.identity_policy),
                )
                normalized = NormalizedSnapshotSubmission(snapshot=parsed)
                normalized_receipt = _submit_contract(
                    normalized,
                    route="/api/v1/submissions/normalized-snapshots",
                    resource_id=f"{snapshot.snapshot_id}-normalized",
                    idempotency_key=(
                        f"{arguments.idempotency_key}-normalized"
                        if arguments.idempotency_key
                        else f"{snapshot.snapshot_id}-normalized"
                    ),
                )
                submission_result = {
                    "raw": raw_receipt,
                    "normalized": normalized_receipt,
                }
            else:
                submission_result = raw_receipt
    elif arguments.command == "raw":
        contract = load_raw_snapshot_submission(arguments.path)
        submission_result = _submit_contract(
            contract,
            route="/api/v1/submissions/raw-snapshots",
            resource_id=contract.snapshot.snapshot_id,
            idempotency_key=arguments.idempotency_key,
        )
    elif arguments.command == "project-insight":
        contract = load_project_insight_submission(arguments.path)
        submission_result = _submit_contract(
            contract,
            route="/api/v1/submissions/project-insights",
            resource_id=contract.analysis.analysis_id,
            idempotency_key=arguments.idempotency_key,
        )
    elif arguments.command == "normalized":
        contract = load_normalized_snapshot_submission(arguments.path)
        submission_result = _submit_contract(
            contract,
            route="/api/v1/submissions/normalized-snapshots",
            resource_id=f"{contract.snapshot.source_snapshot_id}-normalized",
            idempotency_key=arguments.idempotency_key,
        )
    elif arguments.command == "analytics":
        contract = load_analytics_submission(
            arguments.path,
            run_type=arguments.run_type,
            period_start=arguments.period_start,
            period_end=arguments.period_end,
        )
        submission_result = _submit_contract(
            contract,
            route="/api/v1/submissions/analytics",
            resource_id=contract.analytics_run_id,
            idempotency_key=arguments.idempotency_key,
        )
    elif arguments.command == "report":
        contract = load_insight_report_submission(
            arguments.path,
            analytics_run_id=arguments.analytics_run_id,
        )
        submission_result = _submit_contract(
            contract,
            route="/api/v1/submissions/reports",
            resource_id=contract.report.report_id,
            idempotency_key=arguments.idempotency_key,
        )
    elif arguments.command == "web-release":
        contract = load_web_release_submission(
            arguments.path,
            analytics_run_id=arguments.analytics_run_id,
            report_ids=arguments.report_id,
        )
        release_idempotency_key = arguments.idempotency_key or contract.release_id
        upload_plan = WebReleaseUploadPlan.model_validate(
            submit(
                api_base_url=_required_environment("CID_API_BASE_URL"),
                token=_required_environment("CID_API_WRITE_TOKEN"),
                route="/api/v1/submissions/web-release-plan",
                idempotency_key=f"{release_idempotency_key}-plan",
                payload=WebReleaseUploadPlanRequest(
                    release_id=contract.release_id,
                    manifest=contract.manifest,
                ).model_dump(mode="json"),
            )
        )
        upload_paths = {document.path for document in upload_plan.upload_documents}
        batch_receipts = []
        for batch_index, batch in enumerate(
            iter_web_release_document_batches(
                arguments.path,
                release_id=contract.release_id,
                selected_paths=upload_paths,
            ),
            start=1,
        ):
            batch_idempotency_key = _web_release_batch_idempotency_key(batch)
            batch_receipts.append(
                _submit_contract(
                    batch,
                    route="/api/v1/submissions/web-release-documents",
                    resource_id=f"{contract.release_id}-documents-{batch_index:04d}",
                    idempotency_key=batch_idempotency_key,
                )
            )
        release_receipt = _submit_contract(
            contract,
            route="/api/v1/submissions/web-releases",
            resource_id=contract.release_id,
            idempotency_key=release_idempotency_key,
        )
        submission_result = {
            "upload_plan": upload_plan.model_dump(mode="json"),
            "document_batches": batch_receipts,
            "release": release_receipt,
        }
    else:
        parser_error = f"unsupported upload command: {arguments.command}"
        raise ValueError(parser_error)
    print(json.dumps(submission_result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

from __future__ import annotations

import argparse
import json
import os
import tempfile
import urllib.error
import urllib.request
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
)
from cid_insights_api.submission_artifacts import (
    load_macro_insight_submission,
    load_normalized_snapshot_submission,
    load_project_insight_submission,
    load_publication_submission,
    load_raw_snapshot_submission,
)

# Compatibility aliases for callers that imported the original builder names.
macro_insight_submission = load_macro_insight_submission
normalized_snapshot_submission = load_normalized_snapshot_submission
project_insight_submission = load_project_insight_submission
publication_submission = load_publication_submission
raw_snapshot_submission = load_raw_snapshot_submission


def submit(
    *,
    api_base_url: str,
    token: str,
    route: str,
    idempotency_key: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    request = urllib.request.Request(
        f"{api_base_url.rstrip('/')}{route}",
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        method="POST",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json; charset=utf-8",
            "Idempotency-Key": idempotency_key,
            "User-Agent": "cid-insights-upload/1.0",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"CID API rejected the submission ({error.code}): {detail}") from error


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


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Upload validated CID data to the online API")
    subparsers = parser.add_subparsers(dest="command", required=True)
    for name in ("raw", "normalized", "project-insight", "publication", "macro-insight"):
        command = subparsers.add_parser(name)
        command.add_argument("path", type=Path)
        command.add_argument("--idempotency-key")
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
    elif arguments.command == "publication":
        contract = load_publication_submission(arguments.path)
        submission_result = _submit_contract(
            contract,
            route="/api/v1/submissions/publications",
            resource_id=contract.manifest.data_version,
            idempotency_key=arguments.idempotency_key,
        )
    else:
        contract = load_macro_insight_submission(arguments.path)
        submission_result = _submit_contract(
            contract,
            route="/api/v1/submissions/macro-insights",
            resource_id=contract.report.report_id,
            idempotency_key=arguments.idempotency_key,
        )
    print(json.dumps(submission_result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

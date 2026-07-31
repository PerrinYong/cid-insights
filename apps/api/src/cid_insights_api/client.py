from __future__ import annotations

import argparse
import json
import os
import tempfile
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from cid_insights.contracts.analysis import (
    AgentRun,
    AnalysisExecutionRecord,
    AnalysisJob,
    EvidenceCollection,
    ProjectAnalysis,
    ResearchSourceSnapshotCollection,
)
from cid_insights.contracts.macro import (
    MacroAgentRun,
    MacroEvidenceMap,
    MacroInsightJob,
    MacroInsightReport,
)
from cid_insights.contracts.research import (
    RESEARCH_ATTEMPT_LEDGER_FILENAME,
    ResearchAttemptLedger,
)
from cid_insights.contracts.review import HumanReviewResolution
from cid_insights.contracts.serving import ServingManifest
from cid_insights.contracts.source import ParsedSourceSnapshot, UpstreamSnapshot
from cid_insights.identity_review import (
    apply_project_identity_policy,
    load_project_identity_policy,
)
from cid_insights.source_markdown import parse_upstream_snapshot
from cid_insights.upstream import capture_upstream_snapshot, load_source_manifest

from cid_insights_api.contracts import (
    MacroInsightSubmission,
    NormalizedSnapshotSubmission,
    ProjectInsightSubmission,
    PublicationDocumentSubmission,
    PublicationSubmission,
    RawSnapshotSubmission,
    RawSourceFileContent,
)


def _load_optional_model(path: Path, model: Any) -> Any | None:
    if not path.is_file():
        return None
    return model.model_validate_json(path.read_text(encoding="utf-8"))


def raw_snapshot_submission(manifest_path: Path) -> RawSnapshotSubmission:
    snapshot = UpstreamSnapshot.model_validate_json(manifest_path.read_text(encoding="utf-8"))
    snapshot_root = manifest_path.parent
    files = [
        RawSourceFileContent(
            source_id=item.source_id,
            content=snapshot_root.joinpath(item.storage_path).read_bytes().decode("utf-8"),
        )
        for item in snapshot.files
    ]
    return RawSnapshotSubmission(snapshot=snapshot, files=files)


def project_insight_submission(directory: Path) -> ProjectInsightSubmission:
    snapshots = _load_optional_model(
        directory / "source-snapshots.json",
        ResearchSourceSnapshotCollection,
    )
    snapshot_contents = (
        {
            snapshot.snapshot_id: directory.joinpath(snapshot.content_path)
            .read_bytes()
            .decode("utf-8")
            for snapshot in snapshots.snapshots
        }
        if snapshots is not None
        else {}
    )
    return ProjectInsightSubmission(
        analysis=ProjectAnalysis.model_validate_json(
            directory.joinpath("project-analysis.json").read_text(encoding="utf-8")
        ),
        evidence=EvidenceCollection.model_validate_json(
            directory.joinpath("evidence.json").read_text(encoding="utf-8")
        ),
        agent_run=AgentRun.model_validate_json(
            directory.joinpath("agent-run.json").read_text(encoding="utf-8")
        ),
        brief_markdown=directory.joinpath("project-brief.md").read_text(encoding="utf-8"),
        analysis_job=_load_optional_model(directory / "analysis-job.json", AnalysisJob),
        execution=_load_optional_model(
            directory / "analysis-execution.json",
            AnalysisExecutionRecord,
        ),
        source_snapshots=snapshots,
        source_snapshot_contents=snapshot_contents,
        research_attempts=_load_optional_model(
            directory / RESEARCH_ATTEMPT_LEDGER_FILENAME,
            ResearchAttemptLedger,
        ),
        review_resolution=_load_optional_model(
            directory / "review-resolution.json",
            HumanReviewResolution,
        ),
    )


def normalized_snapshot_submission(path: Path) -> NormalizedSnapshotSubmission:
    return NormalizedSnapshotSubmission(
        snapshot=ParsedSourceSnapshot.model_validate_json(path.read_text(encoding="utf-8"))
    )


def publication_submission(manifest_path: Path) -> PublicationSubmission:
    manifest = ServingManifest.model_validate_json(manifest_path.read_text(encoding="utf-8"))
    version_root = manifest_path.parent
    documents = []
    for item in manifest.files:
        source_path = version_root / item.path
        documents.append(
            PublicationDocumentSubmission(
                path=item.path,
                content=source_path.read_bytes().decode("utf-8"),
            )
        )
    return PublicationSubmission(manifest=manifest, documents=documents)


def macro_insight_submission(directory: Path) -> MacroInsightSubmission:
    return MacroInsightSubmission(
        job=MacroInsightJob.model_validate_json(
            directory.joinpath("macro-insight-job.json").read_text(encoding="utf-8")
        ),
        report=MacroInsightReport.model_validate_json(
            directory.joinpath("macro-insight.json").read_text(encoding="utf-8")
        ),
        evidence=MacroEvidenceMap.model_validate_json(
            directory.joinpath("metric-evidence-map.json").read_text(encoding="utf-8")
        ),
        agent_run=MacroAgentRun.model_validate_json(
            directory.joinpath("agent-run.json").read_text(encoding="utf-8")
        ),
        report_markdown=directory.joinpath("macro-report.md").read_text(encoding="utf-8"),
    )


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
    contract: Any,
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
            contract = raw_snapshot_submission(
                Path(temporary) / snapshot.snapshot_id / "snapshot.json"
            )
            raw_result = _submit_contract(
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
                normalized_result = _submit_contract(
                    normalized,
                    route="/api/v1/submissions/normalized-snapshots",
                    resource_id=f"{snapshot.snapshot_id}-normalized",
                    idempotency_key=(
                        f"{arguments.idempotency_key}-normalized"
                        if arguments.idempotency_key
                        else f"{snapshot.snapshot_id}-normalized"
                    ),
                )
                result = {"raw": raw_result, "normalized": normalized_result}
            else:
                result = raw_result
    elif arguments.command == "raw":
        contract = raw_snapshot_submission(arguments.path)
        result = _submit_contract(
            contract,
            route="/api/v1/submissions/raw-snapshots",
            resource_id=contract.snapshot.snapshot_id,
            idempotency_key=arguments.idempotency_key,
        )
    elif arguments.command == "project-insight":
        contract = project_insight_submission(arguments.path)
        result = _submit_contract(
            contract,
            route="/api/v1/submissions/project-insights",
            resource_id=contract.analysis.analysis_id,
            idempotency_key=arguments.idempotency_key,
        )
    elif arguments.command == "normalized":
        contract = normalized_snapshot_submission(arguments.path)
        result = _submit_contract(
            contract,
            route="/api/v1/submissions/normalized-snapshots",
            resource_id=f"{contract.snapshot.source_snapshot_id}-normalized",
            idempotency_key=arguments.idempotency_key,
        )
    elif arguments.command == "publication":
        contract = publication_submission(arguments.path)
        result = _submit_contract(
            contract,
            route="/api/v1/submissions/publications",
            resource_id=contract.manifest.data_version,
            idempotency_key=arguments.idempotency_key,
        )
    else:
        contract = macro_insight_submission(arguments.path)
        result = _submit_contract(
            contract,
            route="/api/v1/submissions/macro-insights",
            resource_id=contract.report.report_id,
            idempotency_key=arguments.idempotency_key,
        )
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

from __future__ import annotations

import json
from pathlib import Path

from pydantic import ValidationError

from cid_insights.contracts.analysis import (
    AgentRun,
    AnalysisBundle,
    AnalysisJob,
    EvidenceCollection,
    ProjectAnalysis,
)

SCHEMA_MODELS = {
    "analysis-job.schema.json": AnalysisJob,
    "project-analysis.schema.json": ProjectAnalysis,
    "evidence.schema.json": EvidenceCollection,
    "agent-run.schema.json": AgentRun,
}


def export_schemas(destination: Path) -> list[Path]:
    destination.mkdir(parents=True, exist_ok=True)
    exported: list[Path] = []
    for filename, model in SCHEMA_MODELS.items():
        path = destination / filename
        path.write_text(
            json.dumps(model.model_json_schema(), ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        exported.append(path)
    return exported


def load_bundle(directory: Path) -> AnalysisBundle:
    analysis = ProjectAnalysis.model_validate_json(
        (directory / "project-analysis.json").read_text(encoding="utf-8")
    )
    evidence = EvidenceCollection.model_validate_json(
        (directory / "evidence.json").read_text(encoding="utf-8")
    )
    run = AgentRun.model_validate_json(
        (directory / "agent-run.json").read_text(encoding="utf-8")
    )
    brief_path = directory / "project-brief.md"
    if not brief_path.exists() or not brief_path.read_text(encoding="utf-8").strip():
        raise ValueError("project-brief.md is missing or empty")
    return AnalysisBundle(
        analysis=analysis,
        evidence=evidence,
        run=run,
        brief_path=brief_path,
    )


def format_validation_error(error: ValidationError | ValueError) -> str:
    if isinstance(error, ValidationError):
        lines = [
            f"{'.'.join(str(part) for part in item['loc'])}: {item['msg']}"
            for item in error.errors()
        ]
        return "\n".join(lines)
    return str(error)

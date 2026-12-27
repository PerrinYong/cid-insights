"""Owner-scoped catalog labels, never an AnalysisBundle or research evidence."""

from pathlib import Path
from typing import Literal

from pydantic import Field

from cid_insights.analysis_jobs import analysis_input_fingerprint, source_record_input
from cid_insights.contracts.analysis import SourceRecordInput
from cid_insights.contracts.base import ContractModel
from cid_insights.contracts.review import Taxonomy
from cid_insights.contracts.source import ParsedSourceSnapshot
from cid_insights.source_records import representative_source_records


class ProjectClassification(ContractModel):
    scope: Literal["classification_only"]
    project_id: str = Field(pattern=r"^project-[a-zA-Z0-9._-]+$")
    project_name: str = Field(min_length=1)
    source_fingerprint: str = Field(pattern=r"^[a-f0-9]{64}$")
    taxonomy_version: str = Field(pattern=r"^[0-9]{4}\.[0-9]+$")
    source_summary: str = Field(min_length=1)
    observed_tags: dict[str, list[str]] = Field(min_length=1)
    inference: str = Field(min_length=1)
    inferred_tags: dict[str, list[str]]
    unknown_fields: list[str] = Field(min_length=1)

    def check_source(self, source: SourceRecordInput) -> None:
        if (
            self.project_name != source.name
            or self.source_fingerprint != analysis_input_fingerprint(source)
        ):
            raise ValueError(f"Classification needs source review: {self.project_id}")


def load_classifications(
    data_root: Path, taxonomy: Taxonomy | None = None
) -> dict[str, ProjectClassification]:
    labels = {}
    for path in sorted((data_root / "project-classifications").glob("project-*.json")):
        label = ProjectClassification.model_validate_json(path.read_bytes())
        if label.project_id != path.stem or label.project_id in labels:
            raise ValueError(f"Classification identity mismatch: {path}")
        schema = taxonomy or Taxonomy.model_validate_json(
            (Path("config/taxonomy") / f"{label.taxonomy_version}.json").read_bytes()
        )
        if schema.version != label.taxonomy_version:
            raise ValueError(f"Classification taxonomy mismatch: {path}")
        if label.observed_tags.keys() & label.inferred_tags.keys():
            raise ValueError(f"Ambiguous classification provenance: {path}")
        for dimension, values in (label.observed_tags | label.inferred_tags).items():
            if (
                not values
                or len(set(values)) != len(values)
                or not set(values).issubset(schema.dimensions.get(dimension, []))
            ):
                raise ValueError(f"Invalid classification tags for {dimension}: {path}")
        labels[label.project_id] = label
    return labels


def current_classifications(
    data_root: Path, snapshot: ParsedSourceSnapshot, taxonomy_version: str | None = None
) -> dict[str, ProjectClassification]:
    labels = load_classifications(data_root)
    if not labels:
        return {}
    records = representative_source_records(snapshot)
    current = {}
    for project_id, label in labels.items():
        if project_id not in records:
            continue
        if taxonomy_version is not None and label.taxonomy_version != taxonomy_version:
            raise ValueError(f"Classification needs taxonomy review: {project_id}")
        label.check_source(source_record_input(records[project_id]))
        current[project_id] = label
    return current

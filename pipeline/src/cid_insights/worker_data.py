"""Import a Worker's generated JSON data, never executable code, into its own Attempt."""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile

from cid_insights.contracts.files import (
    ANALYSIS_BUNDLE_FILENAMES,
    RESEARCH_SOURCE_SNAPSHOT_MANIFEST,
)
from cid_insights.research_attempts import load_research_attempt_ledger


def _data_path(output: Path, name: str) -> Path:
    if name not in (*ANALYSIS_BUNDLE_FILENAMES, RESEARCH_SOURCE_SNAPSHOT_MANIFEST) and not (
        re.fullmatch(r"source-snapshots/[A-Za-z0-9_-]+\.(txt|md|json|html)", name)
    ):
        raise ValueError(f"unexpected research filename: {name}")
    path = output / name
    if path.resolve() != path or path.is_reserved():
        raise ValueError(f"redirected or reserved path: {name}")
    return path


def import_worker_data(job_directory: Path, data: dict) -> None:
    job_directory = job_directory.resolve()
    ledger = load_research_attempt_ledger(job_directory)
    if not ledger or not ledger.has_active_attempt:
        raise ValueError("an active research attempt is required")
    output = job_directory / "output"
    if not isinstance(data, dict) or not data:
        raise ValueError("expected filename-to-content object")
    paths = {name: _data_path(output, name) for name in data}
    for name in sorted(paths, key=lambda key: key == RESEARCH_SOURCE_SNAPSHOT_MANIFEST):
        path = paths[name]
        value = data[name]
        if name == RESEARCH_SOURCE_SNAPSHOT_MANIFEST:
            for item in value["snapshots"]:
                content = item["content_path"]
                if not content.startswith("source-snapshots/"):
                    raise ValueError("snapshot must reference a source file")
                raw = _data_path(output, content).read_bytes()
                item["content_sha256"] = hashlib.sha256(raw).hexdigest()
                item["byte_count"] = len(raw)
        if name.endswith(".json") and not isinstance(value, str):
            value = json.dumps(value, ensure_ascii=False, indent=2) + "\n"
        if not isinstance(value, str):
            raise ValueError(f"expected text for {name}")
        path.parent.mkdir(exist_ok=True)
        with NamedTemporaryFile(dir=path.parent, delete=False) as staged:
            staged.write(value.encode("utf-8"))
        Path(staged.name).replace(path)


if __name__ == "__main__":
    import_worker_data(
        Path(os.environ["CID_INSIGHTS_JOB_DIRECTORY"]), json.loads(sys.stdin.buffer.read())
    )
    print("Imported worker data. Run validate-bundle --job before finishing.")

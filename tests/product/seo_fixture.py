"""Local-only FastAPI fixture mounted into the API image for HTML integration tests."""

import hashlib
import json
from pathlib import Path

from cid_insights_api.app import create_app
from cid_insights_api.store import WebReleaseDocument

ROOT = Path("/fixture/data")
VERSION = json.loads((ROOT / "current.json").read_bytes())["data_version"]
DATA = ROOT / VERSION


class Fixture:
    def project_shards(self, release_id, count):
        for n in range(1, count + 1):
            yield self.web_release_document(release_id, f"projects/search/{n:03}.json").content

    def web_release_paths(self, release_id):
        paths = {path.relative_to(DATA).as_posix() for path in DATA.rglob("*.json")}
        if release_id == "web-release-incomplete":
            paths = {p for p in paths if not p.startswith("projects/project-")}
        return paths

    def current_web_release(self):
        mode = Path("/fixture/state/mode").read_text().strip()
        if mode == "offline":
            return None
        return {
            "release_id": f"web-release-{mode}",
            "data_version": "data-mismatch" if mode == "mixed" else VERSION,
            "document_count": 1,
        }

    def web_release_document(self, release_id, path):
        source = (DATA / path).resolve()
        if not source.is_relative_to(DATA) or not source.is_file():
            return None
        if release_id == "web-release-incomplete" and path.startswith("projects/project-"):
            return None
        data = source.read_bytes()
        return WebReleaseDocument(
            release_id, path, hashlib.sha256(data).hexdigest(), len(data), data.decode()
        )


app = create_app(store=Fixture())
app.state.write_token = "test-only" * 5

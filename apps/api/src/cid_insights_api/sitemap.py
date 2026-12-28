"""Indexable public pages from one immutable Web Release."""

import json
import os
import re
from collections.abc import Callable
from pathlib import Path
from xml.etree import ElementTree as ET

PAGES = (
    "/",
    "/projects",
    "/reports",
    "/about",
    "/analytics",
    "/analytics/overview",
    "/analytics/monthly",
    "/analytics/trends",
    "/analytics/relationships",
    "/analytics/research/charts",
)


_EDITION_PATH = os.environ.get("CID_REPORT_EDITIONS")
_EDITION_FILE = (
    Path(_EDITION_PATH)
    if _EDITION_PATH
    else Path(__file__).resolve().parents[4] / "apps/web/src/english/reports.json"
)
_EDITIONS = json.loads(_EDITION_FILE.read_bytes()) if _EDITION_FILE.is_file() else {}
_PROFILE_FILE = _EDITION_FILE.with_name("profiles.json")
_PROFILES = json.loads(_PROFILE_FILE.read_bytes()) if _PROFILE_FILE.is_file() else {}


def _fingerprint(fields: list) -> int:
    """Match the change detector in web/src/english/editions.ts."""
    value = 0
    for char in json.dumps(fields, ensure_ascii=False, separators=(",", ":")):
        value = (value * 31 + ord(char)) & 0xFFFFFFFF
    return value


def _reviewed_profile(pid: str, project: dict) -> bool:
    entry = _PROFILES.get(pid, {})
    analysis = project.get("latest_analysis") or {}
    editorial = analysis.get("editorial") or {}
    evidence = project.get("evidence") or {}
    if (
        entry.get("index") is not True
        or not all(
            entry.get(key, "").strip() for key in ("title", "workflow", "technology", "limit")
        )
        or project.get("project_id") != pid
        or project.get("analysis_status") != "approved"
        or not (editorial.get("one_sentence") or "").strip()
        or (project.get("primary_link_health") or {}).get("status") == "unsafe"
        or evidence.get("project_id") != pid
        or not evidence.get("evidence")
    ):
        return False
    sources = [[e["source_type"], e["source_url"], e["excerpt"]] for e in evidence["evidence"]]
    fields = [
        project["project_name"],
        project["status"],
        project["primary_url"],
        analysis["analysis_id"],
        editorial["one_sentence"],
        editorial["short_summary"],
        sources,
    ]
    return entry["fingerprint"] == _fingerprint(fields)


def _translated(report: dict) -> bool:
    entry = _EDITIONS.get(report["report_id"])
    if not entry or entry["generated"] != report.get("generated_at"):
        return False
    header = ["title", "executive_summary", "period_start", "period_end", "limitations"]
    if entry["fingerprint"] != _fingerprint([report.get(k) for k in header]):
        return False
    seen = set()
    for group in (
        "business_findings",
        "technology_findings",
        "social_findings",
        "cross_perspective_findings",
        "watch_signals",
        "counterevidence",
    ):
        for claim in report.get(group, []):
            key = claim["claim_id"]
            finding = entry["findings"].get(key)
            if key in seen or not finding or not finding["text"].strip():
                return False
            fields = ["headline", "statement", "caveats", "project_ids", "limitations"]
            if finding["fingerprint"] != _fingerprint([group, *(claim.get(k) for k in fields)]):
                return False
            seen.add(key)
    return seen == entry["findings"].keys()


def build(origin: str, get: Callable[[str], dict], *, available: set[str] | None = None) -> bytes:
    if not re.fullmatch(r"https://[a-z0-9.-]+|http://127\.0\.0\.1:\d+", origin):
        raise ValueError("Expected the configured HTTPS origin or a loopback test server")
    current = get("current")
    release = current["release_id"]
    version = current["data_version"]
    if not version or not re.fullmatch(r"web-release-[a-zA-Z0-9_-]+", release):
        raise ValueError("Invalid versioned release path")

    def document(path: str) -> dict:
        data = get(f"{release}/documents/{path}.json")
        for record in (data, data.get("meta", {}), data.get("report", {})):
            if record.get("data_version", version) != version:
                raise ValueError("Mixed data versions")
        return data

    def key(value: str, prefix: str) -> str:
        if not re.fullmatch(prefix + r"-[a-zA-Z0-9_-]+", value) or len(value) > 128:
            raise ValueError(f"Unexpected {prefix} ID")
        return value

    def catalog(path: str, field: str) -> list:
        index = document(path)
        if len(index[field]) != index["total"] or index["data_version"] != version:
            raise ValueError(f"Incomplete {field} catalog")
        return index[field]

    paths = list(PAGES) + ["/en" + path for path in PAGES]
    required = {
        "overview.json",
        "projects/pages/001.json",
        "analytics/charts/index.json",
        "analytics/matrices/index.json",
        "projects/references.json",
    }
    index = document("projects/index")
    count = index["total"]
    if (
        index["meta"]["data_version"] != version
        or not 0 < count <= 50000
        or not 0 < index["search_shard_count"] <= count
    ):
        raise ValueError("Invalid project catalog")
    seen = set()
    for number in range(1, index["search_shard_count"] + 1):
        for row in document(f"projects/search/{number:03}")["projects"]:
            project = key(row["project_id"], "project")
            if project in seen:
                raise ValueError("Duplicate project")
            seen.add(project)
            if row["analysis_status"] == "approved" and (row.get("one_sentence") or "").strip():
                paths.append("/projects/" + project)
                required.add(f"projects/{project}.json")
                if _PROFILES.get(project, {}).get("index") is True and _reviewed_profile(
                    project, document("projects/" + project)["project"]
                ):
                    paths.append("/en/projects/" + project)
    if len(seen) != count:
        raise ValueError("Incomplete projects")
    for report in catalog("macro-reports/index", "reports"):
        if report["report_type"] == "weekly":
            continue
        rid = key(report["report_id"], "macro-report")
        detail = document("macro-reports/" + rid)["report"]
        if (
            detail["report_id"] != rid
            or detail["report_type"] != report["report_type"]
            or detail["data_version"] != version
        ):
            raise ValueError("Mismatched report")
        if detail["validation_status"] == "validated" and detail["executive_summary"].strip():
            paths.append("/reports/" + rid)
            if _translated(detail):
                paths.append("/en/reports/" + rid)
    for signal in catalog("analytics/signals/index", "signals"):
        if signal["evidence_grade"] in {"strong", "moderate"}:
            insight = key(signal["insight_id"], "insight")
            paths.extend(("/analytics/trends/" + insight, "/en/analytics/trends/" + insight))
            required.add(f"analytics/signals/{insight}.json")
    if available is not None and not required.issubset(available):
        raise ValueError("Missing public documents for indexable pages")
    if len(paths) > 50000 or len(paths) != len(set(paths)):
        raise ValueError("Oversized or duplicate catalog")
    root = ET.Element("urlset", xmlns="http://www.sitemaps.org/schemas/sitemap/0.9")
    for path in paths:
        ET.SubElement(ET.SubElement(root, "url"), "loc").text = origin + path
    latest = get("current")
    if latest["release_id"] != release or latest["data_version"] != version:
        raise ValueError("Web Release changed during generation")
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)

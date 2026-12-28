import json
import runpy
from pathlib import Path
from types import SimpleNamespace
from xml.etree import ElementTree as ET

import pytest
from cid_insights_api.app import create_app
from fastapi.testclient import TestClient

build = runpy.run_path(str(Path(__file__).resolve().parents[2] / "scripts/search_sitemap.py"))[
    "build"
]


@pytest.fixture
def documents():
    return {
        "current": {"release_id": "web-release-a", "data_version": "a"},
        "web-release-a/documents/projects/index.json": {
            "meta": {"data_version": "a"},
            "total": 3,
            "search_shard_count": 2,
        },
        "web-release-a/documents/projects/search/001.json": {
            "projects": [
                {"project_id": "project-1", "analysis_status": "approved", "one_sentence": "正文"},
                {
                    "project_id": "project-2",
                    "analysis_status": "not_analyzed",
                    "one_sentence": "简介",
                },
            ],
        },
        "web-release-a/documents/projects/search/002.json": {
            "projects": [
                {"project_id": "project-3", "analysis_status": "approved", "one_sentence": "  "},
            ],
        },
        "web-release-a/documents/macro-reports/index.json": {
            "reports": [
                {"report_id": "macro-report-1", "report_type": "monthly"},
                {"report_id": "macro-report-2", "report_type": "weekly"},
            ],
            "data_version": "a",
            "total": 2,
        },
        "web-release-a/documents/macro-reports/macro-report-1.json": {
            "report": {
                "report_id": "macro-report-1",
                "report_type": "monthly",
                "data_version": "a",
                "validation_status": "validated",
                "executive_summary": "报告正文",
            },
        },
        "web-release-a/documents/analytics/signals/index.json": {
            "signals": [
                {"insight_id": "insight-1", "evidence_grade": "strong"},
                {"insight_id": "insight-2", "evidence_grade": "watch"},
                {"insight_id": "insight-3", "evidence_grade": "moderate"},
            ],
            "data_version": "a",
            "total": 3,
        },
    }


def test_sitemap_routes(documents):
    root = ET.fromstring(build("https://example.org", documents.__getitem__))
    urls = [item.text for item in root.findall("{*}url/{*}loc")]
    assert len(urls) == len(set(urls))
    assert all(url.startswith("https://example.org/") for url in urls)
    assert not any(part in url for url in urls for part in ["/api/", "/admin/", "?", "#"])
    assert "https://example.org/projects/project-1" in urls
    assert "https://example.org/reports/macro-report-1" in urls
    assert "https://example.org/analytics/trends/insight-1" in urls
    assert "https://example.org/analytics/trends/insight-3" in urls
    assert "https://example.org/en/" in urls
    assert "https://example.org/en/projects" in urls
    assert "https://example.org/en/analytics/trends/insight-1" in urls
    assert "https://example.org/en/projects/project-1" not in urls
    assert "https://example.org/about" in urls
    assert "https://example.org/en/about" in urls
    assert len(urls) == 26
    assert not any(
        part in url
        for url in urls
        for part in [
            "associations",
            "metric-definitions",
            "project-2",
            "project-3",
            "insight-2",
            "macro-report-2",
        ]
    )


@pytest.mark.parametrize("value", ["../admin", "project-x?y", "project-x/other", "project-x#y"])
def test_rejects_unexpected_path(documents, value):
    project = documents["web-release-a/documents/projects/search/001.json"]["projects"][0]
    project["project_id"] = value
    with pytest.raises(ValueError):
        build("https://example.org", documents.__getitem__)


def test_rejects_release_change(documents):
    def get(key):
        if key.endswith("signals/index.json"):
            documents["current"] = {"release_id": "web-release-b", "data_version": "b"}
        return documents[key]

    with pytest.raises(ValueError, match="changed"):
        build("https://example.org", get)


def test_sitemap_version_cache_and_failure(documents, monkeypatch):
    monkeypatch.setenv("CID_API_BASE_URL", "https://example.org")
    reads = []

    def read(release, path):
        reads.append(path)
        item = documents.get(f"{release}/documents/{path}")
        return SimpleNamespace(content=json.dumps(item), release_id=release) if item else None

    app = create_app(
        store=SimpleNamespace(
            current_web_release=lambda: documents["current"],
            web_release_document=read,
            web_release_paths=lambda _: {
                "overview.json",
                "projects/pages/001.json",
                "analytics/charts/index.json",
                "analytics/matrices/index.json",
                "projects/references.json",
                "projects/project-1.json",
                "analytics/signals/insight-1.json",
                "analytics/signals/insight-3.json",
            },
        )
    )
    client = TestClient(app)
    result = client.get("/sitemap.xml", headers={"Host": "untrusted.example"})
    assert result.status_code == 200 and b"untrusted.example" not in result.content
    count = len(reads)
    head = client.head("/sitemap.xml")
    assert head.status_code == 200 and not head.content and len(reads) == count
    assert head.headers["content-length"] == str(len(result.content))
    documents["current"] = {"release_id": "web-release-b", "data_version": "b"}
    failed = client.get("/sitemap.xml")
    assert failed.status_code == 503 and failed.headers["Retry-After"] == "60"


def test_mixed_report_version_is_rejected(documents):
    documents["web-release-a/documents/macro-reports/macro-report-1.json"]["report"][
        "data_version"
    ] = "b"
    with pytest.raises(ValueError, match="Mixed"):
        build("https://example.org", documents.__getitem__)


def test_missing_public_detail_is_not_advertised(documents):
    with pytest.raises(ValueError, match="Missing public documents"):
        build("https://example.org", documents.__getitem__, available=set())


def test_english_project_requires_matching_reviewed_sources(documents, monkeypatch):
    from cid_insights_api import sitemap

    pid = "project-1"
    source = ["official_readme", "https://example.org/source", "Reviewed excerpt"]
    project = {
        "project_id": pid,
        "project_name": "Demo",
        "primary_url": "https://example.org/",
        "status": "active",
        "analysis_status": "approved",
        "latest_analysis": {
            "analysis_id": "a1",
            "editorial": {"one_sentence": "正文", "short_summary": "摘要"},
        },
        "evidence": {
            "project_id": pid,
            "evidence": [dict(zip(("source_type", "source_url", "excerpt"), source, strict=True))],
        },
    }
    documents["web-release-a/documents/projects/project-1.json"] = {"project": project}
    entry = {
        "fingerprint": sitemap._fingerprint(
            ["Demo", "active", "https://example.org/", "a1", "正文", "摘要", [source]]
        ),
        "index": True,
        "title": "Title",
        "workflow": "Workflow",
        "technology": "Technology",
        "limit": "Limit",
    }
    monkeypatch.setitem(sitemap._PROFILES, pid, entry)
    url = b"https://example.org/en/projects/project-1"
    assert url in build("https://example.org", documents.__getitem__)
    project["evidence"]["evidence"][0]["excerpt"] = "changed"
    assert url not in build("https://example.org", documents.__getitem__)


def test_english_report_sitemap_follows_reviewed_claims(documents, monkeypatch):
    from cid_insights_api import sitemap

    rid = "macro-report-1"
    report = documents[f"web-release-a/documents/macro-reports/{rid}.json"]["report"]
    report.update(
        generated_at="2026-01-01",
        title="项目",
        period_start="a",
        period_end="b",
        limitations=[],
        business_findings=[
            {"claim_id": name, "statement": text} for name, text in [("a", "甲"), ("b", "乙")]
        ],
    )
    entry = {
        "generated": report["generated_at"],
        "fingerprint": sitemap._fingerprint(["项目", "报告正文", "a", "b", []]),
        "findings": {
            claim["claim_id"]: {
                "text": "Reviewed finding",
                "fingerprint": sitemap._fingerprint(
                    ["business_findings", None, claim["statement"], None, None, None]
                ),
            }
            for claim in report["business_findings"]
        },
    }
    monkeypatch.setitem(sitemap._EDITIONS, rid, entry)

    def listed():
        return b"/en/reports/macro-report-1" in build("https://example.org", documents.__getitem__)

    assert listed()
    report["business_findings"].reverse()
    assert listed()
    report["business_findings"][0]["statement"] = "修订"
    assert not listed()
    report["business_findings"][0]["statement"] = "乙"
    report["generated_at"] = "changed"
    assert not listed()

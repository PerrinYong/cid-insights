import json
from concurrent.futures import ThreadPoolExecutor

from cid_insights_api.app import create_app
from cid_insights_api.project_search import DirectoryCache
from cid_insights_api.store import WebReleaseDocument
from fastapi.testclient import TestClient


def row(name, date, domain="developer_tools"):
    return {
        "project_id": "project-" + name,
        "project_name": name,
        "developer_name": "Maker",
        "collected_on": date,
        "primary_domain": domain,
        "analysis_status": "approved",
        "user_tags": ["developers", "developers"],
        "technology_tags": ["javascript"],
        "product_forms": ["cli"],
        "capability_tags": ["convert_files"],
        "pricing_models": ["free", "仅个人免费"],
        "one_sentence": "处理用户上传的图片",
        "usage_contexts": ["批量转换文件格式"],
        "status": "active",
    }


class PublicStore:
    release = "r1"
    reads = 0
    incomplete = False

    def current_web_release(self):
        return {"release_id": self.release, "data_version": self.release}

    def web_release_document(self, release_id, path):
        assert release_id == self.release
        payload = {
            "projects/index.json": {
                "total": 4,
                "page_size": 2,
                "search_shard_count": 2,
                "meta": {"data_version": release_id},
                "facets": {"pricing_model": ["free", "仅个人免费"]},
            },
            "presentation.json": {"value_labels": {"status": {"active": "线上可用"}}},
        }[path]
        content = json.dumps(payload)
        return WebReleaseDocument(release_id, path, "test", len(content), content)

    def project_shards(self, release_id, count):
        assert release_id == self.release and count == 2
        self.reads += 1
        yield json.dumps({"projects": [row("中", "2026-02-01"), row("波", None)]})
        if not self.incomplete:
            yield json.dumps(
                {"projects": [row("安", "2026-02-01"), row("丁", "2024-01-01", "other")]}
            )


def test_directory_query_contract_and_parity():
    store = PublicStore()
    client = TestClient(create_app(store=store))
    base = "/api/v1/web-releases/r1/projects/"
    assert client.get(base + "catalog").json()["facets"]["pricing_model"] == ["free"]
    assert store.reads == 0

    def search(**params):
        response = client.get(base + "search", params=params)
        assert response.status_code == 200
        data = response.json()
        assert data["meta"]["data_version"] == "r1"
        assert data["page"] == params.get("page", 1)
        assert len(data["projects"]) <= data["page_size"] == 2
        return data["total"], "".join(r["project_name"] for r in data["projects"])

    filters = dict(analysis="approved", user="developers", domain="developer_tools")
    assert search(**filters) == (3, "安中")
    assert search(**filters, page=2) == (3, "波")
    assert search(**filters, page=3) == (3, "")
    assert search(sort="collected_asc") == (4, "丁安")
    assert search(sort="name_asc") == (4, "安波")
    assert search(sort="name_desc") == (4, "中丁")
    assert search(technology="javascript", pricingModel="仅个人免费") == (4, "安中")
    assert search(technology="python") == (0, "")
    for text in ["  mAkEr ", "批量转换", "开发工具", "线上可用", "developer_tools"]:
        assert search(search=text)[0] > 0
    assert search(search="command line", language="en")[0] == 4
    assert search(search="command line")[0] == 0
    for params in [{"page": 0}, {"sort": "invalid"}, {"private": "x"}, {"search": "x" * 2049}]:
        assert client.get(base + "search", params=params).status_code == 422
    assert store.reads == 1


def test_mentions_are_literal_field_local_and_isolated_from_default_cache():
    class MentionStore(PublicStore):
        def project_shards(self, release_id, count):
            self.reads += 1
            yield json.dumps(
                {
                    "projects": [
                        row("SRT字幕", None),
                        row("SRTP", None),
                        row("2srt", None),
                        dict(row("字幕", None), one_sentence="把.sRt转换成[字幕]+"),
                    ]
                }
            )

    store = MentionStore()
    client = TestClient(create_app(store=store))
    path = "/api/v1/web-releases/r1/projects/search"

    def names(text, **options):
        response = client.get(path, params={"search": text, **options})
        assert response.status_code == 200
        return {r["project_name"] for r in response.json()["projects"]}

    for language in ("zh", "en"):
        options = {"match": "mention", "language": language}
        assert names("SRT", language=language) != {"SRT字幕", "字幕"}
        assert names("SRT", **options) == {"SRT字幕", "字幕"}
        assert names("[字幕]+", **options) == {"字幕"}
        for term in ("Maker", "批量转换", "javascript", "command line", "字幕 把", ".*"):
            assert not names(term, **options)
    assert store.reads == 1
    assert client.get(path, params={"match": "regex"}).status_code == 422


def test_grouped_pages_use_the_same_search_and_replace_only_the_two_axes():
    class GroupStore(PublicStore):
        def project_shards(self, release_id, count):
            self.reads += 1
            projects = []
            for n, forms in enumerate([["web", "desktop"], ["web"], ["desktop"], []]):
                project = row(str(n), None, "developer_tools" if "web" in forms else "other")
                project["primary_jtbd"] = "build" if "desktop" in forms else "edit"
                project["product_forms"] = forms
                projects.append(project)
            yield json.dumps({"projects": projects})

    store = GroupStore()
    client = TestClient(create_app(store=store))
    path = "/api/v1/web-releases/r1/projects/search"
    for left, right in [("domain:developer_tools", "jtbd:build"), ("form:web", "form:desktop")]:
        params = dict(left=left, right=right, match="mention", search="图片")
        for n, key in enumerate(["both", "left", "right", "neither"]):
            data = client.get(path, params={**params, "group": key}).json()
            assert data["groups"] == dict(both=1, left=1, right=1, neither=1)
            assert data["total"] == 1 and data["projects"][0]["project_name"] == str(n)
        assert client.get(path, params={**params, "page": 2}).json()["total"] == 4
        assert client.get(path, params={**params, "user": "other"}).json()["total"] == 0
    for invalid in ({"group": "left"}, {"window": "../bad"}, {"left": left, "right": left}):
        assert client.get(path, params=invalid).status_code == 422
    conflict = dict(left="domain:developer_tools", right="jtbd:build", domain="other")
    assert client.get(path, params=conflict).status_code == 422
    assert store.reads == 1


def test_directory_window_pins_only_verified_first_listing_population():
    key = "comparison-calendar_month-primary_domain-developer_tools"

    class PeriodStore(PublicStore):
        version = "r1"
        count = 1

        def web_release_document(self, release_id, path):
            if path.startswith("research/comparisons/"):
                item = {
                    "comparison_id": key,
                    "metric_id": "calendar_month.primary_domain.developer_tools.share",
                    "baseline_period_ids": ["2025-01"],
                    "baseline_denominator": 2,
                    "baseline_count": self.count,
                }
            elif path.startswith(
                "analytics/chart-datasets/chart-dataset-calendar_month-source-activity/"
            ):
                item = {
                    "period": "2025-01",
                    "period_status": "closed",
                    "project_ids": ["project-中", "project-丁"],
                }
            else:
                return super().web_release_document(release_id, path)
            data = dict(
                data_version=self.version,
                collection=path.split("/")[-3],
                page=1,
                page_count=1,
                items=[item],
            )
            return WebReleaseDocument(release_id, path, "test", 0, json.dumps(data))

    path = "/api/v1/web-releases/r1/projects/search"
    params = dict(window="baseline:" + key, analysis="approved", domain="developer_tools")
    store = PeriodStore()
    client = TestClient(create_app(store=store))
    assert client.get(path, params=params).json()["projects"][0]["project_name"] == "中"
    params["domain"] = "other"
    assert client.get(path, params=params).json()["projects"][0]["project_name"] == "丁"
    assert store.reads == 1
    store.count = 2
    assert TestClient(create_app(store=store)).get(path, params=params).status_code == 503
    store.count, store.version = 1, "r2"
    assert TestClient(create_app(store=store)).get(path, params=params).status_code == 503


def test_single_flight_and_atomic_version_switch():
    store = PublicStore()
    cache = DirectoryCache()
    with ThreadPoolExecutor(4) as pool:
        results = list(pool.map(lambda _: cache.get(store, "r1"), range(8)))
    assert all(r is results[0] for r in results) and store.reads == 1
    client = TestClient(create_app(store=store))
    path = "/api/v1/web-releases/{}/projects/search"
    assert client.get(path.format("r1")).status_code == 200
    store.release = "r2"
    store.incomplete = True
    assert client.get(path.format("r2")).status_code == 503
    assert client.get(path.format("r1")).json()["meta"]["data_version"] == "r1"
    store.incomplete = False
    assert client.get(path.format("r2")).json()["meta"]["data_version"] == "r2"
    assert client.get(path.format("r1")).status_code == 409


def test_project_names_and_example_pages_are_bounded_and_release_scoped():
    class ExampleStore(PublicStore):
        version = "r1"

        def project_shards(self, release_id, count):
            self.reads += 1
            yield json.dumps({"projects": [row(key, None) for key in "abcd"]})

        def web_release_document(self, release_id, path):
            if path != "analytics/matrices/users/pages/002.json":
                return super().web_release_document(release_id, path)
            payload = {
                "schema_version": "1.0",
                "data_version": self.version,
                "page": 2,
                "page_count": 3,
                "collection": "users",
                "items": [
                    {
                        "count": 4,
                        "row_denominator": 51,
                        "evidence_grade": "strong",
                        "project_ids": ["project-c", "project-missing", "project-a", "project-d"],
                    },
                    {"count": 1, "project_ids": ["project-c"]},
                    {"count": 0},
                ],
            }
            return WebReleaseDocument(release_id, path, "test", 0, json.dumps(payload))

    store = ExampleStore()
    client = TestClient(create_app(store=store))
    base = "/api/v1/web-releases/r1/"
    names = base + "projects/names"
    result = client.get(names, params={"ids": ["project-b", "project-b", "project-missing"]})
    assert result.json() == {"names": {"project-b": "b"}, "release_id": "r1", "data_version": "r1"}
    assert client.get(names, params={"ids": ["project-a"] * 41}).status_code == 422
    assert client.get(names, params={"ids": "invalid"}).status_code == 400
    assert client.get(names).status_code == 422
    url = base + "research-pages/matrices/users/2"
    page = client.get(url).json()
    assert page["example_names"] == {"project-c": "c", "project-a": "a"}
    assert page["items"][0] == {
        "count": 4,
        "row_denominator": 51,
        "evidence_grade": "strong",
        "example_project_ids": ["project-c", "project-missing", "project-a"],
    }
    assert page["items"][2] == {"count": 0}
    assert store.reads == 1
    assert client.get(base + "research-pages/research/observations/1").status_code == 404
    assert client.get(base + "research-pages/matrices/users/0").status_code == 404
    store.version = "r2"
    assert client.get(url).status_code == 503
    store.release = "r2"
    assert client.get(url.replace("r1", "r2")).json()["release_id"] == "r2"
    assert client.get(names + "?ids=project-b").status_code == 409
    assert client.get(url).status_code == 409

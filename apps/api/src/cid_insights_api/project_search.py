"""Read-only search over a single published Browser Projection, never analysis tables."""

import json
import os
import re
import zlib
from array import array
from collections import defaultdict
from functools import lru_cache
from pathlib import Path
from threading import Lock
from typing import Literal

import duckdb
from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, model_validator
from pydantic_core import from_json, to_json

from cid_insights_api.store import ApiStore

_ASSETS = Path(
    os.environ.get("CID_SEARCH_ASSETS", Path(__file__).resolve().parents[4] / "apps/web/src")
)
_ZH = json.loads((_ASSETS / "taxonomy/values.json").read_bytes())
_EN = json.loads((_ASSETS / "english/values.json").read_bytes())
_INTROS = json.loads((_ASSETS / "english/introductions.json").read_bytes())

# Order mirrors searchableProjectText, including values that have no separate filter.
_FIELDS = {
    "domain": ("primary_domain", "primary_domain"),
    "jtbd": ("primary_jtbd", "primary_jtbd"),
    "user": ("user_tags", "target_user"),
    "productForm": ("product_forms", "product_form"),
    "capability": ("capability_tags", "capability"),
    "deliveryMode": ("delivery_modes", "delivery_mode"),
    "technology": ("technology_tags", "technology"),
    "humanNeed": ("human_need_tags", "human_need"),
    "technicalDomain": ("technical_domain_tags", "technical_domain"),
    "technicalLayer": ("technical_layer_tags", "technical_layer"),
    "pricingModel": ("pricing_models", "pricing_model"),
    "monetizationStatus": ("monetization_status", "monetization_status"),
    "openSource": ("open_source", "open_source"),
    "aiRole": ("ai_role", "ai_role"),
    "status": ("status", "status"),
    "sourceBoard": ("source_boards", "source_board"),
}


_AXES = {
    "domain": "domain",
    "user": "user",
    "jtbd": "jtbd",
    "form": "productForm",
    "delivery": "deliveryMode",
}


class ProjectQuery(BaseModel):
    model_config = ConfigDict(extra="forbid", str_max_length=2048, frozen=True)

    page: int = Field(1, ge=1, le=10_000_000)
    sort: Literal["collected_desc", "collected_asc", "name_asc", "name_desc"] = "collected_desc"
    language: Literal["zh", "en"] = "zh"
    search: str = ""
    match: Literal["mention"] | None = None
    left: str = ""
    right: str = ""
    group: Literal["both", "left", "right", "neither"] | None = None
    window: str = ""
    analysis: str = "all"
    domain: str = ""
    user: str = ""
    jtbd: str = ""
    productForm: str = ""
    aiRole: str = ""
    status: str = ""
    sourceBoard: str = ""
    deliveryMode: str = ""
    capability: str = ""
    technology: str = ""
    humanNeed: str = ""
    technicalDomain: str = ""
    pricingModel: str = ""
    monetizationStatus: str = ""
    openSource: str = ""

    @model_validator(mode="after")
    def check_axes(self):
        if self.left or self.right or self.group:
            for term in (self.left, self.right):
                axis, _, value = term.partition(":")
                if axis not in _AXES or not re.fullmatch("[a-z0-9_]+", value) or value == "unknown":
                    raise ValueError("Invalid comparison axis")
                if getattr(self, _AXES[axis]):
                    raise ValueError("Remove conflicting filters before grouping")
            if self.left.split(":")[0] == self.right.split(":")[0] and {
                self.left,
                self.right,
            } != {"form:web", "form:desktop"}:
                raise ValueError("Choose distinct dimensions")
        if self.window and not re.fullmatch(
            "(baseline|recent):comparison-[a-z0-9_-]+", self.window
        ):
            raise ValueError("Invalid published window")
        return self


def _english_text(row: dict) -> str:
    intro = ""
    entry = _INTROS.get(row["project_id"])
    if entry and row.get("one_sentence"):
        fingerprint = 0
        for char in row["one_sentence"]:
            fingerprint = (fingerprint * 31 + ord(char)) & 0xFFFFFFFF
        if fingerprint == entry[0]:
            intro = entry[1]
    tags = [row.get("primary_domain") or ""]
    for key in ("user_tags", "technology_tags", "capability_tags", "product_forms"):
        tags.extend(row.get(key, []))
    terms = ", ".join(_EN.get(tag) or re.sub("[_-]+", " ", tag) or "Unknown" for tag in tags)
    return f" {intro} {terms}".lower()


def _orders(names: list[str], dates: list[str], ids: list[str]) -> dict[str, array]:
    # ICU is bundled with DuckDB. Compute collation keys only once per release.
    with duckdb.connect(config={"threads": 1}) as db:
        keys = db.execute(
            "SELECT icu_sort_key(unnest, 'zh_CN') FROM unnest(?::VARCHAR[])", [names]
        ).fetchall()
    by_name = sorted(range(len(ids)), key=lambda i: (keys[i], ids[i]))
    dated = [i for i in by_name if dates[i]]
    missing = [i for i in by_name if not dates[i]]
    orders = {
        "name_asc": by_name,
        "name_desc": reversed(by_name),
        "collected_asc": sorted(dated, key=dates.__getitem__) + missing,
        "collected_desc": sorted(dated, key=dates.__getitem__, reverse=True) + missing,
    }
    ranks = {}
    for sort, order in orders.items():
        rank = array("I", [0]) * len(ids)
        for position, i in enumerate(order):
            rank[i] = position
        ranks[sort] = rank
    return ranks


class ProjectDirectory:
    def __init__(self, store: ApiStore, release_id: str):
        self.release_id = release_id

        def read(path: str) -> dict:
            doc = store.web_release_document(release_id, path)
            if doc is None or doc.release_id != release_id:
                raise ValueError("Missing project document")
            return from_json(doc.content)

        catalog = read("projects/index.json")
        self.meta = catalog["meta"]
        self.size = catalog["page_size"]
        if not 1 <= self.size <= 100:
            raise ValueError("Invalid page size")
        labels = {k: dict(v) for k, v in _ZH.items()}
        for key, values in read("presentation.json")["value_labels"].items():
            labels.setdefault(key, {}).update(values)
        self.rows: list[bytes] = []
        self.words: list[bytes] = []
        self.mentions: list[tuple[bytes, bytes]] = []
        self.english: list[bytes] = []
        self.postings = defaultdict(lambda: array("I"))
        names, dates, ids = [], [], []
        for shard in store.project_shards(release_id, catalog["search_shard_count"]):
            for row in from_json(shard)["projects"]:
                i = len(self.rows)
                names.append(row["project_name"])
                dates.append(row.get("collected_on") or "")
                ids.append(row["project_id"])
                self.postings["analysis", row["analysis_status"]].append(i)
                words = [
                    names[-1],
                    row["developer_name"],
                    row.get("one_sentence") or "",
                    *row["usage_contexts"],
                ]
                for field, (key, dimension) in _FIELDS.items():
                    raw = row.get(key)
                    lookup = labels.get(dimension, {})
                    for value in raw if isinstance(raw, list) else [raw]:
                        if not value:
                            continue
                        self.postings[field, value].append(i)
                        alias = value
                        if field == "pricingModel":
                            alias = re.sub("[ -]", "_", value.lower())
                        words.extend((value, lookup.get(value) or lookup.get(alias) or value))
                self.words.append(" ".join(words).lower().encode())
                self.mentions.append(
                    (names[-1].lower().encode(), (row.get("one_sentence") or "").lower().encode())
                )
                self.english.append(_english_text(row).encode())
                self.rows.append(zlib.compress(to_json(row), level=1))
        if len(ids) != catalog["total"] or len(set(ids)) != len(ids):
            raise ValueError("Incomplete project directory")
        self.names = dict(zip(ids, names, strict=True))
        self._read = read
        self._populations = lru_cache(maxsize=2)(self._load_population)
        self.ranks = _orders(names, dates, ids)
        # Only row ordinals, never another copy of the matching projects. Cache is release-local.
        self.matches = lru_cache(maxsize=16)(self._matches)

    def _pages(self, root: str, collection: str):
        page = 1
        while True:
            data = self._read(f"{root}/{collection}/pages/{page:03d}.json")
            if (
                data["data_version"] != self.meta["data_version"]
                or data["collection"] != collection
                or data["page"] != page
            ):
                raise HTTPException(503, "Mixed research release")
            yield from data["items"]
            if page >= data["page_count"]:
                return
            page += 1

    def _load_population(self, grain: str):
        # Only frozen first-listing cohorts, never the directory's last collected date.
        periods = {
            row["period"]: set(row["project_ids"])
            for row in self._pages(
                "analytics/chart-datasets", f"chart-dataset-{grain}-source-activity"
            )
            if row["period_status"] == "closed"
        }
        comparisons = {row["comparison_id"]: row for row in self._pages("research", "comparisons")}
        return periods, comparisons

    def _window_members(self, window: str) -> set[int]:
        side, _, key = window.partition(":")
        grain = "iso_week" if key.startswith("comparison-iso_week-") else "calendar_month"
        periods, comparisons = self._populations(grain)
        if key not in comparisons:
            raise HTTPException(422, "Unknown comparison")
        row = comparisons[key]
        match = re.fullmatch(
            r"(iso_week|calendar_month)\.([a-z_]+)\.([a-z_]+)\.share", row["metric_id"]
        )
        if not match or match[1] != grain or match[3] == "unknown":
            raise HTTPException(422, "Unavailable comparison")
        field = next((k for k, (_, d) in _FIELDS.items() if d == match[2]), None)
        if not field:
            raise HTTPException(422, "Unsupported dimension")
        selected = row[side + "_period_ids"]
        if not selected or not all(p in periods for p in selected):
            raise HTTPException(503, "Missing periods")
        ids = set().union(*(periods[p] for p in selected))
        population = {i for i, pid in enumerate(self.names) if pid in ids}
        population.intersection_update(self.postings.get(("analysis", "approved"), ()))
        members = population.intersection(self.postings.get((field, match[3]), ()))
        if len(population) != row[side + "_denominator"] or len(members) != row[side + "_count"]:
            raise HTTPException(503, "Published counts do not match")
        # The ordinary facet stays editable. Only the first-listing cohort is pinned.
        return population

    def _matches(self, query: ProjectQuery) -> array:
        lists = [
            self.postings.get((key, value), ())
            for key, value in query.model_dump(exclude_defaults=True).items()
            if key in _FIELDS or key == "analysis"
        ]
        if query.window:
            lists.append(self._window_members(query.window))
        if lists:
            first, *others = sorted(lists, key=len)
            candidates = set(first)
            for posting in others:
                candidates.intersection_update(posting)
        else:
            candidates = range(len(self.rows))
        needle = query.search.strip().lower().encode()
        if needle and query.match == "mention":
            # ASCII alphanumerics form words even next to Chinese text. Never join fields.
            left = b"(?<![a-z0-9])" if needle[:1].isalnum() else b""
            right = b"(?![a-z0-9])" if needle[-1:].isalnum() else b""
            literal = re.compile(left + re.escape(needle) + right)
            candidates = [
                i for i in candidates if any(literal.search(field) for field in self.mentions[i])
            ]
        elif needle:
            en = query.language == "en"
            if en:
                candidates = [i for i in candidates if needle in self.words[i] + self.english[i]]
            else:
                candidates = [i for i in candidates if needle in self.words[i]]
        return array("I", sorted(candidates, key=self.ranks[query.sort].__getitem__))

    def page(self, query: ProjectQuery) -> dict:
        updates = {"page": 1, "left": "", "right": "", "group": None}
        axes = []
        if query.left:
            for term in (query.left, query.right):
                axis, value = term.split(":")
                field = _AXES[axis]
                if (field, value) not in self.postings:
                    raise HTTPException(422, "Unknown comparison value")
                axes.append(set(self.postings[field, value]))
        candidates = self.matches(query.model_copy(update=updates))
        extra = {}
        if axes:
            keys = ("neither", "right", "left", "both")
            groups = {name: [] for name in keys}
            for i in candidates:
                groups[keys[2 * (i in axes[0]) + (i in axes[1])]].append(i)
            extra["groups"] = {key: len(group) for key, group in groups.items()}
            if query.group:
                candidates = groups[query.group]
        start = (query.page - 1) * self.size
        rows = candidates[start : start + self.size]
        return {
            "schema_version": "1.0",
            **extra,
            "meta": self.meta,
            "page": query.page,
            "page_size": self.size,
            "total": len(candidates),
            "projects": [from_json(zlib.decompress(self.rows[i])) for i in rows],
        }


class DirectoryCache:
    """Single flight. Never replace a warm current index with a historical URL."""

    def __init__(self):
        self.current: ProjectDirectory | None = None
        self.lock = Lock()

    def get(self, store: ApiStore, release_id: str) -> ProjectDirectory:
        cached = self.current
        if cached and cached.release_id == release_id:
            return cached
        with self.lock:
            if self.current and self.current.release_id == release_id:
                return self.current
            release = store.current_web_release()
            if not release or release["release_id"] != release_id:
                raise HTTPException(409, "Reload the directory for the current release")
            directory = ProjectDirectory(store, release_id)
            if directory.meta["data_version"] != release["data_version"]:
                raise ValueError("Wrong directory version")
            self.current = directory
            return directory

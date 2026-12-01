from __future__ import annotations

from contextlib import contextmanager
from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any

import pymysql
from cid_insights.contracts.serving import ServingFile, ServingManifest
from cid_insights_api import store as store_module
from cid_insights_api.contracts import WebReleaseUploadPlanRequest
from cid_insights_api.store import MySqlApiStore


class FakeSubmission:
    def model_dump(self, *, mode: str) -> dict[str, str]:
        assert mode == "json"
        return {"value": "test"}


class FakeConnection:
    def __init__(self) -> None:
        self.commits = 0
        self.rollbacks = 0

    def commit(self) -> None:
        self.commits += 1

    def rollback(self) -> None:
        self.rollbacks += 1


def test_web_release_plan_reuses_blobs_and_staged_content_by_hash(monkeypatch: Any) -> None:
    paths = [
        "overview.json",
        "projects/index.json",
        "projects/pages/001.json",
        "analytics/overview.json",
        "analytics/trends.json",
        "analytics/landscape.json",
    ]
    hashes = [f"{index + 1:064x}" for index in range(5)] + [f"{5:064x}"]
    files = [
        ServingFile(path=path, sha256=sha256, byte_count=100 + index)
        for index, (path, sha256) in enumerate(zip(paths, hashes, strict=True))
    ]
    files[-1] = ServingFile(path=paths[-1], sha256=hashes[-1], byte_count=104)

    class PlanningCursor:
        def __init__(self) -> None:
            self.rows: list[dict[str, Any]] = []

        def __enter__(self) -> PlanningCursor:
            return self

        def __exit__(self, *_args: object) -> None:
            return None

        def execute(self, query: str, _values: object | None = None) -> None:
            if "FROM web_release_document_blobs" in query:
                self.rows = [{"sha256": hashes[0], "byte_count": 100}]
            elif "FROM web_release_staged_documents" in query:
                self.rows = [{"source_path": paths[1], "sha256": hashes[1], "byte_count": 101}]
            else:
                raise AssertionError(query)

        def fetchall(self) -> list[dict[str, Any]]:
            return self.rows

    class PlanningConnection:
        def __init__(self) -> None:
            self.planning_cursor = PlanningCursor()

        def cursor(self) -> PlanningCursor:
            return self.planning_cursor

    @contextmanager
    def fake_mysql_connection(_settings: Any):
        yield PlanningConnection()

    monkeypatch.setattr(store_module, "mysql_connection", fake_mysql_connection)
    request = WebReleaseUploadPlanRequest(
        release_id="web-release-data-test",
        manifest=ServingManifest(
            data_version="data-test",
            generated_at=datetime.now(UTC),
            files=files,
        ),
    )

    plan = MySqlApiStore(SimpleNamespace()).plan_web_release(request)

    assert [item.path for item in plan.upload_documents] == paths[2:5]
    assert plan.document_count == 6
    assert plan.reusable_document_count == 3
    assert plan.total_byte_count == sum(item.byte_count for item in files)
    assert plan.upload_byte_count == sum(item.byte_count for item in files[2:5])


def test_transactional_submit_retries_mysql_deadlock(monkeypatch: Any) -> None:
    connections: list[FakeConnection] = []

    @contextmanager
    def fake_mysql_connection(_settings: Any):
        connection = FakeConnection()
        connections.append(connection)
        yield connection

    receipt = SimpleNamespace(resource_id="resource-test")
    writes = 0

    def write(_connection: FakeConnection) -> None:
        nonlocal writes
        writes += 1
        if writes < 3:
            raise pymysql.err.OperationalError(1213, "deadlock")

    delays: list[float] = []
    monkeypatch.setattr(store_module, "mysql_connection", fake_mysql_connection)
    monkeypatch.setattr(store_module.time, "sleep", delays.append)
    monkeypatch.setattr(MySqlApiStore, "_existing_receipt", staticmethod(lambda *_a, **_k: None))
    monkeypatch.setattr(MySqlApiStore, "_record_receipt", staticmethod(lambda *_a, **_k: receipt))

    result = MySqlApiStore(SimpleNamespace())._transactional_submit(
        kind="project_insight",
        idempotency_key="analysis-test",
        submission=FakeSubmission(),
        resource_id="resource-test",
        write=write,
        metadata={},
    )

    assert result is receipt
    assert writes == 3
    assert delays == [0.05, 0.1]
    assert [connection.rollbacks for connection in connections] == [1, 1, 0]
    assert [connection.commits for connection in connections] == [0, 0, 1]


def test_transactional_submit_does_not_retry_non_lock_error(monkeypatch: Any) -> None:
    connection = FakeConnection()

    @contextmanager
    def fake_mysql_connection(_settings: Any):
        yield connection

    monkeypatch.setattr(store_module, "mysql_connection", fake_mysql_connection)
    monkeypatch.setattr(MySqlApiStore, "_existing_receipt", staticmethod(lambda *_a, **_k: None))

    def write(_connection: FakeConnection) -> None:
        raise pymysql.err.OperationalError(1048, "invalid data")

    try:
        MySqlApiStore(SimpleNamespace())._transactional_submit(
            kind="project_insight",
            idempotency_key="analysis-test",
            submission=FakeSubmission(),
            resource_id="resource-test",
            write=write,
            metadata={},
        )
    except pymysql.err.OperationalError as error:
        assert error.args[0] == 1048
    else:
        raise AssertionError("non-lock database error must be raised")

    assert connection.rollbacks == 1

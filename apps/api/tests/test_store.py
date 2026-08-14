from __future__ import annotations

from contextlib import contextmanager
from types import SimpleNamespace
from typing import Any

import pymysql
from cid_insights_api import store as store_module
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

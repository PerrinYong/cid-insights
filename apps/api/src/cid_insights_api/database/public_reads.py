"""Bound concurrent public SELECTs without sharing transactions or caching current."""

from collections.abc import Iterator
from contextlib import contextmanager, suppress
from queue import Empty, LifoQueue

import pymysql

from cid_insights_api.database.mysql import MySqlSettings


class PublicReads:
    def __init__(self, settings: MySqlSettings, capacity: int = 4):
        self._settings = settings
        self._idle: LifoQueue[pymysql.Connection | None] = LifoQueue(capacity)
        for _ in range(capacity):
            self._idle.put_nowait(None)

    @staticmethod
    def _close(connection: pymysql.Connection) -> None:
        with suppress(pymysql.Error, OSError):
            connection.close()

    @contextmanager
    def connection(self) -> Iterator[pymysql.Connection]:
        timeout = self._settings.connect_timeout_seconds
        try:
            connection = self._idle.get(timeout=timeout)
        except Empty as exc:
            raise pymysql.OperationalError(1040, "Public read capacity exhausted") from exc
        reusable = False
        try:
            if connection is not None:
                try:
                    connection.ping(reconnect=False)
                except (pymysql.Error, OSError):
                    self._close(connection)
                    connection = None
            if connection is None:
                options = self._settings.connection_arguments()
                options.update(autocommit=True, read_timeout=timeout, write_timeout=timeout)
                connection = pymysql.connect(**options)
            yield connection
            reusable = True
        finally:
            if not reusable and connection is not None:
                self._close(connection)
            self._idle.put_nowait(connection if reusable else None)

    def close(self) -> None:
        # Called after the server has drained requests and finished project warmup.
        while True:
            try:
                connection = self._idle.get_nowait()
            except Empty:
                break
            if connection is not None:
                self._close(connection)
        for _ in range(self._idle.maxsize):
            self._idle.put_nowait(None)

from unittest.mock import MagicMock, patch

import pymysql
import pytest
from cid_insights_api.database.mysql import MySqlSettings
from cid_insights_api.database.public_reads import PublicReads
from cid_insights_api.store import MySqlApiStore


def test_current_reuses_connection_but_reads_new_pointer():
    connection = MagicMock()
    cursor = connection.cursor.return_value.__enter__.return_value
    cursor.fetchone.side_effect = [
        {"release_id": release, "report_ids": "[]"} for release in ("one", "two")
    ]
    store = MySqlApiStore(MySqlSettings("mysql://localhost/test"))
    with patch("pymysql.connect", return_value=connection) as connect:
        assert store.current_web_release()["release_id"] == "one"
        assert store.current_web_release()["release_id"] == "two"
        connect.assert_called_once()
        assert connect.call_args.kwargs["autocommit"] is True
        assert cursor.execute.call_count == 2
        store.close_public_reads()
        connection.close.assert_called_once()


def test_stale_and_failed_connections_return_capacity():
    reads = PublicReads(MySqlSettings("mysql://localhost/test"), capacity=1)
    stale, broken, fresh = MagicMock(), MagicMock(), MagicMock()
    stale.ping.side_effect = pymysql.OperationalError(2006, "disconnected")
    with patch("pymysql.connect", side_effect=[stale, broken, OSError(), fresh]):
        with reads.connection() as connection:
            assert connection is stale
        with pytest.raises(pymysql.OperationalError), reads.connection() as connection:
            assert connection is broken
            raise pymysql.OperationalError(2013, "connection lost")
        with pytest.raises(OSError), reads.connection():
            pytest.fail("connect must fail")
        with reads.connection() as connection:
            assert connection is fresh
        stale.close.assert_called_once()
        broken.close.assert_called_once()
        reads.close()
        fresh.close.assert_called_once()

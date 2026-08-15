from __future__ import annotations

import json
import urllib.error
from io import BytesIO
from typing import Any

import pytest
from cid_insights_api import client
from cid_insights_api.client import _request_timeout_seconds


class FakeResponse:
    def __init__(self, payload: dict[str, Any]) -> None:
        self._payload = payload

    def __enter__(self) -> FakeResponse:
        return self

    def __exit__(self, *_args: Any) -> None:
        return None

    def read(self) -> bytes:
        return json.dumps(self._payload).encode()


def test_upload_client_uses_publication_safe_default_timeout(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("CID_API_REQUEST_TIMEOUT_SECONDS", raising=False)

    assert _request_timeout_seconds() == 600


@pytest.mark.parametrize("value", ["invalid", "0", "3601"])
def test_upload_client_rejects_invalid_timeout(
    monkeypatch: pytest.MonkeyPatch,
    value: str,
) -> None:
    monkeypatch.setenv("CID_API_REQUEST_TIMEOUT_SECONDS", value)

    with pytest.raises(ValueError, match="CID_API_REQUEST_TIMEOUT_SECONDS"):
        _request_timeout_seconds()


def test_submit_retries_transient_network_error(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = 0
    delays: list[float] = []

    def urlopen(*_args: Any, **_kwargs: Any) -> FakeResponse:
        nonlocal calls
        calls += 1
        if calls < 3:
            raise urllib.error.URLError("temporary TLS close")
        return FakeResponse({"resource_id": "analysis-test"})

    monkeypatch.setattr(client.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(client.time, "sleep", delays.append)

    result = client.submit(
        api_base_url="https://cidi.example",
        token="test-token",
        route="/api/v1/submissions/project-insights",
        idempotency_key="analysis-test",
        payload={"analysis_id": "analysis-test"},
    )

    assert result == {"resource_id": "analysis-test"}
    assert calls == 3
    assert delays == [0.25, 0.5]


def test_submit_does_not_retry_contract_error(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = 0

    def urlopen(*_args: Any, **_kwargs: Any) -> FakeResponse:
        nonlocal calls
        calls += 1
        raise urllib.error.HTTPError(
            "https://cidi.example",
            422,
            "invalid contract",
            {},
            BytesIO(b'{"detail":"invalid contract"}'),
        )

    monkeypatch.setattr(client.urllib.request, "urlopen", urlopen)

    with pytest.raises(RuntimeError, match=r"\(422\)"):
        client.submit(
            api_base_url="https://cidi.example",
            token="test-token",
            route="/api/v1/submissions/project-insights",
            idempotency_key="analysis-test",
            payload={"analysis_id": "analysis-test"},
        )

    assert calls == 1

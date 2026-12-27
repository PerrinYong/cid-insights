from __future__ import annotations

import gzip
import json
import urllib.error
import urllib.request
from io import BytesIO
from typing import Any

import pytest
from cid_insights_api import client
from cid_insights_api.client import _request_timeout_seconds
from cid_insights_api.contracts import (
    ServingDocumentSubmission,
    WebReleaseDocumentBatchSubmission,
)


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


def test_submit_gzip_compresses_large_contracts(monkeypatch: pytest.MonkeyPatch) -> None:
    opened_requests: list[urllib.request.Request] = []

    def urlopen(request: urllib.request.Request, **_kwargs: Any) -> FakeResponse:
        opened_requests.append(request)
        return FakeResponse({"resource_id": "analysis-test"})

    monkeypatch.setattr(client.urllib.request, "urlopen", urlopen)
    payload = {"content": "可压缩内容" * 1000}

    client.submit(
        api_base_url="https://cidi.example",
        token="test-token",
        route="/api/v1/submissions/project-insights",
        idempotency_key="analysis-test",
        payload=payload,
    )

    request = opened_requests[0]
    assert request.headers["Content-encoding"] == "gzip"
    assert json.loads(gzip.decompress(request.data or b"")) == payload

    monkeypatch.setenv("CID_ANALYTICS_GZIP_ARCHIVE", "1")
    client.submit(
        api_base_url="https://cidi.example",
        token="test-token",
        route="/api/v1/submissions/analytics",
        idempotency_key="analytics-test",
        payload=payload,
    )
    archive = opened_requests[1]
    assert archive.headers["Content-type"] == "application/gzip"
    assert archive.headers["Content-encoding"] == "identity"
    assert json.loads(gzip.decompress(archive.data or b"")) == payload


def test_web_release_batch_idempotency_key_is_content_addressed() -> None:
    first = WebReleaseDocumentBatchSubmission(
        release_id="web-release-data-test",
        documents=[ServingDocumentSubmission(path="overview.json", content='{"value":1}')],
    )
    second = WebReleaseDocumentBatchSubmission(
        release_id="web-release-data-test",
        documents=[ServingDocumentSubmission(path="overview.json", content='{"value":2}')],
    )

    first_key = client._web_release_batch_idempotency_key(first)

    assert first_key == client._web_release_batch_idempotency_key(first)
    assert first_key != client._web_release_batch_idempotency_key(second)
    assert len(first_key) <= 160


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


def test_origin_pinning_preserves_https_url_and_uses_selected_ip(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    opened: list[tuple[str, int]] = []

    class FakeOpener:
        def open(self, request: urllib.request.Request, *, timeout: int) -> FakeResponse:
            opened.append((request.full_url, timeout))
            return FakeResponse({"ok": True})

    handlers: list[object] = []

    def build_opener(*selected_handlers: object) -> FakeOpener:
        handlers.extend(selected_handlers)
        return FakeOpener()

    monkeypatch.setenv("CID_API_CONNECT_IP", "203.0.113.8")
    monkeypatch.setattr(client.urllib.request, "build_opener", build_opener)
    request = urllib.request.Request("https://cidi.pystone.net/healthz")

    response = client._open_request(request, timeout=12)

    assert isinstance(response, FakeResponse)
    assert opened == [("https://cidi.pystone.net/healthz", 12)]
    assert isinstance(handlers[0], urllib.request.ProxyHandler)
    assert handlers[0].proxies == {}
    assert handlers[1]._connect_ip == "203.0.113.8"


def test_origin_pinning_rejects_non_ip_values(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CID_API_CONNECT_IP", "not-an-ip")
    request = urllib.request.Request("https://cidi.pystone.net/healthz")

    with pytest.raises(ValueError):
        client._open_request(request, timeout=12)

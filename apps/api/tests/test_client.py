from __future__ import annotations

import pytest
from cid_insights_api.client import _request_timeout_seconds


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

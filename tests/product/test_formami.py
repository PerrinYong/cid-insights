import importlib.util
from pathlib import Path
from unittest.mock import Mock

import pytest

spec = importlib.util.spec_from_file_location(
    "formami", Path(__file__).resolve().parents[2] / "scripts/formami.py"
)
formami = importlib.util.module_from_spec(spec)
spec.loader.exec_module(formami)
site = {
    "id": formami.WEBSITES["staging"],
    "name": "cid-insights-staging",
    "domain": formami.DOMAIN,
}


def test_verify_scope_before_reporting():
    api = Mock()
    api.rows.return_value = [site]
    api.request.return_value = site
    assert formami.website(api) == site["id"]
    api.request.assert_called_once_with("/websites/" + site["id"])
    api.reset_mock()
    api.rows.return_value = [dict(site, name="different")]
    with pytest.raises(SystemExit):
        formami.website(api)
    api.request.assert_not_called()
    api.rows.return_value = []
    with pytest.raises(SystemExit):
        formami.website(api)
    api.request.assert_not_called()
    api.rows.return_value = [site]
    with pytest.raises(SystemExit):
        formami.website(api, "production")
    api.request.assert_not_called()
    prod = dict(site, id=formami.WEBSITES["production"], name="cid-insights-production")
    api.rows.return_value = [prod]
    with pytest.raises(SystemExit):
        formami.website(api, "production")
    api.request.return_value = prod
    assert formami.website(api, "production") == prod["id"]


def test_refuse_incomplete_pages(monkeypatch):
    monkeypatch.setenv("FORMAMI_API_TOKEN", "formami_test")
    api = formami.Agent()
    api.request = Mock(return_value={"page": 1, "data": [], "isCapped": True})
    with pytest.raises(SystemExit):
        list(api.rows("/websites"))
    assert formami.NoRedirect().redirect_request(None) is None


def test_scoped_file_never_falls_back_to_another_account(tmp_path, monkeypatch):
    monkeypatch.setenv("FORMAMI_API_TOKEN", "formami_unrelated")
    private = tmp_path / "test.env"
    with pytest.raises(SystemExit):
        formami.Agent(private)
    entry = "FORMAMI_API_TOKEN=formami_fixture\n"
    private.write_text(entry, encoding="utf-8-sig")
    assert formami.Agent(private).token == "formami_fixture"
    private.write_text(entry * 2, encoding="utf-8")
    with pytest.raises(SystemExit):
        formami.Agent(private)


def test_reading_deduplicates_and_excludes_passive_visits():
    def row(page, seq, active, session):
        data = dict(
            page_id=page,
            page_key="en:project",
            product="cid-insights",
            environment="staging",
            synthetic="true",
            product_version="ace64c8",
            entry_channel="organic",
            snapshot_seq=seq,
            active_ms=active,
        )
        return {
            "sessionId": session,
            "createdAt": "2026-12-27T00:00:00Z",
            "propertyKeys": list(data),
            "propertyValues": list(data.values()),
        }

    result = formami.reading(
        [
            row("one", 2, 10000, "a"),
            row("one", 1, 0, "a"),
            row("two", 1, 10001, "a"),
            row("three", 1, 0, "b"),
        ]
    )
    assert result["activationProxy"] == 0.5
    assert result["qualifiedPagesByFeature"] == {"project": 2}
    assert result["pagesByVersion"] == {"ace64c8": 3}
    assert formami.reading([])["activationProxy"] is None
    result = formami.reading(
        [
            row("one", 1, 10000, "a"),
            dict(row("next", 1, 10000, "a"), createdAt="2026-12-28T00:00:00Z"),
        ]
    )
    assert result["readingCohorts"][0]["observedReturns"] == {"D1": 1}

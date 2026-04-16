"""Tests for src/extract/opendata.py — fetch() and get_station_names()"""

from unittest.mock import MagicMock

import src.extract.opendata as opendata_mod


def _mock_response(json_data: dict, status_code: int = 200) -> MagicMock:
    resp = MagicMock()
    resp.json.return_value = json_data
    resp.status_code = status_code
    resp.raise_for_status.return_value = None
    return resp


# ---------------------------------------------------------------------------
# fetch()
# ---------------------------------------------------------------------------


def test_fetch_builds_url_with_base_and_endpoint(monkeypatch):
    captured = {}
    mock_requests = MagicMock()
    mock_requests.get.return_value = _mock_response({"data": {}})

    def capturing_get(url, **kwargs):
        captured["url"] = url
        return _mock_response({"data": {}})

    monkeypatch.setattr(opendata_mod, "requests", MagicMock(get=capturing_get))

    opendata_mod.fetch("station_status.json")

    assert captured["url"].endswith("/station_status.json")
    assert captured["url"].startswith("https://")


def test_fetch_calls_raise_for_status(monkeypatch):
    resp = _mock_response({"data": {}})
    mock_requests = MagicMock()
    mock_requests.get.return_value = resp
    monkeypatch.setattr(opendata_mod, "requests", mock_requests)

    opendata_mod.fetch("station_status.json")

    resp.raise_for_status.assert_called_once()


def test_fetch_returns_response_json(monkeypatch):
    expected = {"data": {"stations": [{"name": "Invalides"}]}}
    mock_requests = MagicMock()
    mock_requests.get.return_value = _mock_response(expected)
    monkeypatch.setattr(opendata_mod, "requests", mock_requests)

    result = opendata_mod.fetch("station_information.json")

    assert result == expected


# ---------------------------------------------------------------------------
# get_station_names()
# ---------------------------------------------------------------------------


def test_get_station_names_extracts_names_from_stations(monkeypatch):
    payload = {
        "data": {
            "stations": [
                {"name": "Invalides", "station_id": "1"},
                {"name": "Nation", "station_id": "2"},
            ]
        }
    }
    mock_requests = MagicMock()
    mock_requests.get.return_value = _mock_response(payload)
    monkeypatch.setattr(opendata_mod, "requests", mock_requests)

    names = opendata_mod.get_station_names()

    assert names == ["Invalides", "Nation"]


def test_get_station_names_returns_empty_list_when_no_stations(monkeypatch):
    payload = {"data": {"stations": []}}
    mock_requests = MagicMock()
    mock_requests.get.return_value = _mock_response(payload)
    monkeypatch.setattr(opendata_mod, "requests", mock_requests)

    names = opendata_mod.get_station_names()

    assert names == []


def test_get_station_names_fetches_station_information_endpoint(monkeypatch):
    captured = {}

    def capturing_get(url, **kwargs):
        captured["url"] = url
        return _mock_response({"data": {"stations": []}})

    monkeypatch.setattr(opendata_mod, "requests", MagicMock(get=capturing_get))

    opendata_mod.get_station_names()

    assert "station_information.json" in captured["url"]

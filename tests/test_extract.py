from src.extract.opendata import ENDPOINTS, fetch


def test_endpoints_defined():
    assert "station_information" in ENDPOINTS
    assert "station_status" in ENDPOINTS


def test_fetch_builds_url(monkeypatch):
    captured = {}

    def mock_get(url, **kwargs):
        captured["url"] = url

        class MockResponse:
            def raise_for_status(self):
                pass

            def json(self):
                return {"data": {"stations": []}}

        return MockResponse()

    monkeypatch.setattr("src.extract.opendata.requests.get", mock_get)
    result = fetch("station_information.json")
    assert "station_information.json" in captured["url"]
    assert "data" in result

import os

# Set required env vars before importing the module
os.environ.setdefault("RAW_BUCKET_NAME", "test-bucket")
os.environ.setdefault("GCP_PROJECT", "test-project")

from src.extract.main import ENDPOINTS, fetch_api


def test_endpoints_defined():
    assert "station_information" in ENDPOINTS
    assert "station_status" in ENDPOINTS


def test_fetch_api_builds_url(monkeypatch):
    captured = {}

    def mock_get(url, **kwargs):
        captured["url"] = url

        class MockResponse:
            def raise_for_status(self):
                pass

            def json(self):
                return {"data": {"stations": []}}

        return MockResponse()

    monkeypatch.setattr("src.extract.main.requests.get", mock_get)
    result = fetch_api("station_information.json")
    assert "station_information.json" in captured["url"]
    assert "data" in result

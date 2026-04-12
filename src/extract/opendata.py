import os

import requests

API_BASE_URL = os.environ.get(
    "VELIB_API_BASE_URL",
    "https://velib-metropole-opendata.smovengo.cloud/opendata/Velib_Metropole",
)

ENDPOINTS = {
    "station_information": "station_information.json",
    "station_status": "station_status.json",
}


def fetch(endpoint: str) -> dict:
    url = f"{API_BASE_URL}/{endpoint}"
    response = requests.get(url, timeout=30)
    response.raise_for_status()
    return response.json()


def get_station_names() -> list[str]:
    data = fetch("station_information.json")
    return [s["name"] for s in data.get("data", {}).get("stations", [])]

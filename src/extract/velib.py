import os

from curl_cffi import requests

VELIB_API_URL = os.environ.get("VELIB_API_URL", "https://www.velib-metropole.fr/api")
VELIB_BASIC_USER = os.environ.get("VELIB_BASIC_USER", "")
VELIB_BASIC_PASSWORD = os.environ.get("VELIB_BASIC_PASSWORD", "")
VELIB_EMAIL = os.environ.get("VELIB_EMAIL", "")
VELIB_PASSWORD = os.environ.get("VELIB_PASSWORD", "")

IMPERSONATE = "safari_ios"

HEADERS = {
    "accept": "*/*",
    "content-type": "application/json",
    "user-agent": "Velib/1848 CFNetwork/3860.400.51 Darwin/25.3.0",
}


def is_configured() -> bool:
    return all(
        [
            VELIB_EMAIL,
            VELIB_PASSWORD,
            VELIB_BASIC_USER,
            VELIB_BASIC_PASSWORD,
        ]
    )


def login() -> str:
    """Login and return a JWT token."""
    url = f"{VELIB_API_URL}/secured/login_check_client"
    response = requests.post(
        url,
        json={"_username": VELIB_EMAIL, "_password": VELIB_PASSWORD},
        auth=(VELIB_BASIC_USER, VELIB_BASIC_PASSWORD),
        headers=HEADERS,
        impersonate=IMPERSONATE,
        timeout=30,
    )
    response.raise_for_status()
    return response.json()["token"]


def fetch_station_details(token: str, station_name: str) -> dict:
    """Fetch station details by name."""
    url = f"{VELIB_API_URL}/secured/searchStation"
    response = requests.post(
        url,
        json={"disponibility": "yes", "stationName": station_name},
        auth=(VELIB_BASIC_USER, VELIB_BASIC_PASSWORD),
        headers={**HEADERS, "Authorization": f"Bearer {token}"},
        impersonate=IMPERSONATE,
        timeout=30,
    )
    response.raise_for_status()
    return response.json()


def fetch_all_station_details(token: str) -> list[dict]:
    """Fetch details for every station in one call (empty stationName = all)."""
    url = f"{VELIB_API_URL}/secured/searchStation"
    response = requests.post(
        url,
        json={"disponibility": "yes", "stationName": ""},
        auth=(VELIB_BASIC_USER, VELIB_BASIC_PASSWORD),
        headers={**HEADERS, "Authorization": f"Bearer {token}"},
        impersonate=IMPERSONATE,
        timeout=60,
    )
    response.raise_for_status()
    return response.json()

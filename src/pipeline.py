import os
from datetime import UTC, datetime

from google.cloud import bigquery, storage

from src.extract import opendata, velib
from src.load import bigquery as bq_load
from src.load import gcs

RAW_BUCKET_NAME = os.environ["RAW_BUCKET_NAME"]
GCP_PROJECT = os.environ["GCP_PROJECT"]
BQ_DATASET_RAW = os.environ.get("BQ_DATASET_RAW", "raw_velib")

Upload = tuple[str, str]  # (table_name, gcs_uri)


def extract_opendata(gcs_client: storage.Client, now: datetime) -> list[Upload]:
    """Fetch opendata endpoints and upload raw payloads to GCS."""
    uploads: list[Upload] = []
    for table_name, endpoint in opendata.ENDPOINTS.items():
        print(f"Fetching {table_name}...")
        data = opendata.fetch(endpoint)
        uri = gcs.upload(gcs_client, RAW_BUCKET_NAME, data, table_name, now)
        print(f"Uploaded to {uri}")
        uploads.append((table_name, uri))
    return uploads


def extract_station_details(gcs_client: storage.Client, now: datetime) -> list[Upload]:
    """Fetch detailed station data from the Velib mobile API and upload to GCS."""
    if not velib.is_configured():
        print("Velib API credentials not set, skipping station details")
        return []

    print("Logging in to Velib API...")
    token = velib.login()
    print("Login successful")

    print("Fetching all station details in bulk...")
    bulk = velib.fetch_all_station_details(token)
    print(f"Fetched {len(bulk)} stations")

    uri = gcs.upload(gcs_client, RAW_BUCKET_NAME, bulk, "station_details", now)
    print(f"Uploaded to {uri}")
    return [("station_details", uri)]


def extract_to_gcs(gcs_client: storage.Client, now: datetime) -> list[Upload]:
    """Phase 1: fetch all sources and land raw payloads on GCS."""
    return [
        *extract_opendata(gcs_client, now),
        *extract_station_details(gcs_client, now),
    ]


def load_to_bq(bq_client: bigquery.Client, uploads: list[Upload]) -> None:
    """Phase 2: trigger a BigQuery load job per GCS file."""
    for table_name, uri in uploads:
        bq_load.load(bq_client, GCP_PROJECT, BQ_DATASET_RAW, table_name, uri)


def main() -> None:
    now = datetime.now(UTC)
    gcs_client = storage.Client(project=GCP_PROJECT)
    bq_client = bigquery.Client(project=GCP_PROJECT)

    uploads = extract_to_gcs(gcs_client, now)
    load_to_bq(bq_client, uploads)

    print("Pipeline complete")


if __name__ == "__main__":
    main()

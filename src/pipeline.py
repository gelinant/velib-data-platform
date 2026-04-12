import json
import os
from datetime import UTC, datetime

import requests
from google.cloud import bigquery, storage

from src.extract import opendata, velib
from src.load import bigquery as bq_load
from src.load import gcs

RAW_BUCKET_NAME = os.environ["RAW_BUCKET_NAME"]
GCP_PROJECT = os.environ["GCP_PROJECT"]
BQ_DATASET_RAW = os.environ.get("BQ_DATASET_RAW", "raw_velib")


def extract_opendata(
    gcs_client: storage.Client,
    bq_client: bigquery.Client,
    now: datetime,
) -> None:
    """Extract data from the opendata API."""
    for table_name, endpoint in opendata.ENDPOINTS.items():
        print(f"Fetching {table_name}...")
        data = opendata.fetch(endpoint)

        gcs_path = gcs.upload(gcs_client, RAW_BUCKET_NAME, data, table_name, now)
        print(f"Uploaded to {gcs_path}")

        rows = [
            {
                "data": json.dumps(record),
                "ingested_at": now.isoformat(),
            }
            for record in data.get("data", {}).get("stations", [])
        ]
        bq_load.load(bq_client, GCP_PROJECT, BQ_DATASET_RAW, table_name, rows)


def extract_station_details(
    gcs_client: storage.Client,
    bq_client: bigquery.Client,
    now: datetime,
) -> None:
    """Extract detailed station data from the Velib mobile API."""
    if not velib.is_configured():
        print("Velib API credentials not set, skipping station details")
        return

    print("Logging in to Velib API...")
    token = velib.login()
    print("Login successful")

    station_names = opendata.get_station_names()
    print(f"Fetching details for {len(station_names)} stations...")

    all_results = []
    errors_count = 0

    for i, name in enumerate(station_names):
        try:
            result = velib.fetch_station_details(token, name)
            all_results.append(
                {
                    "station_name": name,
                    "data": json.dumps(result),
                    "ingested_at": now.isoformat(),
                }
            )
        except requests.RequestException as e:
            errors_count += 1
            print(f"  Error fetching {name}: {e}")

        if (i + 1) % 100 == 0:
            print(f"  Progress: {i + 1}/{len(station_names)}")

    print(f"Fetched {len(all_results)} stations ({errors_count} errors)")

    gcs_path = gcs.upload(
        gcs_client, RAW_BUCKET_NAME, all_results, "station_details", now
    )
    print(f"Uploaded to {gcs_path}")

    bq_load.load(bq_client, GCP_PROJECT, BQ_DATASET_RAW, "station_details", all_results)


def main() -> None:
    now = datetime.now(UTC)
    gcs_client = storage.Client(project=GCP_PROJECT)
    bq_client = bigquery.Client(project=GCP_PROJECT)

    extract_opendata(gcs_client, bq_client, now)
    extract_station_details(gcs_client, bq_client, now)

    print("Pipeline complete")


if __name__ == "__main__":
    main()

import json
import os
from datetime import UTC, datetime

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

    print("Fetching all station details in bulk...")
    bulk = velib.fetch_all_station_details(token)
    print(f"Fetched {len(bulk)} stations")

    rows = [
        {
            "station_name": item.get("station", {}).get("name"),
            "data": json.dumps(item),
            "ingested_at": now.isoformat(),
        }
        for item in bulk
    ]

    gcs_path = gcs.upload(gcs_client, RAW_BUCKET_NAME, rows, "station_details", now)
    print(f"Uploaded to {gcs_path}")

    bq_load.load(bq_client, GCP_PROJECT, BQ_DATASET_RAW, "station_details", rows)


def main() -> None:
    now = datetime.now(UTC)
    gcs_client = storage.Client(project=GCP_PROJECT)
    bq_client = bigquery.Client(project=GCP_PROJECT)

    extract_opendata(gcs_client, bq_client, now)
    extract_station_details(gcs_client, bq_client, now)

    print("Pipeline complete")


if __name__ == "__main__":
    main()

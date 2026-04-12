import json
import os
from datetime import UTC, datetime

import requests
from google.cloud import bigquery, storage

API_BASE_URL = os.environ.get(
    "VELIB_API_BASE_URL",
    "https://velib-metropole-opendata.smovengo.cloud/opendata/Velib_Metropole",
)
RAW_BUCKET_NAME = os.environ["RAW_BUCKET_NAME"]
GCP_PROJECT = os.environ["GCP_PROJECT"]
BQ_DATASET_RAW = os.environ.get("BQ_DATASET_RAW", "raw_velib")

ENDPOINTS = {
    "station_information": "station_information.json",
    "station_status": "station_status.json",
}


def fetch_api(endpoint: str) -> dict:
    url = f"{API_BASE_URL}/{endpoint}"
    response = requests.get(url, timeout=30)
    response.raise_for_status()
    return response.json()


def upload_to_gcs(
    gcs_client: storage.Client,
    data: dict,
    table_name: str,
    now: datetime,
) -> str:
    bucket = gcs_client.bucket(RAW_BUCKET_NAME)
    path = f"{table_name}/{now:%Y/%m/%d}/{now:%H%M%S}.json"
    blob = bucket.blob(path)
    blob.upload_from_string(json.dumps(data), content_type="application/json")
    return f"gs://{RAW_BUCKET_NAME}/{path}"


def load_to_bigquery(
    bq_client: bigquery.Client,
    data: dict,
    table_name: str,
    now: datetime,
) -> None:
    table_id = f"{GCP_PROJECT}.{BQ_DATASET_RAW}.{table_name}"
    rows = [
        {
            "data": json.dumps(record),
            "ingested_at": now.isoformat(),
        }
        for record in data.get("data", {}).get("stations", [])
    ]
    if not rows:
        print(f"No records found for {table_name}, skipping BigQuery load")
        return

    errors = bq_client.insert_rows_json(
        table_id,
        rows,
        row_ids=[None] * len(rows),
    )
    if errors:
        raise RuntimeError(f"BigQuery insert errors for {table_name}: {errors}")

    print(f"Loaded {len(rows)} rows into {table_id}")


def main() -> None:
    now = datetime.now(UTC)
    gcs_client = storage.Client(project=GCP_PROJECT)
    bq_client = bigquery.Client(project=GCP_PROJECT)

    for table_name, endpoint in ENDPOINTS.items():
        print(f"Fetching {table_name}...")
        data = fetch_api(endpoint)

        gcs_path = upload_to_gcs(gcs_client, data, table_name, now)
        print(f"Uploaded to {gcs_path}")

        load_to_bigquery(bq_client, data, table_name, now)

    print("Extraction complete")


if __name__ == "__main__":
    main()

import os
from datetime import UTC, datetime

from src.extract import opendata, velib
from src.load import bigquery as bq_load
from src.load import clickhouse as ch_load
from src.load import gcs

DATA_BACKEND = os.environ.get("DATA_BACKEND", "gcp")  # "gcp" | "clickhouse"
RAW_BUCKET_NAME = os.environ.get("RAW_BUCKET_NAME", "")
GCP_PROJECT = os.environ.get("GCP_PROJECT", "")
BQ_DATASET_RAW = os.environ.get("BQ_DATASET_RAW", "raw_velib")

# table_name -> (raw envelope data, destination handle)
Raw = tuple[str, dict | list]


def extract_opendata(now: datetime) -> list[Raw]:
    """Fetch public opendata endpoints and return raw payloads."""
    raws: list[Raw] = []
    for table_name, endpoint in opendata.ENDPOINTS.items():
        print(f"Fetching {table_name}...")
        data = opendata.fetch(endpoint)
        raws.append((table_name, data))
        print(f"Fetched {table_name} ({len(str(data))} bytes)")
    return raws


def extract_station_details(now: datetime) -> list[Raw]:
    """Fetch detailed station data from the Velib mobile API."""
    if not velib.is_configured():
        print("Velib API credentials not set, skipping station details")
        return []

    print("Logging in to Velib API...")
    token = velib.login()
    print("Login successful")

    print("Fetching all station details in bulk...")
    bulk = velib.fetch_all_station_details(token)
    print(f"Fetched {len(bulk)} stations")
    return [("station_details", bulk)]


def extract_raw(now: datetime) -> list[Raw]:
    """Phase 1: fetch all sources."""
    return [*extract_opendata(now), *extract_station_details(now)]


def load_clickhouse(raws: list[Raw], now: datetime) -> None:
    """Phase 2 (self-host): land each envelope into ClickHouse raw_velib.*."""
    for table_name, data in raws:
        table = ch_load.load(table_name, data, now)
        print(f"Loaded into {table}")


def load_gcp(raws: list[Raw], now: datetime) -> None:
    """Phase 2 (GCP): upload to GCS then trigger a BigQuery load per file."""
    from google.cloud import bigquery, storage

    gcs_client = storage.Client(project=GCP_PROJECT)
    bq_client = bigquery.Client(project=GCP_PROJECT)

    for table_name, data in raws:
        uri = gcs.upload(gcs_client, RAW_BUCKET_NAME, data, table_name, now)
        print(f"Uploaded to {uri}")
        bq_load.load(bq_client, GCP_PROJECT, BQ_DATASET_RAW, table_name, uri)


def main() -> None:
    now = datetime.now(UTC)

    if DATA_BACKEND == "clickhouse":
        load_clickhouse(extract_raw(now), now)
    else:
        load_gcp(extract_raw(now), now)

    print(f"Pipeline complete (backend={DATA_BACKEND})")


if __name__ == "__main__":
    main()
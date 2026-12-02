"""Velib ELT pipeline entry point (self-hosted: S3 + ClickHouse).

Extracts Velib Metropole opendata feeds plus the optional authenticated
mobile API, lands raw JSONL envelopes on S3 (bucket RAW), then reads each
object back and inserts it into the ClickHouse raw landing tables. The dbt
transformation layer (staging to analytics) runs separately.

Usage:
    python -m src.pipeline               # full run: extract -> upload -> load
    python -m src.pipeline extract       # fetch + upload to S3, write manifest
    python -m src.pipeline load          # load manifest objects into ClickHouse

The two-stage mode is used by Airflow (dags/velib_dag.py): the manifest is a
JSON file (env MANIFEST_PATH) listing every uploaded object so the load step
can run as its own task without re-fetching the upstream APIs.
"""

import argparse
import json
import os
from datetime import UTC, datetime

from src.extract import opendata, velib
from src.load import clickhouse as ch_load
from src.load import s3

S3_BUCKET_RAW = os.environ.get("S3_BUCKET_RAW", "RAW")
MANIFEST_PATH = os.environ.get("MANIFEST_PATH", "manifest.json")

# A raw payload as fetched from a source: (logical table name, parsed JSON).
Raw = tuple[str, dict | list]
# An uploaded object: (logical table name, S3 object URI).
Upload = tuple[str, str]


def extract_opendata(now: datetime) -> list[Raw]:
    """Fetch the public opendata endpoints and return raw payloads."""
    raws: list[Raw] = []
    for table_name, endpoint in opendata.ENDPOINTS.items():
        print(f"Fetching {table_name}...")
        data = opendata.fetch(endpoint)
        raws.append((table_name, data))
        print(f"Fetched {table_name} ({len(str(data))} bytes)")
    return raws


def extract_station_details(now: datetime) -> list[Raw]:
    """Fetch detailed station data from the Velib mobile API (optional)."""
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


def upload_raws(raws: list[Raw], now: datetime) -> list[Upload]:
    """Phase 2: land each envelope on S3 (bucket RAW) and return object URIs."""
    client = s3.client()
    uploads: list[Upload] = []
    for table_name, data in raws:
        uri = s3.upload(client, S3_BUCKET_RAW, data, table_name, now)
        print(f"Uploaded to {uri}")
        uploads.append((table_name, uri))
    return uploads


def load_uploads(uploads: list[Upload], now: datetime) -> None:
    """Phase 3: read each raw object from S3 and insert it into ClickHouse."""
    s3_client = s3.client()
    ch_client = ch_load.connect()
    for table_name, uri in uploads:
        payload_json = s3.download(s3_client, uri)
        table = ch_load.load(ch_client, payload_json, table_name, now)
        print(f"Loaded into {table}")


def _write_manifest(uploads: list[Upload], now: datetime) -> None:
    manifest = [
        {"table_name": table_name, "s3_key": uri, "ingested_at": now.isoformat()}
        for table_name, uri in uploads
    ]
    with open(MANIFEST_PATH, "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, indent=2)
    print(f"Manifest written to {MANIFEST_PATH}")


def _read_manifest() -> list[Upload]:
    with open(MANIFEST_PATH, encoding="utf-8") as fh:
        manifest = json.load(fh)
    return [(entry["table_name"], entry["s3_key"]) for entry in manifest]


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Velib ELT pipeline (S3 + ClickHouse)."
    )
    parser.add_argument(
        "stage",
        nargs="?",
        choices=["extract", "load"],
        default=None,
        help="Run a single stage; default runs the full extract -> load flow.",
    )
    args = parser.parse_args()

    now = datetime.now(UTC)

    if args.stage == "extract":
        _write_manifest(upload_raws(extract_raw(now), now), now)
    elif args.stage == "load":
        load_uploads(_read_manifest(), now)
    else:
        load_uploads(upload_raws(extract_raw(now), now), now)

    print("Pipeline complete (backend=s3+clickhouse)")


if __name__ == "__main__":
    main()

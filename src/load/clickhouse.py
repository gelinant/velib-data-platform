"""ClickHouse loader for the self-hosted data platform.

Writes raw payload envelopes into append-only `raw_velib.*` tables —
one table per source, mirroring the BigQuery/GCS design so the dbt layer
above sees the same shape:

    table_name String, ingested_at DateTime64(6,'UTC'),
    record_count UInt64, size_bytes UInt64, payload String

Uses the ClickHouse HTTP interface (port 8123) via `requests`, so no extra
client library is needed. Rows are inlined as JSON objects, one per line
(JSONEachRow). `payload` is stored as a JSON string; the dbt staging layer
parses it with ClickHouse `JSONExtract*` functions.
"""

import json
from datetime import datetime

import requests

CH_BASE = "http://localhost:8123/"
RAW_DB = "raw_velib"

_RAW_TABLE_DDL = f"""
CREATE TABLE IF NOT EXISTS {RAW_DB}.{{table}} (
    table_name String,
    ingested_at DateTime64(6, 'UTC'),
    record_count UInt64,
    size_bytes UInt64,
    payload String
)
ENGINE = MergeTree
PARTITION BY toDate(ingested_at)
ORDER BY (table_name, ingested_at)
"""


def _post(query: str, data: str = "") -> None:
    resp = requests.post(
        CH_BASE,
        data=data.encode(),
        params={"query": query},
    )
    if resp.status_code != 200:
        raise RuntimeError(f"ClickHouse {resp.status_code}: {resp.text}")


def ensure_database() -> None:
    _post(f"CREATE DATABASE IF NOT EXISTS {RAW_DB}")


def ensure_raw_table(table_name: str) -> None:
    ensure_database()
    _post(_RAW_TABLE_DDL.format(table=table_name))


def load(
    table_name: str,
    data: dict | list,
    ingested_at: datetime,
) -> str:
    """Ingest one raw payload envelope into ClickHouse. Returns the table path."""
    payload_json = json.dumps(data, separators=(",", ":"))
    record = {
        "table_name": table_name,
        "ingested_at": ingested_at.strftime("%Y-%m-%d %H:%M:%S.%f"),
        "record_count": len(data) if isinstance(data, list) else 1,
        "size_bytes": len(payload_json.encode()),
        "payload": payload_json,
    }
    ensure_raw_table(table_name)
    line = json.dumps(record, separators=(",", ":"))
    _post(
        f"INSERT INTO {RAW_DB}.{table_name} FORMAT JSONEachRow",
        line + "\n",
    )
    return f"clickhouse://{RAW_DB}.{table_name}"
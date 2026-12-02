"""ClickHouse raw loader for the self-hosted data platform.

Reads the raw JSONL envelope produced by ``src.load.s3`` and inserts one row
per envelope into the append-only
ClickHouse raw landing table for that source.

Raw table naming: the dbt sources are ``raw_velib.<station_information |
station_status | station_details>``, so the raw tables live in the
``raw_velib`` database (env ``VELIB_CH_DB``) and keep exactly the source
table names. Each row carries the envelope columns:

    table_name String, ingested_at DateTime64(3, 'UTC'),
    record_count UInt32, size_bytes UInt32, payload String

DDL for these tables is mounted into the ClickHouse container at
``/docker-entrypoint-initdb.d`` (see ``deploy/clickhouse/init/01_raw.sql``).
The ``payload`` column stores the serialized JSON; the dbt staging layer
parses it with ClickHouse ``JSONExtract*`` functions.
"""

import json
import os
from datetime import datetime

import clickhouse_connect

RAW_COLUMNS = [
    "table_name",
    "ingested_at",
    "record_count",
    "size_bytes",
    "payload",
]


def default_db() -> str:
    """Database holding the raw landing tables (matches the dbt sources)."""
    return os.environ.get("VELIB_CH_DB", "raw_velib")


def connect():
    """Build a clickhouse-connect client from VELIB_CH_* env vars."""
    return clickhouse_connect.get_client(
        host=os.environ.get("VELIB_CH_HOST", "localhost"),
        port=int(os.environ.get("VELIB_CH_PORT", "8123")),
        username=os.environ.get("VELIB_CH_USER", "default"),
        password=os.environ.get("VELIB_CH_PASSWORD", ""),
    )


def load(
    client,
    payload_json_str: str,
    table_name: str,
    ingested_at: datetime,
    db: str | None = None,
) -> str:
    """Insert one raw envelope row into ``<db>.<table_name>``.

    ``payload_json_str`` is the serialized JSONL envelope read from the raw S3
    object. The envelope already carries ``record_count`` / ``size_bytes``
    computed at upload time and holds the real source JSON under its
    ``payload`` key; only that inner ``payload`` is stored so the dbt staging
    layer can parse it. Returns the ``clickhouse://`` table path written to.
    """
    database = db or default_db()

    envelope = json.loads(payload_json_str)
    payload = envelope["payload"]
    payload_json = json.dumps(payload, separators=(",", ":"))

    row = [
        envelope.get("table_name", table_name),
        ingested_at,
        envelope.get(
            "record_count", len(payload) if isinstance(payload, list) else 1
        ),
        envelope.get("size_bytes", len(payload_json.encode("utf-8"))),
        payload_json,
    ]

    table = f"{database}.{table_name}"
    client.insert(table, [row], column_names=RAW_COLUMNS)
    return f"clickhouse://{table}"

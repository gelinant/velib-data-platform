"""Tests for src/load/s3.py — upload()"""

import json
from datetime import datetime
from unittest.mock import MagicMock

from src.load.s3 import upload

NOW = datetime(2025, 6, 15, 14, 30, 5)


def _make_s3_client() -> MagicMock:
    """Return a mock boto3 S3 client whose put_object can be inspected."""
    client = MagicMock()
    return client


# ---------------------------------------------------------------------------
# Path construction
# ---------------------------------------------------------------------------


def test_upload_puts_object_with_table_name_and_timestamp_path():
    client = _make_s3_client()
    upload(client, "RAW", [{"id": 1}], "station_status", NOW)
    args, kwargs = client.put_object.call_args
    assert kwargs["Bucket"] == "RAW"
    assert kwargs["Key"] == "station_status/2025/06/15/143005.jsonl"


# ---------------------------------------------------------------------------
# Content-type
# ---------------------------------------------------------------------------


def test_upload_uses_ndjson_content_type():
    client = _make_s3_client()
    upload(client, "RAW", [{"id": 1}], "station_status", NOW)
    _, kwargs = client.put_object.call_args
    assert kwargs["ContentType"] == "application/x-ndjson"


# ---------------------------------------------------------------------------
# JSONL content — single line
# ---------------------------------------------------------------------------


def test_upload_produces_single_line_jsonl():
    client = _make_s3_client()
    upload(client, "RAW", [{"id": 1}], "station_status", NOW)
    _, kwargs = client.put_object.call_args
    line = kwargs["Body"].decode()
    assert "\n" not in line


def test_upload_jsonl_contains_expected_fields():
    data = [{"id": 1}, {"id": 2}]
    client = _make_s3_client()
    upload(client, "RAW", data, "station_status", NOW)
    _, kwargs = client.put_object.call_args
    record = json.loads(kwargs["Body"].decode())
    assert record["table_name"] == "station_status"
    assert record["ingested_at"] == NOW.isoformat()
    assert record["record_count"] == 2
    assert record["payload"] == data


# ---------------------------------------------------------------------------
# record_count — list vs dict
# ---------------------------------------------------------------------------


def test_upload_record_count_is_len_when_data_is_list():
    data = [{"id": i} for i in range(5)]
    client = _make_s3_client()
    upload(client, "RAW", data, "t", NOW)
    _, kwargs = client.put_object.call_args
    record = json.loads(kwargs["Body"].decode())
    assert record["record_count"] == 5


def test_upload_record_count_is_one_when_data_is_dict():
    data = {"key": "value"}
    client = _make_s3_client()
    upload(client, "RAW", data, "t", NOW)
    _, kwargs = client.put_object.call_args
    record = json.loads(kwargs["Body"].decode())
    assert record["record_count"] == 1


# ---------------------------------------------------------------------------
# size_bytes
# ---------------------------------------------------------------------------


def test_upload_size_bytes_matches_encoded_payload():
    data = [{"id": 1}]
    client = _make_s3_client()
    upload(client, "RAW", data, "t", NOW)
    _, kwargs = client.put_object.call_args
    record = json.loads(kwargs["Body"].decode())
    expected = len(json.dumps(data, separators=(",", ":")).encode())
    assert record["size_bytes"] == expected


# ---------------------------------------------------------------------------
# Return value
# ---------------------------------------------------------------------------


def test_upload_returns_s3_uri():
    client = _make_s3_client()
    uri = upload(client, "RAW", [{"id": 1}], "station_status", NOW)
    assert uri == "s3://RAW/station_status/2025/06/15/143005.jsonl"
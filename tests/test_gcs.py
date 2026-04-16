"""Tests for src/load/gcs.py — upload()"""

import json
from datetime import datetime
from unittest.mock import MagicMock

from src.load.gcs import upload

NOW = datetime(2025, 6, 15, 14, 30, 5)


def _make_gcs_client() -> MagicMock:
    """Return a mock storage.Client whose blob.upload_from_string can be inspected."""
    blob = MagicMock()
    bucket = MagicMock()
    bucket.blob.return_value = blob
    client = MagicMock()
    client.bucket.return_value = bucket
    return client


# ---------------------------------------------------------------------------
# Path construction
# ---------------------------------------------------------------------------


def test_upload_blob_path_uses_table_name_and_timestamp():
    client = _make_gcs_client()
    upload(client, "my-bucket", [{"id": 1}], "station_status", NOW)
    client.bucket.assert_called_once_with("my-bucket")
    client.bucket().blob.assert_called_once_with(
        "station_status/2025/06/15/143005.jsonl"
    )


# ---------------------------------------------------------------------------
# Content-type
# ---------------------------------------------------------------------------


def test_upload_uses_ndjson_content_type():
    client = _make_gcs_client()
    upload(client, "my-bucket", [{"id": 1}], "station_status", NOW)
    _, kwargs = client.bucket().blob().upload_from_string.call_args
    assert kwargs["content_type"] == "application/x-ndjson"


# ---------------------------------------------------------------------------
# JSONL content — single line
# ---------------------------------------------------------------------------


def test_upload_produces_single_line_jsonl():
    client = _make_gcs_client()
    upload(client, "my-bucket", [{"id": 1}], "station_status", NOW)
    args, _ = client.bucket().blob().upload_from_string.call_args
    line = args[0]
    # Must be a single line (no internal newlines)
    assert "\n" not in line


def test_upload_jsonl_contains_expected_fields():
    data = [{"id": 1}, {"id": 2}]
    client = _make_gcs_client()
    upload(client, "my-bucket", data, "station_status", NOW)
    args, _ = client.bucket().blob().upload_from_string.call_args
    record = json.loads(args[0])
    assert record["table_name"] == "station_status"
    assert record["ingested_at"] == NOW.isoformat()
    assert record["record_count"] == 2
    assert record["payload"] == data


# ---------------------------------------------------------------------------
# record_count — list vs dict
# ---------------------------------------------------------------------------


def test_upload_record_count_is_len_when_data_is_list():
    data = [{"id": i} for i in range(5)]
    client = _make_gcs_client()
    upload(client, "my-bucket", data, "t", NOW)
    args, _ = client.bucket().blob().upload_from_string.call_args
    record = json.loads(args[0])
    assert record["record_count"] == 5


def test_upload_record_count_is_one_when_data_is_dict():
    data = {"key": "value"}
    client = _make_gcs_client()
    upload(client, "my-bucket", data, "t", NOW)
    args, _ = client.bucket().blob().upload_from_string.call_args
    record = json.loads(args[0])
    assert record["record_count"] == 1


# ---------------------------------------------------------------------------
# size_bytes
# ---------------------------------------------------------------------------


def test_upload_size_bytes_matches_encoded_payload():
    data = [{"id": 1}]
    client = _make_gcs_client()
    upload(client, "my-bucket", data, "t", NOW)
    args, _ = client.bucket().blob().upload_from_string.call_args
    record = json.loads(args[0])
    expected = len(json.dumps(data, separators=(",", ":")).encode())
    assert record["size_bytes"] == expected


# ---------------------------------------------------------------------------
# Return value
# ---------------------------------------------------------------------------


def test_upload_returns_gs_uri():
    client = _make_gcs_client()
    uri = upload(client, "my-bucket", [{"id": 1}], "station_status", NOW)
    assert uri == "gs://my-bucket/station_status/2025/06/15/143005.jsonl"

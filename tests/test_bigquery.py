"""Tests for src/load/bigquery.py — load()"""

from unittest.mock import MagicMock

from google.cloud import bigquery
from src.load.bigquery import load

GCS_URI = "gs://test-bucket/station_status/2025/06/15/143005.jsonl"


def _make_bq_client() -> MagicMock:
    job = MagicMock()
    client = MagicMock()
    client.load_table_from_uri.return_value = job
    return client


# ---------------------------------------------------------------------------
# table_id construction
# ---------------------------------------------------------------------------


def test_load_calls_load_table_from_uri_with_correct_table_id():
    client = _make_bq_client()
    load(client, "my-project", "raw_velib", "station_status", GCS_URI)
    args, kwargs = client.load_table_from_uri.call_args
    assert args[0] == GCS_URI
    assert args[1] == "my-project.raw_velib.station_status"


# ---------------------------------------------------------------------------
# job_config — source format
# ---------------------------------------------------------------------------


def test_load_job_config_source_format_is_newline_delimited_json():
    client = _make_bq_client()
    load(client, "my-project", "raw_velib", "station_status", GCS_URI)
    _, kwargs = client.load_table_from_uri.call_args
    job_config = kwargs["job_config"]
    assert job_config.source_format == bigquery.SourceFormat.NEWLINE_DELIMITED_JSON


# ---------------------------------------------------------------------------
# job_config — dispositions
# ---------------------------------------------------------------------------


def test_load_job_config_create_disposition_is_create_if_needed():
    client = _make_bq_client()
    load(client, "my-project", "raw_velib", "station_status", GCS_URI)
    _, kwargs = client.load_table_from_uri.call_args
    job_config = kwargs["job_config"]
    assert job_config.create_disposition == bigquery.CreateDisposition.CREATE_IF_NEEDED


def test_load_job_config_write_disposition_is_write_append():
    client = _make_bq_client()
    load(client, "my-project", "raw_velib", "station_status", GCS_URI)
    _, kwargs = client.load_table_from_uri.call_args
    job_config = kwargs["job_config"]
    assert job_config.write_disposition == bigquery.WriteDisposition.WRITE_APPEND


# ---------------------------------------------------------------------------
# job_config — time partitioning
# ---------------------------------------------------------------------------


def test_load_job_config_time_partitioning_day_on_ingested_at():
    client = _make_bq_client()
    load(client, "my-project", "raw_velib", "station_status", GCS_URI)
    _, kwargs = client.load_table_from_uri.call_args
    job_config = kwargs["job_config"]
    tp = job_config.time_partitioning
    assert tp.type_ == bigquery.TimePartitioningType.DAY
    assert tp.field == "ingested_at"


# ---------------------------------------------------------------------------
# job_config — schema presence
# ---------------------------------------------------------------------------


def test_load_job_config_schema_is_set():
    client = _make_bq_client()
    load(client, "my-project", "raw_velib", "station_status", GCS_URI)
    _, kwargs = client.load_table_from_uri.call_args
    job_config = kwargs["job_config"]
    field_names = [f.name for f in job_config.schema]
    assert "table_name" in field_names
    assert "ingested_at" in field_names
    assert "payload" in field_names


# ---------------------------------------------------------------------------
# job.result() is awaited
# ---------------------------------------------------------------------------


def test_load_calls_job_result():
    client = _make_bq_client()
    load(client, "my-project", "raw_velib", "station_status", GCS_URI)
    client.load_table_from_uri.return_value.result.assert_called_once()

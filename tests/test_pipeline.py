"""Tests for src/pipeline.py — new two-phase ELT API"""

from datetime import datetime
from unittest.mock import MagicMock, patch

import src.extract.opendata as opendata_module

NOW = datetime(2025, 6, 15, 14, 30, 5)

GCS_URI_STATUS = "gs://test-bucket/station_status/2025/06/15/143005.jsonl"
GCS_URI_INFO = "gs://test-bucket/station_information/2025/06/15/143005.jsonl"
GCS_URI_DETAILS = "gs://test-bucket/station_details/2025/06/15/143005.jsonl"


# ---------------------------------------------------------------------------
# extract_opendata
# ---------------------------------------------------------------------------


def test_extract_opendata_calls_gcs_upload_for_each_endpoint():
    """One gcs.upload call per entry in opendata.ENDPOINTS."""
    from src import pipeline

    gcs_client = MagicMock()
    fake_data = {"data": {}}
    uris_by_table = {
        "station_information": GCS_URI_INFO,
        "station_status": GCS_URI_STATUS,
    }

    def fake_upload(client, bucket, data, table_name, now):
        return uris_by_table[table_name]

    with (
        patch("src.pipeline.opendata.fetch", return_value=fake_data),
        patch("src.pipeline.gcs.upload", side_effect=fake_upload),
    ):
        result = pipeline.extract_opendata(gcs_client, NOW)

    assert len(result) == len(opendata_module.ENDPOINTS)


def test_extract_opendata_returns_list_of_table_name_uri_tuples():
    """Return value must be a list of (table_name, gcs_uri) pairs."""
    from src import pipeline

    gcs_client = MagicMock()
    fake_data = {"data": {}}
    uris_by_table = {
        "station_information": GCS_URI_INFO,
        "station_status": GCS_URI_STATUS,
    }

    def fake_upload(client, bucket, data, table_name, now):
        return uris_by_table[table_name]

    with (
        patch("src.pipeline.opendata.fetch", return_value=fake_data),
        patch("src.pipeline.gcs.upload", side_effect=fake_upload),
    ):
        result = pipeline.extract_opendata(gcs_client, NOW)

    result_dict = dict(result)
    assert result_dict["station_information"] == GCS_URI_INFO
    assert result_dict["station_status"] == GCS_URI_STATUS


def test_extract_opendata_passes_correct_args_to_gcs_upload():
    """gcs.upload receives (gcs_client, RAW_BUCKET_NAME, data, table_name, now)."""
    from src import pipeline

    gcs_client = MagicMock()
    fake_data = {"data": {}}

    with (
        patch("src.pipeline.opendata.fetch", return_value=fake_data),
        patch("src.pipeline.gcs.upload", return_value=GCS_URI_STATUS) as mock_upload,
    ):
        pipeline.extract_opendata(gcs_client, NOW)

    for upload_call in mock_upload.call_args_list:
        args = upload_call.args
        assert args[0] is gcs_client
        assert args[1] == pipeline.RAW_BUCKET_NAME
        assert args[2] == fake_data
        assert args[4] == NOW


# ---------------------------------------------------------------------------
# extract_station_details
# ---------------------------------------------------------------------------


def test_extract_station_details_returns_empty_list_when_not_configured():
    """When velib.is_configured() is False, return [] without calling login."""
    from src import pipeline

    gcs_client = MagicMock()

    with (
        patch("src.pipeline.velib.is_configured", return_value=False),
        patch("src.pipeline.velib.login") as mock_login,
    ):
        result = pipeline.extract_station_details(gcs_client, NOW)

    assert result == []
    mock_login.assert_not_called()


def test_extract_station_details_chains_login_fetch_upload_when_configured():
    """When configured: login -> fetch_all_station_details -> gcs.upload in order."""
    from src import pipeline

    gcs_client = MagicMock()
    fake_token = "tok_abc"
    fake_bulk = [{"station_id": 1}]
    call_order = []

    def fake_login():
        call_order.append("login")
        return fake_token

    def fake_fetch(token):
        assert token == fake_token
        call_order.append("fetch")
        return fake_bulk

    def fake_upload(client, bucket, data, table_name, now):
        call_order.append("upload")
        return GCS_URI_DETAILS

    with (
        patch("src.pipeline.velib.is_configured", return_value=True),
        patch("src.pipeline.velib.login", side_effect=fake_login),
        patch("src.pipeline.velib.fetch_all_station_details", side_effect=fake_fetch),
        patch("src.pipeline.gcs.upload", side_effect=fake_upload),
    ):
        pipeline.extract_station_details(gcs_client, NOW)

    assert call_order == ["login", "fetch", "upload"]


def test_extract_station_details_returns_station_details_uri_when_configured():
    """Return value must be [('station_details', uri)]."""
    from src import pipeline

    gcs_client = MagicMock()

    with (
        patch("src.pipeline.velib.is_configured", return_value=True),
        patch("src.pipeline.velib.login", return_value="tok"),
        patch("src.pipeline.velib.fetch_all_station_details", return_value=[]),
        patch("src.pipeline.gcs.upload", return_value=GCS_URI_DETAILS),
    ):
        result = pipeline.extract_station_details(gcs_client, NOW)

    assert result == [("station_details", GCS_URI_DETAILS)]


# ---------------------------------------------------------------------------
# load_to_bq
# ---------------------------------------------------------------------------


def test_load_to_bq_calls_bq_load_for_each_upload():
    """One bq_load.load call per (table_name, uri) tuple in uploads."""
    from src import pipeline

    bq_client = MagicMock()
    uploads = [
        ("station_information", GCS_URI_INFO),
        ("station_status", GCS_URI_STATUS),
    ]

    with patch("src.pipeline.bq_load.load") as mock_load:
        pipeline.load_to_bq(bq_client, uploads)

    assert mock_load.call_count == 2


def test_load_to_bq_passes_correct_args_to_bq_load():
    """bq_load.load is called with (bq_client, GCP_PROJECT,
    BQ_DATASET_RAW, table_name, uri)."""
    from src import pipeline

    bq_client = MagicMock()
    uploads = [
        ("station_status", GCS_URI_STATUS),
    ]

    with patch("src.pipeline.bq_load.load") as mock_load:
        pipeline.load_to_bq(bq_client, uploads)

    mock_load.assert_called_once_with(
        bq_client,
        pipeline.GCP_PROJECT,
        pipeline.BQ_DATASET_RAW,
        "station_status",
        GCS_URI_STATUS,
    )


def test_load_to_bq_does_nothing_when_uploads_is_empty():
    """No bq_load.load call when uploads list is empty."""
    from src import pipeline

    bq_client = MagicMock()

    with patch("src.pipeline.bq_load.load") as mock_load:
        pipeline.load_to_bq(bq_client, [])

    mock_load.assert_not_called()


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------


def test_main_calls_extract_to_gcs_then_load_to_bq_in_order():
    """main() must call extract_to_gcs before load_to_bq."""
    from src import pipeline

    call_order = []
    fake_uploads = [("station_status", GCS_URI_STATUS)]

    def fake_extract(gcs_client, now):
        call_order.append("extract_to_gcs")
        return fake_uploads

    def fake_load(bq_client, uploads):
        call_order.append("load_to_bq")
        assert uploads == fake_uploads

    with (
        patch("src.pipeline.storage.Client"),
        patch("src.pipeline.bigquery.Client"),
        patch("src.pipeline.extract_to_gcs", side_effect=fake_extract),
        patch("src.pipeline.load_to_bq", side_effect=fake_load),
    ):
        pipeline.main()

    assert call_order == ["extract_to_gcs", "load_to_bq"]


def test_main_passes_extract_to_gcs_result_to_load_to_bq():
    """Uploads returned by extract_to_gcs are forwarded to load_to_bq."""
    from src import pipeline

    fake_uploads = [
        ("station_status", GCS_URI_STATUS),
        ("station_information", GCS_URI_INFO),
    ]
    received_uploads = []

    def fake_load(bq_client, uploads):
        received_uploads.extend(uploads)

    with (
        patch("src.pipeline.storage.Client"),
        patch("src.pipeline.bigquery.Client"),
        patch("src.pipeline.extract_to_gcs", return_value=fake_uploads),
        patch("src.pipeline.load_to_bq", side_effect=fake_load),
    ):
        pipeline.main()

    assert received_uploads == fake_uploads

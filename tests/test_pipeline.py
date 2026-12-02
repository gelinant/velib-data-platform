"""Tests for src/pipeline.py — self-hosted ELT (S3 + ClickHouse)"""

from datetime import UTC, datetime
from unittest.mock import MagicMock, patch

import src.extract.opendata as opendata_module

NOW = datetime(2025, 6, 15, 14, 30, 5, tzinfo=UTC)

S3_URI_STATUS = "s3://RAW/station_status/2025/06/15/143005.jsonl"
S3_URI_INFO = "s3://RAW/station_information/2025/06/15/143005.jsonl"
S3_URI_DETAILS = "s3://RAW/station_details/2025/06/15/143005.jsonl"

# ---------------------------------------------------------------------------
# extract_opendata
# ---------------------------------------------------------------------------


def test_extract_opendata_fetches_each_endpoint():
    """One fetch call per entry in opendata.ENDPOINTS."""
    from src import pipeline

    fake_data = {"data": {}}
    with patch("src.pipeline.opendata.fetch", return_value=fake_data) as mock_fetch:
        result = pipeline.extract_opendata(NOW)

    assert mock_fetch.call_count == len(opendata_module.ENDPOINTS)
    assert dict(result)["station_information"] == fake_data


def test_extract_opendata_returns_table_name_data_tuples():
    from src import pipeline

    fake_data = {"data": {"stations": [{"id": 1}]}}
    with patch("src.pipeline.opendata.fetch", return_value=fake_data):
        result = pipeline.extract_opendata(NOW)

    result_dict = dict(result)
    assert "station_information" in result_dict
    assert "station_status" in result_dict


# ---------------------------------------------------------------------------
# extract_station_details
# ---------------------------------------------------------------------------


def test_extract_station_details_returns_empty_when_not_configured():
    """When velib.is_configured() is False, return [] without calling login."""
    from src import pipeline

    with (
        patch("src.pipeline.velib.is_configured", return_value=False),
        patch("src.pipeline.velib.login") as mock_login,
    ):
        result = pipeline.extract_station_details(NOW)

    assert result == []
    mock_login.assert_not_called()


def test_extract_station_details_chains_login_fetch_when_configured():
    """login -> fetch_all_station_details when configured."""
    from src import pipeline

    call_order = []

    def fake_login():
        call_order.append("login")
        return "tok"

    def fake_fetch(token):
        assert token == "tok"
        call_order.append("fetch")
        return [{"station_id": 1}]

    with (
        patch("src.pipeline.velib.is_configured", return_value=True),
        patch("src.pipeline.velib.login", side_effect=fake_login),
        patch(
            "src.pipeline.velib.fetch_all_station_details", side_effect=fake_fetch
        ),
    ):
        result = pipeline.extract_station_details(NOW)

    assert call_order == ["login", "fetch"]
    assert result[0][0] == "station_details"


# ---------------------------------------------------------------------------
# upload_raws
# ---------------------------------------------------------------------------


def test_upload_raws_uploads_each_raw():
    from src import pipeline

    raw = [("station_information", {"data": {}})]
    mock_upload = MagicMock(return_value=S3_URI_INFO)
    with (
        patch("src.pipeline.s3.client", return_value=MagicMock()),
        patch("src.pipeline.s3.upload", mock_upload),
    ):
        result = pipeline.upload_raws(raw, NOW)

    assert result == [("station_information", S3_URI_INFO)]
    mock_upload.assert_called_once()
    assert mock_upload.call_args.args[1] == pipeline.S3_BUCKET_RAW


# ---------------------------------------------------------------------------
# load_uploads
# ---------------------------------------------------------------------------


def test_load_uploads_inserts_each_upload_into_clickhouse():
    from src import pipeline

    uploads = [("station_status", S3_URI_STATUS), ("station_information", S3_URI_INFO)]

    with (
        patch("src.pipeline.s3.client", return_value=MagicMock()),
        patch("src.pipeline.s3.download", return_value='{"payload": {}}'),
        patch("src.pipeline.ch_load.connect", return_value=MagicMock()),
        patch("src.pipeline.ch_load.load") as mock_load,
    ):
        pipeline.load_uploads(uploads, NOW)

    assert mock_load.call_count == 2
    tables = [c.args[2] for c in mock_load.call_args_list]
    assert "station_status" in tables
    assert "station_information" in tables


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------


def test_main_default_runs_full_extract_upload_load_in_order():
    from src import pipeline

    call_order = []
    raw = [("station_status", {"data": {}})]
    uploads = [("station_status", S3_URI_STATUS)]

    def fake_extract(now):
        call_order.append("extract")
        return raw

    def fake_upload(raws, now):
        call_order.append("upload")
        return uploads

    def fake_load(uploads, now):
        call_order.append("load")

    with (
        patch("sys.argv", ["pipeline"]),
        patch("src.pipeline.extract_raw", side_effect=fake_extract),
        patch("src.pipeline.upload_raws", side_effect=fake_upload),
        patch("src.pipeline.load_uploads", side_effect=fake_load),
    ):
        pipeline.main()

    assert call_order == ["extract", "upload", "load"]


def test_main_extract_stage_writes_manifest():
    from src import pipeline

    uploads = [("station_status", S3_URI_STATUS)]
    with (
        patch("sys.argv", ["pipeline", "extract"]),
        patch("src.pipeline.extract_raw", return_value=[]),
        patch("src.pipeline.upload_raws", return_value=uploads),
        patch("src.pipeline._write_manifest") as mock_manifest,
    ):
        pipeline.main()

    assert mock_manifest.call_args.args[0] == uploads


def test_main_load_stage_reads_manifest():
    from src import pipeline

    uploads = [("station_status", S3_URI_STATUS)]
    with (
        patch("sys.argv", ["pipeline", "load"]),
        patch("src.pipeline._read_manifest", return_value=uploads),
        patch("src.pipeline.load_uploads") as mock_load,
    ):
        pipeline.main()

    assert mock_load.call_args.args[0] == uploads
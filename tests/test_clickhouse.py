"""Tests for src/load/clickhouse.py — load()"""

import json
from datetime import UTC, datetime
from unittest.mock import MagicMock, patch

from src.load.clickhouse import default_db, load

NOW = datetime(2025, 6, 15, 14, 30, 5, tzinfo=UTC)


def _envelope(table_name: str = "station_status", data=None) -> str:
    data = data if data is not None else [{"id": 1}, {"id": 2}]
    payload_json = json.dumps(data, separators=(",", ":"))
    envelope = {
        "table_name": table_name,
        "ingested_at": NOW.isoformat(),
        "record_count": len(data),
        "size_bytes": len(payload_json.encode()),
        "payload": data,
    }
    return json.dumps(envelope, separators=(",", ":"))


# ---------------------------------------------------------------------------
# default_db
# ---------------------------------------------------------------------------


def test_default_db_uses_env_var():
    with patch("os.environ", {"VELIB_CH_DB": "custom_db"}):
        assert default_db() == "custom_db"


# ---------------------------------------------------------------------------
# load — row content
# ---------------------------------------------------------------------------


def test_load_inserts_into_correct_table():
    client = MagicMock()
    table = load(client, _envelope(), "station_status", NOW)
    assert table == "clickhouse://raw_velib.station_status"
    args, kwargs = client.insert.call_args
    assert args[0] == "raw_velib.station_status"


def test_load_stores_inner_payload_not_full_envelope():
    """Only the envelope's `payload` field must be stored, not the whole envelope."""
    data = [{"id": 1}, {"id": 2}]
    client = MagicMock()
    load(client, _envelope(data=data), "station_status", NOW)
    args, _ = client.insert.call_args
    row = args[1][0]
    stored_payload = json.loads(row[4])
    assert stored_payload == data


def test_load_preserves_record_count_from_envelope():
    data = list(range(5))
    client = MagicMock()
    load(client, _envelope(data=data), "station_status", NOW)
    args, _ = client.insert.call_args
    row = args[1][0]
    assert row[2] == 5  # record_count


def test_load_sets_ingested_at():
    client = MagicMock()
    load(client, _envelope(), "station_status", NOW)
    args, _ = client.insert.call_args
    row = args[1][0]
    assert row[1] == NOW


def test_load_uses_columns_in_order():
    client = MagicMock()
    load(client, _envelope(), "station_status", NOW)
    _, kwargs = client.insert.call_args
    assert kwargs["column_names"] == [
        "table_name",
        "ingested_at",
        "record_count",
        "size_bytes",
        "payload",
    ]
import json
from datetime import datetime

from google.cloud import storage


def upload(
    client: storage.Client,
    bucket_name: str,
    data: dict | list,
    table_name: str,
    now: datetime,
) -> str:
    payload_json = json.dumps(data, separators=(",", ":"))
    record = {
        "table_name": table_name,
        "ingested_at": now.isoformat(),
        "record_count": len(data) if isinstance(data, list) else 1,
        "size_bytes": len(payload_json.encode()),
        "payload": data,
    }
    line = json.dumps(record, separators=(",", ":"))

    path = f"{table_name}/{now:%Y/%m/%d}/{now:%H%M%S}.jsonl"
    client.bucket(bucket_name).blob(path).upload_from_string(
        line, content_type="application/x-ndjson"
    )
    return f"gs://{bucket_name}/{path}"

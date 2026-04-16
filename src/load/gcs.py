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
    bucket = client.bucket(bucket_name)
    prefix = f"{table_name}/{now:%Y/%m/%d}/{now:%H%M%S}"
    payload = json.dumps(data)

    data_path = f"{prefix}.json"
    bucket.blob(data_path).upload_from_string(payload, content_type="application/json")

    metadata = {
        "table_name": table_name,
        "ingested_at": now.isoformat(),
        "record_count": len(data) if isinstance(data, list) else 1,
        "size_bytes": len(payload.encode()),
        "data_path": data_path,
    }
    bucket.blob(f"{prefix}.metadata.json").upload_from_string(
        json.dumps(metadata), content_type="application/json"
    )

    return f"gs://{bucket_name}/{data_path}"

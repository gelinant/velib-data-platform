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
    path = f"{table_name}/{now:%Y/%m/%d}/{now:%H%M%S}.json"
    blob = bucket.blob(path)
    blob.upload_from_string(json.dumps(data), content_type="application/json")
    return f"gs://{bucket_name}/{path}"

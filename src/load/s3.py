"""S3 uploader for the self-hosted data platform.

S3-compatible object storage via boto3. It targets MinIO in the docker
compose dev stack and Cloudflare R2 in production, both speaking the S3
API. The endpoint and credentials come from the environment:

    S3_ENDPOINT_URL   required, e.g. http://minio:9000 (MinIO) or
                      https://<account-id>.r2.cloudflarestorage.com (R2)
    S3_ACCESS_KEY     S3 access key id (R2 S3 API token id)
    S3_SECRET_KEY     S3 secret (R2 S3 API token secret)
    MINIO_ROOT_USER   fallback credentials for local MinIO dev
    MINIO_ROOT_PASSWORD

Records are written as newline-delimited JSON (one envelope per object):
    table_name, ingested_at, record_count, size_bytes, payload.
"""

import json
import os
from datetime import datetime

import boto3

DEFAULT_REGION = "us-east-1"  # used for signing on both MinIO and R2


def _credentials() -> tuple[str, str]:
    """Return (access_key, secret_key), preferring S3_* over MINIO_* envs."""
    access_key = (
        os.environ.get("S3_ACCESS_KEY")
        or os.environ.get("MINIO_ACCESS_KEY")
        or os.environ.get("MINIO_ROOT_USER", "")
    )
    secret_key = (
        os.environ.get("S3_SECRET_KEY")
        or os.environ.get("MINIO_SECRET_KEY")
        or os.environ.get("MINIO_ROOT_PASSWORD", "")
    )
    return access_key, secret_key


def client():
    """Build a boto3 S3 client pointed at the configured S3 endpoint."""
    access_key, secret_key = _credentials()
    return boto3.client(
        "s3",
        endpoint_url=os.environ.get(
            "S3_ENDPOINT_URL", "http://localhost:9000"
        ),
        aws_access_key_id=access_key or None,
        aws_secret_access_key=secret_key or None,
        region_name=DEFAULT_REGION,
    )


def upload(
    client,
    bucket: str,
    data: dict | list,
    table_name: str,
    now: datetime,
) -> str:
    """Upload one raw payload envelope to ``bucket`` under a per-day path.

    Writes the JSONL envelope:

        {
          "table_name": table_name,
          "ingested_at": now ISO-8601,
          "record_count": len(data) or 1,
          "size_bytes": bytes of the serialized payload,
          "payload": data
        }

    Path convention: ``table_name/YYYY/MM/DD/HHMMSS.jsonl``.
    Returns the object URI ``s3://<bucket>/<path>``.
    """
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
    client.put_object(
        Bucket=bucket,
        Key=path,
        Body=line.encode("utf-8"),
        ContentType="application/x-ndjson",
    )
    return f"s3://{bucket}/{path}"


def download(client, uri: str) -> str:
    """Fetch the text content of an object from an ``s3://bucket/key`` URI."""
    bucket, _, key = uri.removeprefix("s3://").partition("/")
    if not key:
        raise ValueError(f"invalid S3 URI: {uri!r}")
    response = client.get_object(Bucket=bucket, Key=key)
    return response["Body"].read().decode("utf-8")

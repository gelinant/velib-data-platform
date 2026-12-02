"""Velib ELT DAG: runs extract, load and dbt stages every 5 minutes.

Runs on the data platform (NixOS module `services.dataPlatform` in the
antoine/infra repo). The platform syncs this repo to
/srv/data/projects/velib, links dags/ into the Airflow DAG folder, writes the
project env to /srv/data/env/velib.env and gives the project a writable
/srv/data/state/velib.

  1. extract_and_upload_s3: fetch the opendata feeds plus the optional
     authenticated Velib API, upload one raw JSONL envelope per source to
     the S3 RAW bucket, and write the list of uploaded objects to the
     manifest in the state dir.
  2. load_clickhouse_raw: read every manifest object from S3 and insert its
     envelope row into the raw_velib landing tables.
  3. dbt_build: run dbt build (run + tests) to refresh the staging,
     intermediate, mart and analytics layers in ClickHouse.

The repo checkout is read-only for Airflow, so the manifest and dbt's
target/ and logs/ go to the state dir.
"""

import os
from datetime import datetime, timedelta
from pathlib import Path

from airflow import DAG
from airflow.operators.bash import BashOperator

PLATFORM_DIR = Path(os.environ.get("DATA_PLATFORM_DIR", "/srv/data"))
REPO_DIR = Path(__file__).resolve().parents[1]
STATE_DIR = PLATFORM_DIR / "state" / "velib"
ENV_FILE = PLATFORM_DIR / "env" / "velib.env"
TRANSFORM_DIR = REPO_DIR / "src" / "transform"

TASK_ENV = {
    "MANIFEST_PATH": str(STATE_DIR / "manifest.json"),
    "PYTHONPATH": str(REPO_DIR),
    "PYTHONDONTWRITEBYTECODE": "1",
}


def run(command: str) -> str:
    """Wrap a command so it runs from the repo with the project env loaded."""
    return f"set -a && . {ENV_FILE} && set +a && cd {REPO_DIR} && {command}"


default_args = {
    "owner": "data-machine",
    "depends_on_past": False,
    "retries": 1,
    "retry_delay": timedelta(minutes=1),
    "email_on_failure": False,
}

with DAG(
    dag_id="velib_elt",
    description=(
        "Velib ELT: extract opendata + authenticated API to S3 (RAW), "
        "load into ClickHouse, then run dbt build."
    ),
    default_args=default_args,
    schedule="*/5 * * * *",
    start_date=datetime(2025, 1, 1),
    catchup=False,
    max_active_runs=1,
    tags=["velib", "elt", "clickhouse"],
) as dag:
    extract_and_upload_s3 = BashOperator(
        task_id="extract_and_upload_s3",
        bash_command=run("python -m src.pipeline extract"),
        env=TASK_ENV,
        append_env=True,
    )

    load_clickhouse_raw = BashOperator(
        task_id="load_clickhouse_raw",
        bash_command=run("python -m src.pipeline load"),
        env=TASK_ENV,
        append_env=True,
    )

    dbt_build = BashOperator(
        task_id="dbt_build",
        bash_command=run(
            f"dbt build --project-dir {TRANSFORM_DIR} --profiles-dir {TRANSFORM_DIR} "
            f"--target-path {STATE_DIR}/dbt/target --log-path {STATE_DIR}/dbt/logs"
        ),
        env=TASK_ENV,
        append_env=True,
    )

    extract_and_upload_s3 >> load_clickhouse_raw >> dbt_build

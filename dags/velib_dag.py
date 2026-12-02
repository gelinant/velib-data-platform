"""Velib ELT DAG: runs extract, load and dbt stages every 5 minutes.

The three stages are BashOperator tasks over the repository mounted at
/opt/airflow/repo inside the Airflow containers (Dockerfile.airflow):

  1. extract_and_upload_s3: fetch the opendata feeds plus the optional
     authenticated Velib API, upload one raw JSONL envelope per source to
     the S3 RAW bucket, and write the list of uploaded objects to
     /opt/airflow/xcom/manifest.json.
  2. load_clickhouse_raw: read every manifest object from S3 and insert its
     envelope row into the raw_velib landing tables.
  3. dbt_build: run dbt build (run + tests) to refresh the staging,
     intermediate, mart and analytics layers in ClickHouse.

Rationale: BashOperator over a plain repo mount instead of DockerOperator
keeps the stack to a single scheduler node, avoids mounting the docker
socket, and reuses the same mounted repo the `extract` compose service runs.
The manifest file is shared through /opt/airflow/xcom inside the scheduler
container (LocalExecutor runs all tasks in the scheduler), so no XCom
serialization is required.
"""

from datetime import datetime, timedelta

from airflow import DAG
from airflow.operators.bash import BashOperator

REPO_DIR = "/opt/airflow/repo"
XCOM_DIR = "/opt/airflow/xcom"
TRANSFORM_DIR = f"{REPO_DIR}/src/transform"
MANIFEST_PATH = f"{XCOM_DIR}/manifest.json"

PIPELINE_ENV = {
    "MANIFEST_PATH": MANIFEST_PATH,
    "PYTHONPATH": REPO_DIR,
}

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
    tags=["velib", "elt", "clickhouse"],
) as dag:

    extract_and_upload_s3 = BashOperator(
        task_id="extract_and_upload_s3",
        bash_command=f"cd {REPO_DIR} && python -m src.pipeline extract",
        env=PIPELINE_ENV,
    )

    load_clickhouse_raw = BashOperator(
        task_id="load_clickhouse_raw",
        bash_command=f"cd {REPO_DIR} && python -m src.pipeline load",
        env=PIPELINE_ENV,
    )

    # The repo is mounted read-only in the scheduler, so dbt cannot write
    # logs/ and target/ inside the project-dir (EROFS). Redirect both to a
    # writable location the airflow user owns (/opt/airflow/xcom, already
    # used for the task manifest) instead of relaxing the read-only mount.
    dbt_build = BashOperator(
        task_id="dbt_build",
        bash_command=(
            f"cd {REPO_DIR} && dbt build --project-dir {TRANSFORM_DIR} "
            f"--profiles-dir {TRANSFORM_DIR} "
            f"--target-path {XCOM_DIR}/dbt/target --log-path {XCOM_DIR}/dbt/logs"
        ),
    )

    extract_and_upload_s3 >> load_clickhouse_raw >> dbt_build

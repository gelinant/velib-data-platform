# Velib Data Platform

Self-hosted ELT platform for Velib Metropole real-time data: high-frequency
ingestion, columnar storage, analytical transformation, versioned
infrastructure. Everything runs on the data machine (a NixOS VM on a Mac
mini) with docker compose: ClickHouse for OLAP, MinIO as local S3-compatible
object storage standing in for Cloudflare R2, Airflow as the orchestrator,
and dbt for transformation. The web dashboard is a Streamlit app that reads
ClickHouse.

## Objective

Build an analytical warehouse fed in near real time to answer business
questions about the Velib network:

- Trip dynamics (duration, distance, hourly seasonality)
- Fleet health (battery, blocks, repeated short trips)
- Station occupancy patterns
- Bike workshop cycles

A full snapshot of the fleet is captured every 5 minutes (~1,500 stations,
~20,000 bikes), roughly 200 million observation points per year.

## Architecture

```mermaid
flowchart TD
    airflow["Airflow\n(cron */5min, LocalExecutor)"] --> extract["extract task\npython -m src.pipeline extract"]
    airflow --> loadtask["load task\npython -m src.pipeline load"]
    airflow --> dbt["dbt task\ndbt build"]
    extract --> s3raw["S3 RAW\n(MinIO dev / Cloudflare R2 prod)"]
    s3raw --> loadtask
    loadtask --> chraw["ClickHouse raw_velib\n(append-only)"]
    chraw --> dbt
    dbt --> chlayers["ClickHouse staging / intermediate /\nmart / analytics (databases)"]
    chlayers --> app["Streamlit app\n(Dockerfile.app, reads ClickHouse)"]
```

The ingest flow is unchanged from the previous GCP serverless design, only
repointed at S3 and ClickHouse:

1. Extract the public opendata feeds (`station_information`,
   `station_status`) and, when credentials are configured, the authenticated
   Velib mobile API (`station_details`).
2. Land one raw JSONL envelope per source on the S3 bucket `RAW` under a
   per-day path `table_name/YYYY/MM/DD/HHMMSS.jsonl`.
3. A load step reads each raw object back and inserts a single row into the
   ClickHouse raw table for that source (append-only).
4. dbt-clickhouse transforms raw into staging, intermediate, mart and
   analytics layers, each as its own ClickHouse database.
5. The Streamlit app reads the ClickHouse analytics layer.

## Stack

| Layer | Tool | Role |
|---|---|---|
| Orchestration | Apache Airflow 2.10.3 (LocalExecutor) | Cron every 5 minutes, task chaining |
| Object storage | MinIO (dev) / Cloudflare R2 (prod) | Landing of raw payloads, S3 API |
| OLAP | ClickHouse | Columnar storage, SQL warehouse |
| Transformation | dbt-core + dbt-clickhouse | Modeling, tests, lineage |
| Dashboard | Streamlit | Web visualization, reads ClickHouse |
| Language | Python 3.12 | Extraction and loading |
| Dependencies | uv | Deterministic resolution and sync |
| Infrastructure | Terraform (Cloudflare) | R2 buckets + Pages project |

## Repository layout

```
├── src/
│   ├── extract/          → HTTP clients for the data sources (unchanged)
│   ├── load/             → s3.py (upload/download) + clickhouse.py (raw loader)
│   ├── transform/        → dbt project (models, macros, tests, profiles.yml)
│   └── pipeline.py       → pipeline entry point (extract / load / full run)
├── dags/                 → Airflow DAG (velib_elt, every 5 minutes)
├── deploy/clickhouse/    → init DDL (01_raw.sql) + network config
├── terraform/            → Cloudflare R2 buckets + Pages project (README)
├── Dockerfile            → pipeline + dbt image
├── Dockerfile.app        → Streamlit dashboard image
├── Dockerfile.airflow    → Airflow image with pipeline + dbt deps
├── docker-compose.yml    → full stack definition
├── pyproject.toml
└── .env.example          → environment template (copy to .env, never commit)
```

## Raw landing format

The S3 envelope written by `src/load/s3.py` is identical to the historical
GCS envelope, so downstream code sees the same shape:

```json
{
  "table_name": "station_status",
  "ingested_at": "2026-12-02T10:15:30Z",
  "record_count": 1410,
  "size_bytes": 482315,
  "payload": { "...": "raw source payload" }
}
```

## ClickHouse raw schema

Raw tables live in the `raw_velib` database (env `VELIB_CH_DB`) and keep
the dbt source names: `station_information`, `station_status`,
`station_details`. All share the same DDL, created by
`deploy/clickhouse/init/01_raw.sql` on first container start:

```sql
CREATE TABLE raw_velib.station_information (
    table_name   String,
    ingested_at  DateTime64(3, 'UTC'),
    record_count UInt32,
    size_bytes   UInt32,
    payload      String
)
ENGINE = MergeTree
ORDER BY ingested_at;
```

Rows are append-only: each run adds new rows keyed by `ingested_at`; no
mutation ever touches the raw layer.

## Environment

Copy `.env.example` to `.env` and fill the values. The variables consumed by
the stack:

| Variable | Purpose |
|---|---|
| `S3_ENDPOINT_URL` | `http://minio:9000` (dev) or `https://<account-id>.r2.cloudflarestorage.com` (prod) |
| `S3_ACCESS_KEY` / `S3_SECRET_KEY` | S3 credentials (R2 API token, or MinIO root pair) |
| `S3_BUCKET_RAW` / `S3_BUCKET_PUB` | Bucket names (`RAW`, `Pub`) |
| `MINIO_ROOT_USER` / `MINIO_ROOT_PASSWORD` | MinIO server credentials (dev); fallback for the pipeline when S3_* are empty |
| `VELIB_CH_HOST` / `PORT` / `USER` / `PASSWORD` / `DB` | ClickHouse connection; `VELIB_CH_DB=raw_velib` |
| `VELIB_API_BASE_URL` | Public opendata endpoint |
| `VELIB_API_URL`, `VELIB_EMAIL`, `VELIB_PASSWORD`, `VELIB_BASIC_USER`, `VELIB_BASIC_PASSWORD` | Authenticated mobile API (optional; `station_details` is skipped when empty) |
| `AIRFLOW_WEBSERVER_SECRET_KEY` | Airflow webserver secret |

## Running the stack

Prerequisites: Docker with the compose plugin, at least ~4 GB of RAM free on
the data machine.

```bash
cp .env.example .env          # fill credentials (dev defaults work as-is)
docker compose up -d          # starts postgres, clickhouse, minio, airflow
docker compose run --rm extract   # one-shot extract + load + ClickHouse
docker compose run --rm dbt       # manual dbt build
```

- ClickHouse HTTP: `http://localhost:8123/play`
- MinIO console: `http://localhost:9001` (login: `MINIO_ROOT_USER/PASSWORD`)
- Airflow UI: `http://localhost:8080` (admin / `AIRFLOW_ADMIN_PASSWORD`,
  default `airflow`)

The `airflow-init` service migrates the Airflow metadata DB and creates the
admin user once; `airflow-scheduler` and `airflow-webserver` then start. The
`velib_elt` DAG runs every 5 minutes.

## Why BashOperator and a repo mount for Airflow

The DAG (`dags/velib_dag.py`) runs three tasks with `BashOperator`:
`extract_and_upload_s3` (`python -m src.pipeline extract`),
`load_clickhouse_raw` (`python -m src.pipeline load`), and `dbt_build`
(`dbt build`). The repo is mounted read-only at `/opt/airflow/repo` and the
Airflow image (`Dockerfile.airflow`) carries the pipeline and dbt
dependencies. This is the simplest option that runs reliably on the single
VM: no docker socket mount, no DockerOperator, one scheduler node, and the
code version deployed is exactly the one mounted. The extract to load handoff
goes through a JSON manifest written to `/opt/airflow/xcom/` (shared inside
the scheduler container, where LocalExecutor runs all tasks), so a failed
extract never triggers a load and the upstream APIs are hit once per run.

## Running locally without Docker

```bash
uv sync
export $(grep -v '^#' .env | xargs)   # or load with python-dotenv
python -m src.pipeline                # full run against a local ClickHouse + MinIO
```

## Terraform (Cloudflare)

`terraform/` provisions the two R2 buckets (`RAW` and `Pub`) and the
Cloudflare Pages project, with the provider pinned (`cloudflare ~> 4.0`).
See [terraform/README.md](terraform/README.md) for the resource list, the
mapping to the compose variables, and usage. `terraform.tfvars` and
`*.tfstate` stay out of git.

## Security and .gitignore

Secrets never live in the repository: `.env` (already ignored), `*.tfvars`
(already ignored), and the terraform state files are all gitignored. When
working against the DATA_DEMO environment, also keep the DATA_DEMO AWS
credential files out of git: add a line for them to `.gitignore` (for
example `data_demo_*.json` or `deploy/data_demo_awsvariables.env`) and never
commit them. The `network.xml` ClickHouse config trusts the local LAN only;
tighten it (password, allowed networks) before any public exposure.

## Known porting notes

- The dbt model SQL still targets the BigQuery dialect (for example
  `timestamp_trunc`, `cast(... as int64)`, `insert_overwrite` partition
  configs). Migrating each model to ClickHouse SQL (`toStartOfDay`,
  `JSONExtract*`, `REPLACE PARTITION`) is the remaining transformation work;
  the raw landing, dbt connection (ClickHouse profile in
  `src/transform/profiles.yml`) and orchestration are in place.
- With dbt-clickhouse, the dbt `schema` maps to a ClickHouse database. The
  layer schemas in `dbt_project.yml` therefore become ClickHouse databases
  (`staging_velib`, `intermediate_velib`, `mart_velib`, `analytics_velib`)
  created by dbt on first run.
- The Streamlit app currently queries BigQuery; `src/app/queries.py` needs
  to be switched to clickhouse-connect against the analytics layer. The
  image (`Dockerfile.app`) already installs clickhouse-connect.

## Quality

```bash
uv run pytest
uv run sqlfluff lint src/transform/
cd src/transform && uv run dbt test
```

## License and usage

Educational and demonstrative project. Velib Metropole data is released
under an open license by the operator.

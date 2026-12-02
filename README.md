# Velib Data Platform

Self-hosted ELT platform for Velib Metropole real-time data: high-frequency
ingestion, columnar storage, analytical transformation, versioned
infrastructure. It runs on the data machine, a NixOS VM on a Mac mini: ClickHouse
for OLAP, Garage as S3-compatible object storage (Cloudflare R2 works the same
way), Airflow as the orchestrator and dbt for transformation. The web dashboard
is a Streamlit app that reads ClickHouse.

This repo holds only the project code. The infrastructure is the
`services.dataPlatform` NixOS module in
[antoine/infra](https://git.alt144.net/antoine/infra) (`modules/nixos/data-platform.nix`,
project declared in `hosts/data/projects.nix`).

Live: [velib.data.alt144.net](https://velib.data.alt144.net) (dashboard),
[airflow.data.alt144.net](https://airflow.data.alt144.net),
[clickhouse.data.alt144.net/play](https://clickhouse.data.alt144.net/play).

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
    extract --> s3raw["S3 RAW\n(Garage / Cloudflare R2)"]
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
| Object storage | Garage (data machine) / Cloudflare R2 | Landing of raw payloads, S3 API |
| OLAP | ClickHouse | Columnar storage, SQL warehouse |
| Transformation | dbt-core + dbt-clickhouse | Modeling, tests, lineage |
| Dashboard | Streamlit | Web visualization, reads ClickHouse |
| Language | Python 3.12 | Extraction and loading |
| Dependencies | uv | Deterministic resolution and sync |
| Infrastructure | NixOS module (antoine/infra), Terraform (Cloudflare) | Data machine, R2 buckets + Pages project |

## Repository layout

```
├── src/
│   ├── extract/          → HTTP clients for the data sources (unchanged)
│   ├── load/             → s3.py (upload/download) + clickhouse.py (raw loader)
│   ├── transform/        → dbt project (models, macros, tests, profiles.yml)
│   └── pipeline.py       → pipeline entry point (extract / load / full run)
├── dags/                 → Airflow DAG (velib_elt, every 5 minutes)
├── clickhouse/           → raw landing DDL (01_raw.sql), applied on each deploy
├── terraform/            → Cloudflare R2 buckets + Pages project (README)
├── Dockerfile.app        → Streamlit dashboard image (listens on $PORT)
├── pyproject.toml
└── .env.example          → local dev environment (copy to .env, never commit)
```

## Raw landing format

The S3 envelope written by `src/load/s3.py`:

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
`clickhouse/01_raw.sql`, which the platform applies on each new commit:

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

## Deployment (data platform)

The NixOS module does everything the project needs; nothing to run by hand:

- clones this repo to `/srv/data/projects/velib` and pulls `main` every 2 minutes,
- links `dags/` into the Airflow DAG folder (`velib_elt`, every 5 minutes),
- creates the buckets `velib-raw-data` and `velib-public-data` in Garage,
- applies `clickhouse/*.sql` and rebuilds the dashboard on each new commit,
- writes the env to `/srv/data/env/velib.env` and serves the dashboard on
  `velib.data.alt144.net`.

Pushing to `main` deploys. Python packages for the Airflow tasks are listed in
the project entry (`hosts/data/projects.nix`), next to the env.

## Environment

| Variable | Purpose |
|---|---|
| `S3_ENDPOINT_URL`, `S3_ACCESS_KEY`, `S3_SECRET_KEY` | S3 endpoint and key (Garage on the platform, or R2) |
| `S3_BUCKET_RAW` / `S3_BUCKET_PUB` | Bucket names |
| `VELIB_CH_HOST` / `PORT` / `USER` / `PASSWORD` / `DB` | ClickHouse connection; `VELIB_CH_DB=raw_velib` |
| `VELIB_API_BASE_URL` | Public opendata endpoint |
| `VELIB_API_URL`, `VELIB_EMAIL`, `VELIB_PASSWORD`, `VELIB_BASIC_USER`, `VELIB_BASIC_PASSWORD` | Authenticated mobile API (optional; `station_details` is skipped when empty). On the platform they go in `/var/lib/data-platform/velib.env` |
| `MANIFEST_PATH` | Extract to load handoff file (set by the DAG) |

## Why BashOperator

The DAG (`dags/velib_dag.py`) runs three `BashOperator` tasks:
`extract_and_upload_s3` (`python -m src.pipeline extract`),
`load_clickhouse_raw` (`python -m src.pipeline load`) and `dbt_build`
(`dbt build`), straight from the synced checkout with the project env loaded.
No docker socket, no DockerOperator, one scheduler, and the code that runs is
exactly the commit checked out. The extract to load handoff is a JSON manifest
in `/srv/data/state/velib`, so a failed extract never triggers a load and the
upstream APIs are hit once per run. dbt writes `target/` and `logs/` there too,
since the checkout is read-only for Airflow.

## Running locally

```bash
uv sync
export $(grep -v '^#' .env | xargs)   # or load with python-dotenv
python -m src.pipeline                # full run against a ClickHouse + S3 endpoint
```

## Terraform (Cloudflare)

`terraform/` provisions the two R2 buckets (`RAW` and `Pub`) and the
Cloudflare Pages project, with the provider pinned (`cloudflare ~> 4.0`).
See [terraform/README.md](terraform/README.md) for the resource list, the
mapping to the env variables, and usage. `terraform.tfvars` and
`*.tfstate` stay out of git.

## Security

Secrets never live in the repository: `.env`, `*.tfvars` and the terraform
state are gitignored. On the platform, ClickHouse and S3 credentials are
generated on the machine and injected through the project env file.

## Quality

```bash
uv run pytest
uv run sqlfluff lint src/transform/
cd src/transform && uv run dbt test
```

## License and usage

Educational and demonstrative project. Velib Metropole data is released
under an open license by the operator.

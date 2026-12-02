# terraform/ (Cloudflare)

Infrastructure for the Velib data platform outside the data machine: two
Cloudflare R2 buckets (object storage) and a Cloudflare Pages project
(dashboard front end). The self-hosted compute stack (ClickHouse, Airflow,
MinIO, dbt) stays on the data machine VM and is defined in the root
`docker-compose.yml`; this folder only covers the Cloudflare side.

## Resources

| File | Content |
|---|---|
| `main.tf` | Cloudflare provider (api_token + account_id). |
| `versions.tf` | Terraform >= 1.5, provider `cloudflare/cloudflare` pinned to `~> 4.0`. |
| `variables.tf` | Inputs: account id, api token, bucket and Pages settings. |
| `r2.tf` | `cloudflare_r2_bucket.raw` and `cloudflare_r2_bucket.pub`. |
| `pages.tf` | `cloudflare_pages_project.velib_dashboard` with build config and deployment env vars. |
| `outputs.tf` | Bucket names/endpoints and the Pages production URL. |

### R2 buckets

- `velib-raw-data` (var `r2_bucket_raw`): landing zone for the raw JSONL
  envelopes written by the pipeline (bucket `RAW` in the MinIO dev stack).
- `velib-public-data` (var `r2_bucket_pub`): published and exported
  artifacts (bucket `Pub` in MinIO dev).

Both buckets are private by default. To serve the `Pub` bucket over HTTPS,
attach a custom domain (R2 custom domains) or a Worker; this is intentionally
out of scope here.

### Cloudflare Pages project

`velib-pipeline-dashboard` is provisioned with placeholder build settings so
the project exists and can be wired to a repository without editing Terraform
for the dashboard deployment. The production deployment gets the S3
endpoint, the Pub bucket name, and the ClickHouse connection variables as
placeholders; fill them with real values per environment.

## Mapping to the runtime

| Terraform (prod) | docker compose (dev) | Runtime variable |
|---|---|---|
| `cloudflare_r2_bucket.raw` | MinIO bucket `RAW` | `S3_BUCKET_RAW` |
| `cloudflare_r2_bucket.pub` | MinIO bucket `Pub` | `S3_BUCKET_PUB` |
| R2 S3 endpoint per account | `http://minio:9000` | `S3_ENDPOINT_URL` |
| R2 S3 API token (dashboard) | `MINIO_ROOT_USER/PASSWORD` | `S3_ACCESS_KEY` / `S3_SECRET_KEY` |

The pipeline code is identical in both modes: it only reads the S3
variables. To switch the data machine to R2, set `S3_ENDPOINT_URL` to
`https://<account-id>.r2.cloudflarestorage.com` and put the R2 S3 API token
credentials in `S3_ACCESS_KEY` / `S3_SECRET_KEY`.

## Usage

```bash
cd terraform
cp terraform.tfvars.example terraform.tfvars   # fill placeholders
terraform init
terraform plan
terraform apply
terraform output
```

State is kept locally by default (`terraform.tfstate`). For a shared state
backend, add a `backend` block to `main.tf` (for example S3-compatible or
HTTP); keep `*.tfstate` out of git.

## Secrets hygiene

- `terraform.tfvars` and `*.tfstate` are gitignored (see the root
  `.gitignore`).
- The API token needs `Account > R2 Admin` and `Account > Pages Edit`
  permissions; scope it to the account and rotate it in the Cloudflare
  dashboard.
- R2 S3 API token ids and secrets never live in this repository; they are
  set in the machine `.env` after provisioning.

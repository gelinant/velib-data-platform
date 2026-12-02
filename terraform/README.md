# terraform/ (Cloudflare)

Infrastructure for the Velib data platform outside the data machine: two
Cloudflare R2 buckets (object storage) and a Cloudflare Pages project
(dashboard front end). The self-hosted stack (ClickHouse, Airflow, Garage,
dbt) runs on the data machine, defined in the antoine/infra NixOS module;
this folder only covers the Cloudflare side.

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
  envelopes written by the pipeline (same bucket name in Garage on the data machine).
- `velib-public-data` (var `r2_bucket_pub`): published and exported
  artifacts (same name in Garage).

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

| Terraform (R2) | Data machine (Garage) | Runtime variable |
|---|---|---|
| `cloudflare_r2_bucket.raw` | bucket `velib-raw-data` | `S3_BUCKET_RAW` |
| `cloudflare_r2_bucket.pub` | bucket `velib-public-data` | `S3_BUCKET_PUB` |
| R2 S3 endpoint per account | `http://127.0.0.1:3900` | `S3_ENDPOINT_URL` |
| R2 S3 API token (dashboard) | platform key `platform` | `S3_ACCESS_KEY` / `S3_SECRET_KEY` |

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

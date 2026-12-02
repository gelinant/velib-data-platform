# R2 object storage: one bucket per role.
# RAW is the landing zone for raw JSONL envelopes (the self-hosted stack
# uses MinIO buckets of the same names in dev). PUB holds published and
# exported artifacts served to the dashboard or to external consumers.

resource "cloudflare_r2_bucket" "raw" {
  account_id = var.cloudflare_account_id
  name       = var.r2_bucket_raw
  location   = var.r2_location
}

resource "cloudflare_r2_bucket" "pub" {
  account_id = var.cloudflare_account_id
  name       = var.r2_bucket_pub
  location   = var.r2_location
}

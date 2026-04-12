output "tfstate_bucket_name" {
  description = "Name of the GCS bucket for Terraform remote state"
  value       = google_storage_bucket.tfstate.name
}

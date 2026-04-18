output "raw_data_bucket" {
  description = "GCS bucket for raw Velib data"
  value       = google_storage_bucket.raw_data.name
}

output "bigquery_datasets" {
  description = "BigQuery dataset IDs"
  value = {
    raw       = google_bigquery_dataset.raw.dataset_id
    staging   = google_bigquery_dataset.staging.dataset_id
    mart      = google_bigquery_dataset.mart.dataset_id
    analytics = google_bigquery_dataset.analytics.dataset_id
  }
}

output "cloud_run_jobs" {
  description = "Cloud Run Job names"
  value = {
    extract = google_cloud_run_v2_job.extract.name
    dbt     = google_cloud_run_v2_job.dbt.name
  }
}

output "workflow_name" {
  description = "Cloud Workflows workflow name"
  value       = google_workflows_workflow.elt_pipeline.name
}

output "docker_image" {
  description = "Docker image URI for the pipeline"
  value       = local.image
}

output "artifact_registry_repository" {
  description = "Artifact Registry repository URL"
  value       = "${var.region}-docker.pkg.dev/${var.project_id}/${google_artifact_registry_repository.docker.repository_id}"
}

output "dashboard_url" {
  description = "Public URL of the Streamlit dashboard"
  value       = google_cloud_run_v2_service.streamlit.uri
}

output "dashboard_image" {
  description = "Docker image URI for the Streamlit app"
  value       = local.app_image
}

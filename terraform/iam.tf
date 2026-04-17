# Service account for Cloud Run Jobs (extract + dbt)
resource "google_service_account" "pipeline" {
  account_id   = "velib-pipeline"
  display_name = "Velib Pipeline"
  description  = "Service account for extraction and dbt Cloud Run Jobs"
}

# Service account for Cloud Workflows + Cloud Scheduler
resource "google_service_account" "orchestrator" {
  account_id   = "velib-orchestrator"
  display_name = "Velib Orchestrator"
  description  = "Service account for Cloud Workflows and Cloud Scheduler"
}

# --- Pipeline SA permissions ---

# GCS: read/write raw data bucket
resource "google_storage_bucket_iam_member" "pipeline_raw_data" {
  bucket = google_storage_bucket.raw_data.name
  role   = "roles/storage.objectAdmin"
  member = "serviceAccount:${google_service_account.pipeline.email}"
}

# BigQuery: data editor on all datasets
resource "google_bigquery_dataset_iam_member" "pipeline_raw" {
  dataset_id = google_bigquery_dataset.raw.dataset_id
  role       = "roles/bigquery.dataEditor"
  member     = "serviceAccount:${google_service_account.pipeline.email}"
}

resource "google_bigquery_dataset_iam_member" "pipeline_staging" {
  dataset_id = google_bigquery_dataset.staging.dataset_id
  role       = "roles/bigquery.dataEditor"
  member     = "serviceAccount:${google_service_account.pipeline.email}"
}

resource "google_bigquery_dataset_iam_member" "pipeline_intermediate" {
  dataset_id = google_bigquery_dataset.intermediate.dataset_id
  role       = "roles/bigquery.dataEditor"
  member     = "serviceAccount:${google_service_account.pipeline.email}"
}

resource "google_bigquery_dataset_iam_member" "pipeline_mart" {
  dataset_id = google_bigquery_dataset.mart.dataset_id
  role       = "roles/bigquery.dataEditor"
  member     = "serviceAccount:${google_service_account.pipeline.email}"
}

resource "google_bigquery_dataset_iam_member" "pipeline_analytics" {
  dataset_id = google_bigquery_dataset.analytics.dataset_id
  role       = "roles/bigquery.dataEditor"
  member     = "serviceAccount:${google_service_account.pipeline.email}"
}

# BigQuery: job user (needed to run queries)
resource "google_project_iam_member" "pipeline_bq_job_user" {
  project = var.project_id
  role    = "roles/bigquery.jobUser"
  member  = "serviceAccount:${google_service_account.pipeline.email}"
}

# --- Orchestrator SA permissions ---

# Invoke Cloud Run Jobs
resource "google_project_iam_member" "orchestrator_run_invoker" {
  project = var.project_id
  role    = "roles/run.invoker"
  member  = "serviceAccount:${google_service_account.orchestrator.email}"
}

# Poll Cloud Run Job operations (needed by Workflows to wait for job completion)
resource "google_project_iam_member" "orchestrator_run_viewer" {
  project = var.project_id
  role    = "roles/run.viewer"
  member  = "serviceAccount:${google_service_account.orchestrator.email}"
}

# Execute Cloud Workflows
resource "google_project_iam_member" "orchestrator_workflows_invoker" {
  project = var.project_id
  role    = "roles/workflows.invoker"
  member  = "serviceAccount:${google_service_account.orchestrator.email}"
}

# --- CI/CD SA ---

resource "google_service_account" "ci" {
  account_id   = "velib-ci"
  display_name = "Velib CI/CD"
  description  = "Service account for Forgejo CI/CD pipeline"
}

# Push Docker images to Artifact Registry
resource "google_artifact_registry_repository_iam_member" "ci_writer" {
  repository = google_artifact_registry_repository.docker.name
  location   = var.region
  role       = "roles/artifactregistry.writer"
  member     = "serviceAccount:${google_service_account.ci.email}"
}

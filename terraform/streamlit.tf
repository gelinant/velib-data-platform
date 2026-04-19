locals {
  app_image = "${var.region}-docker.pkg.dev/${var.project_id}/${google_artifact_registry_repository.docker.repository_id}/velib-app:latest"
}

resource "google_service_account" "streamlit" {
  account_id   = "velib-streamlit"
  display_name = "Velib Streamlit"
  description  = "Service account for the Streamlit dashboard (read-only BigQuery access)"
}

resource "google_bigquery_dataset_iam_member" "streamlit_staging" {
  dataset_id = google_bigquery_dataset.staging.dataset_id
  role       = "roles/bigquery.dataViewer"
  member     = "serviceAccount:${google_service_account.streamlit.email}"
}

resource "google_bigquery_dataset_iam_member" "streamlit_mart" {
  dataset_id = google_bigquery_dataset.mart.dataset_id
  role       = "roles/bigquery.dataViewer"
  member     = "serviceAccount:${google_service_account.streamlit.email}"
}

resource "google_bigquery_dataset_iam_member" "streamlit_analytics" {
  dataset_id = google_bigquery_dataset.analytics.dataset_id
  role       = "roles/bigquery.dataViewer"
  member     = "serviceAccount:${google_service_account.streamlit.email}"
}

resource "google_project_iam_member" "streamlit_bq_job_user" {
  project = var.project_id
  role    = "roles/bigquery.jobUser"
  member  = "serviceAccount:${google_service_account.streamlit.email}"
}

resource "google_cloud_run_v2_service" "streamlit" {
  name     = "velib-dashboard"
  location = var.region

  template {
    scaling {
      min_instance_count = 0
      max_instance_count = 2
    }

    containers {
      image = local.app_image

      env {
        name  = "GCP_PROJECT"
        value = var.project_id
      }

      resources {
        limits = {
          cpu    = "1"
          memory = "512Mi"
        }
      }

      startup_probe {
        http_get {
          path = "/_stcore/health"
        }
        initial_delay_seconds = 5
        period_seconds        = 10
        failure_threshold     = 3
      }
    }

    max_instance_request_concurrency = 80
    service_account                  = google_service_account.streamlit.email
  }

  depends_on = [google_project_service.apis]
}

resource "google_cloud_run_v2_service_iam_member" "streamlit_public" {
  name     = google_cloud_run_v2_service.streamlit.name
  location = var.region
  role     = "roles/run.invoker"
  member   = "allUsers"
}

resource "google_artifact_registry_repository" "docker" {
  repository_id = "velib-platform"
  location      = var.region
  format        = "DOCKER"
  description   = "Docker images for the Velib data platform"

  labels = {
    env = var.environment
  }

  depends_on = [google_project_service.apis]
}

locals {
  image = "${var.region}-docker.pkg.dev/${var.project_id}/${google_artifact_registry_repository.docker.repository_id}/velib-pipeline:latest"
}

# Cloud Run Job: extraction
resource "google_cloud_run_v2_job" "extract" {
  name     = "velib-extract"
  location = var.region

  template {
    template {
      containers {
        image   = local.image
        command = ["python", "-m", "src.pipeline"]

        env {
          name  = "GCP_PROJECT"
          value = var.project_id
        }
        env {
          name  = "RAW_BUCKET_NAME"
          value = google_storage_bucket.raw_data.name
        }
        env {
          name  = "BQ_DATASET_RAW"
          value = google_bigquery_dataset.raw.dataset_id
        }
        env {
          name  = "VELIB_API_BASE_URL"
          value = var.velib_api_base_url
        }
        dynamic "env" {
          for_each = local.velib_secrets
          content {
            name = env.value
            value_source {
              secret_key_ref {
                secret  = google_secret_manager_secret.velib[env.key].secret_id
                version = "latest"
              }
            }
          }
        }

        resources {
          limits = {
            cpu    = "1"
            memory = "512Mi"
          }
        }
      }

      service_account = google_service_account.pipeline.email
      timeout         = "120s"
      max_retries     = 0
    }
  }

  depends_on = [
    google_project_service.apis,
    google_secret_manager_secret_iam_member.pipeline_velib,
  ]
}

# Cloud Run Job: dbt transformations
resource "google_cloud_run_v2_job" "dbt" {
  name     = "velib-dbt"
  location = var.region

  template {
    template {
      containers {
        image   = local.image
        command = ["dbt", "build", "--exclude", "tag:daily", "--project-dir", "src/transform", "--profiles-dir", "src/transform"]

        env {
          name  = "GCP_PROJECT"
          value = var.project_id
        }
        env {
          name  = "BQ_LOCATION"
          value = var.region
        }
        env {
          name  = "BQ_DATASET_RAW"
          value = google_bigquery_dataset.raw.dataset_id
        }
        env {
          name  = "BQ_DATASET_STAGING"
          value = google_bigquery_dataset.staging.dataset_id
        }
        env {
          name  = "BQ_DATASET_MART"
          value = google_bigquery_dataset.mart.dataset_id
        }

        resources {
          limits = {
            cpu    = "1"
            memory = "512Mi"
          }
        }
      }

      service_account = google_service_account.pipeline.email
      timeout         = "300s"
      max_retries     = 0
    }
  }

  depends_on = [google_project_service.apis]
}

# Cloud Run Job: dbt daily aggregates (tag:daily)
resource "google_cloud_run_v2_job" "dbt_daily" {
  name     = "velib-dbt-daily"
  location = var.region

  template {
    template {
      containers {
        image   = local.image
        command = ["dbt", "build", "--select", "tag:daily", "--project-dir", "src/transform", "--profiles-dir", "src/transform"]

        env {
          name  = "GCP_PROJECT"
          value = var.project_id
        }
        env {
          name  = "BQ_LOCATION"
          value = var.region
        }
        env {
          name  = "BQ_DATASET_RAW"
          value = google_bigquery_dataset.raw.dataset_id
        }
        env {
          name  = "BQ_DATASET_STAGING"
          value = google_bigquery_dataset.staging.dataset_id
        }
        env {
          name  = "BQ_DATASET_MART"
          value = google_bigquery_dataset.mart.dataset_id
        }

        resources {
          limits = {
            cpu    = "1"
            memory = "512Mi"
          }
        }
      }

      service_account = google_service_account.pipeline.email
      timeout         = "300s"
      max_retries     = 0
    }
  }

  depends_on = [google_project_service.apis]
}

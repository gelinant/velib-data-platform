resource "google_cloud_scheduler_job" "elt_trigger" {
  name      = "velib-elt-trigger"
  region    = var.region
  schedule  = var.scheduler_cron
  time_zone = var.scheduler_timezone

  http_target {
    uri         = "https://workflowexecutions.googleapis.com/v1/${google_workflows_workflow.elt_pipeline.id}/executions"
    http_method = "POST"
    body        = base64encode("{}")

    oauth_token {
      service_account_email = google_service_account.orchestrator.email
      scope                 = "https://www.googleapis.com/auth/cloud-platform"
    }
  }

  depends_on = [google_project_service.apis]
}

resource "google_cloud_scheduler_job" "dbt_daily_trigger" {
  name      = "velib-dbt-daily-trigger"
  region    = var.region
  schedule  = "0 6,18 * * *"
  time_zone = var.scheduler_timezone

  http_target {
    uri         = "https://workflowexecutions.googleapis.com/v1/${google_workflows_workflow.dbt_daily.id}/executions"
    http_method = "POST"
    body        = base64encode("{}")

    oauth_token {
      service_account_email = google_service_account.orchestrator.email
      scope                 = "https://www.googleapis.com/auth/cloud-platform"
    }
  }

  depends_on = [google_project_service.apis]
}

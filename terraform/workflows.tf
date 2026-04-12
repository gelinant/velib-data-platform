resource "google_workflows_workflow" "elt_pipeline" {
  name            = "velib-elt-pipeline"
  region          = var.region
  description     = "Velib ELT pipeline: extract from API then run dbt transformations"
  service_account = google_service_account.orchestrator.id

  source_contents = yamlencode({
    main = {
      steps = [
        {
          extract = {
            call = "googleapis.run.v2.projects.locations.jobs.run"
            args = {
              name = google_cloud_run_v2_job.extract.id
            }
            result = "extract_result"
          }
        },
        {
          transform = {
            call = "googleapis.run.v2.projects.locations.jobs.run"
            args = {
              name = google_cloud_run_v2_job.dbt.id
            }
            result = "transform_result"
          }
        },
        {
          return_result = {
            return = {
              extract  = "$${extract_result}"
              transform = "$${transform_result}"
            }
          }
        },
      ]
    }
  })

  depends_on = [google_project_service.apis]
}

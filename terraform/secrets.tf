locals {
  velib_secrets = {
    velib-email          = "VELIB_EMAIL"
    velib-password       = "VELIB_PASSWORD"
    velib-basic-user     = "VELIB_BASIC_USER"
    velib-basic-password = "VELIB_BASIC_PASSWORD"
  }
}

resource "google_secret_manager_secret" "velib" {
  for_each  = local.velib_secrets
  secret_id = each.key

  replication {
    auto {}
  }

  depends_on = [google_project_service.apis]
}

resource "google_secret_manager_secret_iam_member" "pipeline_velib" {
  for_each  = local.velib_secrets
  secret_id = google_secret_manager_secret.velib[each.key].id
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:${google_service_account.pipeline.email}"
}

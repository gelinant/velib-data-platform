# Cloudflare Pages project for the Streamlit dashboard front end.
# The project is provisioned with placeholder build settings; wire the
# actual repository and build command to your dashboard deployment.

resource "cloudflare_pages_project" "velib_dashboard" {
  account_id        = var.cloudflare_account_id
  name              = var.pages_project_name
  production_branch = var.pages_production_branch

  build_config {
    build_command   = "" # e.g. "streamlit run src/app/main.py" or a static export script
    destination_dir = "" # e.g. "dist"
  }

  source {
    type = "github"
    config {
      owner             = var.pages_github_owner
      repo_name         = var.pages_github_repo
      production_branch = var.pages_production_branch
    }
  }

  deployment_configs {
    production {
      env_vars = {
        S3_ENDPOINT_URL = { value = "https://<account-id>.r2.cloudflarestorage.com" }
        S3_BUCKET_PUB   = { value = var.r2_bucket_pub }
        # VELIB_CH_HOST etc. point at a publicly reachable ClickHouse
        # endpoint or a read proxy; fill them per environment.
        VELIB_CH_HOST = { value = "" }
        VELIB_CH_PORT = { value = "443" }
        VELIB_CH_USER = { value = "" }
        VELIB_CH_PASSWORD = { value = "" }
        VELIB_CH_DB   = { value = "raw_velib" }
      }
    }
  }
}

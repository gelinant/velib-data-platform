resource "google_bigquery_dataset" "raw" {
  dataset_id = "raw_velib"
  location   = var.region

  labels = {
    env = var.environment
  }
}

resource "google_bigquery_dataset" "staging" {
  dataset_id = "staging_velib"
  location   = var.region

  labels = {
    env = var.environment
  }
}

resource "google_bigquery_dataset" "intermediate" {
  dataset_id = "intermediate_velib"
  location   = var.region

  labels = {
    env = var.environment
  }
}

resource "google_bigquery_dataset" "mart" {
  dataset_id = "mart_velib"
  location   = var.region

  labels = {
    env = var.environment
  }
}

resource "google_bigquery_dataset" "analytics" {
  dataset_id = "analytics_velib"
  location   = var.region

  labels = {
    env = var.environment
  }
}

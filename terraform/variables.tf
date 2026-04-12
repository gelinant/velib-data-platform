variable "project_id" {
  description = "GCP project ID"
  type        = string
}

variable "region" {
  description = "GCP region"
  type        = string
  default     = "europe-west1"
}

variable "environment" {
  description = "Environment name (dev, staging, prod)"
  type        = string
  default     = "dev"
}

variable "velib_api_base_url" {
  description = "Base URL for the Velib Metropole OpenData API"
  type        = string
  default     = "https://velib-metropole-opendata.smovengo.cloud/opendata/Velib_Metropole"
}

variable "scheduler_cron" {
  description = "Cron expression for the ELT pipeline schedule"
  type        = string
  default     = "*/10 * * * *"
}

variable "scheduler_timezone" {
  description = "Timezone for the Cloud Scheduler job"
  type        = string
  default     = "Europe/Paris"
}

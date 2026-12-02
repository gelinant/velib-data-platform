variable "cloudflare_account_id" {
  description = "Cloudflare account ID that owns the R2 buckets and the Pages project"
  type        = string
}

variable "cloudflare_api_token" {
  description = "Cloudflare API token with R2 admin and Pages edit permissions"
  type        = string
  sensitive   = true
}

variable "r2_bucket_raw" {
  description = "Name of the R2 bucket landing raw JSONL envelopes"
  type        = string
  default     = "velib-raw-data"
}

variable "r2_bucket_pub" {
  description = "Name of the R2 bucket holding published/exported artifacts"
  type        = string
  default     = "velib-public-data"
}

variable "r2_location" {
  description = "R2 bucket location (WEUR, ENAM, EEUR, APAC)"
  type        = string
  default     = "WEUR"
}

variable "pages_project_name" {
  description = "Cloudflare Pages project name for the dashboard"
  type        = string
  default     = "velib-dashboard"
}

variable "pages_production_branch" {
  description = "Git branch deployed to production by Pages"
  type        = string
  default     = "main"
}

variable "pages_github_owner" {
  description = "GitHub owner of the Pages source repository (empty to skip source config)"
  type        = string
  default     = ""
}

variable "pages_github_repo" {
  description = "GitHub repository name of the Pages source"
  type        = string
  default     = ""
}

output "r2_bucket_raw" {
  description = "Name and endpoint of the RAW bucket"
  value = {
    name     = cloudflare_r2_bucket.raw.name
    endpoint = "s3://${cloudflare_r2_bucket.raw.name}"
  }
}

output "r2_bucket_pub" {
  description = "Name and endpoint of the PUB bucket"
  value = {
    name     = cloudflare_r2_bucket.pub.name
    endpoint = "s3://${cloudflare_r2_bucket.pub.name}"
  }
}

output "pages_project" {
  description = "Cloudflare Pages project name and production URL"
  value = {
    name          = cloudflare_pages_project.velib_dashboard.name
    production_url = cloudflare_pages_project.velib_dashboard.subdomain
  }
}

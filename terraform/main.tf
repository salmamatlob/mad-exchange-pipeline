locals {
  cfg = yamldecode(file(var.config_path))
}

provider "google" {
  project = local.cfg.project_id
  region  = local.cfg.region
}

# APIs the pipeline needs (kept enabled on destroy so other things in the project don't break)
resource "google_project_service" "apis" {
  for_each           = toset(["storage.googleapis.com", "bigquery.googleapis.com"])
  service            = each.value
  disable_on_destroy = false
}

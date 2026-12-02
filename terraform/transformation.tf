# ---------- PART 2: TRANSFORM ----------
# dbt builds curated + marts + business-question views here
resource "google_bigquery_dataset" "dbt" {
  dataset_id                 = local.cfg.dbt_dataset
  location                   = local.cfg.region
  description                = "dbt models: curated layer, star schema, business questions"
  delete_contents_on_destroy = true
  depends_on                 = [google_project_service.apis]
}

# SCD Type 2 history (dbt snapshots)
resource "google_bigquery_dataset" "snapshots" {
  dataset_id                 = local.cfg.snapshot_dataset
  location                   = local.cfg.region
  description                = "dbt snapshots (SCD Type 2)"
  delete_contents_on_destroy = true
  depends_on                 = [google_project_service.apis]
}

# Orchestration: Airflow runs locally in Docker (transformation/docker-compose.yml) instead of
# Cloud Composer, which is billed every hour even when idle. See README "Limitations".

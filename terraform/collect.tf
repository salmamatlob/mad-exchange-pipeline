# ---------- PART 1: COLLECT ----------

# Landing bucket: one JSON file per endpoint per publication day per content version = history
resource "google_storage_bucket" "landing" {
  name                        = local.cfg.bucket_name
  location                    = local.cfg.region
  uniform_bucket_level_access = true
  force_destroy               = true # lets `terraform destroy` clean up after the demo
  depends_on                  = [google_project_service.apis]
}

resource "google_bigquery_dataset" "raw" {
  dataset_id                 = local.cfg.raw_dataset
  location                   = local.cfg.region
  description                = "Landing layer: Bank Al-Maghrib exchange rates as received"
  delete_contents_on_destroy = true
  depends_on                 = [google_project_service.apis]
}

# Raw/landing table, partitioned by publication day (cheap scans, easy idempotent reloads)
resource "google_bigquery_table" "raw_exchange_rates" {
  dataset_id          = google_bigquery_dataset.raw.dataset_id
  table_id            = local.cfg.raw_table
  deletion_protection = false

  time_partitioning {
    type  = "DAY"
    field = "rate_date"
  }

  schema = jsonencode([
    { name = "endpoint", type = "STRING", mode = "REQUIRED", description = "CoursBBE (banknotes) or CoursVirement (transfers)" },
    { name = "lib_devise", type = "STRING", mode = "REQUIRED", description = "Currency code, e.g. EUR" },
    { name = "unite_devise", type = "INT64", mode = "NULLABLE", description = "Number of units the rate is quoted for (1, 10 or 100)" },
    { name = "achat_clientele", type = "FLOAT64", mode = "NULLABLE", description = "Banknotes: price the bank pays (MAD)" },
    { name = "vente_clientele", type = "FLOAT64", mode = "NULLABLE", description = "Banknotes: price the bank sells at (MAD)" },
    { name = "moyen", type = "FLOAT64", mode = "NULLABLE", description = "Transfers: mid rate (MAD)" },
    { name = "rate_ts", type = "DATETIME", mode = "NULLABLE", description = "Publication timestamp from the API (local time)" },
    { name = "rate_date", type = "DATE", mode = "REQUIRED", description = "Publication day" },
    { name = "source_file", type = "STRING", mode = "NULLABLE", description = "gs:// path of the landed JSON" },
    { name = "ingested_at", type = "TIMESTAMP", mode = "REQUIRED", description = "When the collector loaded the row (UTC)" },
  ])
}

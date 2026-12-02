output "landing_bucket" {
  value = "gs://${google_storage_bucket.landing.name}"
}
output "raw_table" {
  value = "${local.cfg.project_id}.${google_bigquery_dataset.raw.dataset_id}.${google_bigquery_table.raw_exchange_rates.table_id}"
}
output "dbt_dataset" {
  value = google_bigquery_dataset.dbt.dataset_id
}
output "snapshot_dataset" {
  value = google_bigquery_dataset.snapshots.dataset_id
}

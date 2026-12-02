# Capstone – Salma Matlob – MAD Exchange Pipeline 🇲🇦

**GitHub repo:** https://github.com/salmamatlob/mad-exchange-pipeline

## Data source
Official exchange rates of the Moroccan dirham, published every business day by **Bank Al-Maghrib** (central bank of Morocco) through its free public API: `CoursBBE` (banknote buy/sell prices) and `CoursVirement` (transfer mid rate). Chosen because it is official and legal, stable, rich enough for a star schema (currency × rate type × day) and changes every business day (real SCD2 history), and because it is a Moroccan topic.

## Architecture
Bank Al-Maghrib API → `collect/main.py` (hash-and-compare, 1 JSON file per new version in GCS) → BigQuery `mad_raw.exchange_rates` (partitioned) → dbt: `cur_exchange_rates` → `fact_exchange_rates` (grain: currency × rate type × day, incremental) + `dim_currency`, `dim_rate_type`, `dim_date` + SCD2 snapshot `snap_currency_transfer_rate` + 30 tests (incl. 2 singular tests and source freshness).
Orchestration: Airflow DAG `collect >> freshness >> snapshot >> dbt build`. Infrastructure: Terraform (bucket, 3 datasets, raw table), all names from one shared `pipeline.yaml`.
Full diagram in the repo README.

## Business questions answered
1. How did the dirham move against EUR and USD, day by day?
2. Which currency has the widest margin between sell and buy price at the exchange counter?
3. Which currencies were the most volatile against the dirham?
4. How much more does foreign cash cost than the official transfer rate?

## Proof
![Green DAG run](airflow_dag_green.png)
![Marts in BigQuery](bigquery_marts.png)

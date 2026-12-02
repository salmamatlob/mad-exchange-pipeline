# MAD Exchange Pipeline 🇲🇦 – Capstone, Data Maroc Bootcamps

End-to-end pipeline on the **official exchange rates of the Moroccan dirham (MAD)** published every business day by **Bank Al-Maghrib**, Morocco's central bank.

**Bank Al-Maghrib API → Cloud Storage (landing) → BigQuery raw → dbt (curated → star schema + SCD2 snapshot + tests + business questions)**, orchestrated by **Airflow**, all cloud resources provisioned by **Terraform**.

Author: Salma Matlob

## 1. Data source and why

| | |
|---|---|
| Source | Bank Al-Maghrib developer portal – product *Marché des changes*, API *Cours de change v1* |
| Endpoints | `CoursBBE` (foreign **banknotes**: buy + sell price at the counter, 13 currencies) and `CoursVirement` (**transfer** mid rate, 30 currencies) |
| Access | official public REST API, free subscription key (sent in the `Ocp-Apim-Subscription-Key` header) |

Why this source:
- **legal and polite**: an official API made to be consumed, no scraping;
- **stable**: run by the central bank;
- **rich enough for a star schema**: currencies × rate types (banknote buy / sell, transfer mid) × days;
- **changes over time**: new rates every business day → the SCD2 snapshot gets new versions daily;
- **relevant**: a Moroccan topic, useful for travellers, importers and Moroccans abroad.

## 2. Architecture

```mermaid
flowchart LR
    API["Bank Al-Maghrib API<br/>CoursBBE + CoursVirement"] -->|collect/main.py| GCS[("GCS landing bucket<br/>bam/&lt;endpoint&gt;/rate_date=&lt;day&gt;/&lt;hash&gt;.json")]
    GCS --> RAW[("BigQuery mad_raw.exchange_rates<br/>partitioned by rate_date")]
    RAW -->|dbt| CUR["curated<br/>cur_exchange_rates"]
    CUR --> FACT["fact_exchange_rates<br/>(incremental)"]
    CUR --> DIMS["dim_currency · dim_rate_type · dim_date"]
    CUR --> SNAP[("mad_snapshots<br/>snap_currency_transfer_rate (SCD2)")]
    FACT --> BQ["4 business-question views"]
    DIMS --> BQ
    AF{{"Airflow DAG<br/>collect → freshness → snapshot → build"}} -.-> API
    TF{{"Terraform<br/>bucket + 3 datasets + raw table"}} -.-> GCS
```

`collect/config/pipeline.yaml` is the **single source of truth** (project, region, bucket, datasets, table, API endpoints). It is read by Terraform (`yamldecode`), by the collector, and by `transformation/run_dbt.py` (which passes the values to dbt as env vars). Nothing is hardcoded twice.

## 3. Collect (Part 1)

`collect/main.py` calls both endpoints for the last N days (default 10, weekends skipped).

**Idempotent / incremental (hash-and-compare):**
1. the payload of each *(endpoint, publication day)* is hashed (sha256);
2. it is landed as `gs://<bucket>/bam/<endpoint>/rate_date=<day>/<hash>.json` → **one file per new version = history**;
3. if that exact file already exists, nothing changed → **skipped** (no upload, no BigQuery job);
4. otherwise the BigQuery rows of that *(endpoint, day)* are **replaced** (DELETE + load) → re-runs never duplicate rows.

## 4. Transform (Part 2, dbt on BigQuery)

| Layer | Models |
|---|---|
| **Curated** | `cur_exchange_rates`: unpivots the 2 endpoints into 3 rate types, **divides by `unite_devise`** (JPY, NOK, SEK, DKK, XOF… are quoted per 100, DZD per 10) so every rate is *MAD for 1 unit*; guards: 3-letter code, unit in (1, 10, 100, 1000), rate > 0; keeps the latest ingestion |
| **Star schema** | `fact_exchange_rates` – **grain: one currency × one rate type × one publication day** (incremental, merge on `rate_id`, reprocesses the last 7 days) · `dim_currency` (SCD1, enriched by a seed: name, country, region) · `dim_rate_type` · `dim_date` |
| **SCD Type 2** | `snap_currency_transfer_rate`: the current transfer rate of each currency, `strategy='check'` on `rate_mad_per_unit` → each new publication closes the old row and opens a new one |
| **Business questions** | see below |

### Business questions (`models/analyses/`)

1. **`bq1_eur_usd_daily_trend`** – How did the dirham move against EUR and USD, day by day?
2. **`bq2_banknote_counter_margin`** – At the exchange counter, which currency has the widest margin between sell and buy price on the latest day?
3. **`bq3_currency_volatility`** – Which currencies were the most volatile against the dirham?
4. **`bq4_cash_premium_vs_transfer`** – How much more does foreign cash cost than the official transfer rate?

### Tests (`dbt build` runs them all)
- `unique` + `not_null` on every key (`rate_id`, `currency_code`, `rate_type`, `date_day`, seeds);
- `relationships` from the fact to **each** dimension (currency, rate type, date);
- `accepted_values` on `rate_type`, `market`, `side`, `region`, `unite_devise`;
- **singular SQL tests**: `assert_banknote_sell_not_below_buy` (the bank never sells cheaper than it buys) and `assert_eur_rate_plausible` (1 EUR between 8 and 15 MAD → catches a unit bug);
- **source freshness** on `mad_raw.exchange_rates` (`ingested_at`: warn after 24 h, error after 96 h because of weekends).

## 5. Orchestration

`transformation/dags/mad_exchange_pipeline_dag.py`:
`collect >> dbt_source_freshness >> dbt_snapshot >> dbt_build`, every business day at 11:00 and 13:00 UTC (after the 08:30 and 12:30 publications).
Airflow runs **locally in Docker** (`transformation/docker-compose.yml`), dbt in its own virtualenv inside the image.

## 6. Infrastructure as code

`terraform/` (one root): enables the Storage and BigQuery APIs, creates the **landing bucket**, the datasets **`mad_raw`**, **`mad_dbt`**, **`mad_snapshots`** and the partitioned **raw table** with its schema. All names come from `pipeline.yaml`.
The only manual step: putting the real API key in `collect/.env` (a secret can't live in code).

## 7. How to deploy and run

Prerequisites: `gcloud` (logged in with `gcloud auth application-default login`), Terraform, Python 3.11+, Docker Desktop, a Bank Al-Maghrib API key.

```bash
# 1. infrastructure
cd terraform && terraform init && terraform apply && cd ..

# 2. secret
cp collect/.env.example collect/.env      # then paste your key in collect/.env

# 3. python env
python -m venv .venv && source .venv/Scripts/activate    # Windows Git Bash (Linux/Mac: .venv/bin/activate)
pip install -r collect/requirements.txt -r transformation/requirements-dbt.txt

# 4. collect (last 10 days) and transform
python collect/main.py
python transformation/run_dbt.py source freshness
python transformation/run_dbt.py snapshot
python transformation/run_dbt.py build

# 5. orchestration (Airflow UI on http://localhost:8090, user admin)
cd transformation && docker compose up -d --build
docker compose exec airflow cat /opt/airflow/standalone_admin_password.txt
```

Clean up after the demo: `cd terraform && terraform destroy` and `docker compose down`.

## 8. Honest limitations

- **Airflow runs locally, not on Cloud Composer**: Composer is billed every hour even when idle, too expensive for a student project. The DAG is the same and would run on Composer unchanged (only the mount paths would change).
- **The API key is a manual step** (`collect/.env`); in production it would live in Secret Manager.
- **No transaction volumes**: Bank Al-Maghrib publishes prices, not how much money was exchanged, so the questions are about prices, margins and volatility, not volumes.
- **Short history**: only what was collected (backfill of ~10 days + daily runs); the free API quota is not used for years of backfill.
- **Public holidays** in Morocco have no publication; they are simply missing days (the volatility compares consecutive publications).
- **DELETE + load** is not one atomic transaction; a crash between the two would leave a slice empty until the next run reloads it.

## 9. Security & cost

- No secret, `.env`, `terraform.tfvars` or `*.tfstate` is committed (see `.gitignore`).
- Costs: a few KB in Cloud Storage and BigQuery, inside the free tier. **Nothing billed while idle** (no Composer, no VM).

## 10. Bonus: AI assistant (Gemini + BigQuery)

`assistant/app.py` is a Streamlit chat: you ask a question in any language ("What is the euro rate today?"), **Gemini** (function calling) writes a SQL query, the app checks it and runs it on the **dbt marts in BigQuery**, then Gemini answers. Each answer shows the **SQL used**, so it can be verified.

**No hallucination by design:**
- strict instructions: every number/date must come from rows returned by BigQuery; no own knowledge, no forecasts, no financial advice;
- code guardrail: if an answer contains a number but BigQuery returned no rows in that turn, the answer is replaced by "data not available";
- read-only: only one `SELECT` on the `mad_dbt` dataset, max 100 MB scanned per question.

Run: `cp assistant/.env.example assistant/.env` (add a free Gemini key) → `pip install -r assistant/requirements.txt` → `streamlit run assistant/app.py`

![AI assistant](docs/ai_assistant.png)
![Guardrail: no invented forecast](docs/ai_assistant_guardrail.png)

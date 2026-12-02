"""MAD exchange-rate pipeline: COLLECT (Bank Al-Maghrib -> GCS -> BigQuery raw) then TRANSFORM (dbt).

Order: collect >> source_freshness >> snapshot >> dbt_build
Runs every business day at 11:00 UTC (Bank Al-Maghrib publishes banknote rates at 08:30
and transfer rates at 12:30 local time; a second run catches the afternoon publication).
"""
from datetime import datetime

from airflow import DAG
from airflow.operators.bash import BashOperator

REPO = "/opt/pipeline"                   # the repo is mounted here (docker-compose.yml)
DBT = f"python {REPO}/transformation/run_dbt.py"

with DAG(
    dag_id="mad_exchange_pipeline",
    schedule="0 11,13 * * 1-5",
    start_date=datetime(2026, 11, 1),
    catchup=False,
    max_active_runs=1,
    tags=["capstone", "bank-al-maghrib"],
) as dag:
    collect = BashOperator(
        task_id="collect",
        bash_command=f"python {REPO}/collect/main.py --days 5",
    )
    source_freshness = BashOperator(
        task_id="dbt_source_freshness",
        bash_command=f"{DBT} source freshness",
    )
    snapshot = BashOperator(
        task_id="dbt_snapshot",
        bash_command=f"{DBT} snapshot",
    )
    build = BashOperator(
        task_id="dbt_build",                # seeds + models + all tests, in dependency order
        bash_command=f"{DBT} build",
    )

    collect >> source_freshness >> snapshot >> build

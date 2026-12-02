FROM apache/airflow:2.9.3-python3.11
# collector deps in Airflow's own env (google libs are already in the image)
RUN pip install --no-cache-dir python-dotenv
# dbt in its OWN virtualenv, so its dependencies never clash with Airflow's
RUN python -m venv /home/airflow/dbt-venv \
 && /home/airflow/dbt-venv/bin/pip install --no-cache-dir "dbt-core==1.10.*" "dbt-bigquery==1.10.*"
ENV DBT_EXECUTABLE=/home/airflow/dbt-venv/bin/dbt

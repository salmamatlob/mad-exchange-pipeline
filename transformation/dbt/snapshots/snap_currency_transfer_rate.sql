{% snapshot snap_currency_transfer_rate %}
{{
    config(
      target_database=env_var('GCP_PROJECT_ID'),
      target_schema=env_var('SNAPSHOT_DATASET'),
      unique_key='currency_code',
      strategy='check',
      check_cols=['rate_mad_per_unit'],
    )
}}
-- SCD Type 2: the CURRENT transfer mid rate of each currency.
-- Every time Bank Al-Maghrib publishes a new rate, the old row is closed (dbt_valid_to)
-- and a new version is opened -> full history of each currency's official rate.
-- var('as_of') (default: no limit) lets you replay the history of a backfill:
--   run_dbt.py snapshot --vars "{as_of: '2026-11-27'}"   then   run_dbt.py snapshot
select currency_code, rate_date as published_on, rate_mad_per_unit
from {{ ref('cur_exchange_rates') }}
where rate_type = 'transfer_mid'
  and rate_date <= '{{ var("as_of", "9999-12-31") }}'
qualify row_number() over (partition by currency_code order by rate_date desc) = 1
{% endsnapshot %}
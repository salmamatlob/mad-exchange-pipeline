-- GRAIN: one row = one currency x one rate type x one publication day.
-- Incremental (merge on rate_id): each run only re-processes the last 7 days
-- (Bank Al-Maghrib can correct a recent publication), older rows are kept.
{{
    config(
        materialized='incremental',
        unique_key='rate_id',
        incremental_strategy='merge',
        partition_by={'field': 'rate_date', 'data_type': 'date'},
    )
}}
select
    rate_id,
    currency_code,
    rate_type,
    rate_date,
    unite_devise,
    rate_quoted,
    rate_mad_per_unit,
    ingested_at
from {{ ref('cur_exchange_rates') }}
{% if is_incremental() %}
where rate_date >= date_sub((select max(rate_date) from {{ this }}), interval 7 day)
{% endif %}

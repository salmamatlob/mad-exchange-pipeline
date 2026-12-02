-- SCD Type 1: one row per currency, current description only (name/country/region from a seed).
with codes as (
    select distinct currency_code from {{ ref('cur_exchange_rates') }}
)
select
    c.currency_code,
    coalesce(r.currency_name, 'unknown') as currency_name,
    coalesce(r.country, 'unknown')       as country,
    coalesce(r.region, 'unknown')        as region
from codes c
left join {{ ref('currency_reference') }} r on r.currency_code = c.currency_code

-- one row per calendar day between the first and the last publication
with bounds as (
    select min(rate_date) as d_min, max(rate_date) as d_max from {{ ref('cur_exchange_rates') }}
)
select
    d                                   as date_day,
    extract(year from d)                as year,
    extract(month from d)               as month,
    format_date('%A', d)                as weekday_name,
    extract(dayofweek from d) in (1, 7) as is_weekend
from bounds, unnest(generate_date_array(d_min, d_max)) as d

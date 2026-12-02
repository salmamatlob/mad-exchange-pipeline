-- BUSINESS QUESTION 1:
-- How did the dirham move against the euro and the US dollar, day by day?
-- (transfer mid rate, MAD per 1 unit, with the day-over-day change in %)
select
    f.rate_date,
    f.currency_code,
    f.rate_mad_per_unit,
    round(100 * (f.rate_mad_per_unit / lag(f.rate_mad_per_unit) over w - 1), 3) as pct_change_vs_previous_day
from {{ ref('fact_exchange_rates') }} f
where f.rate_type = 'transfer_mid'
  and f.currency_code in ('EUR', 'USD')
window w as (partition by f.currency_code order by f.rate_date)

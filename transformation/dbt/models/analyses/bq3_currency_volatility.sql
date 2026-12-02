-- BUSINESS QUESTION 3:
-- Which currencies were the most volatile against the dirham over the collected period?
-- (standard deviation of the daily % change of the transfer mid rate)
with daily as (
    select
        currency_code,
        rate_date,
        100 * (rate_mad_per_unit / lag(rate_mad_per_unit) over (partition by currency_code order by rate_date) - 1) as pct_change
    from {{ ref('fact_exchange_rates') }}
    where rate_type = 'transfer_mid'
)
select
    d.currency_code,
    c.currency_name,
    c.region,
    count(d.pct_change)              as days_observed,
    round(stddev(d.pct_change), 4)   as volatility_pct,
    round(min(d.pct_change), 3)      as worst_day_pct,
    round(max(d.pct_change), 3)      as best_day_pct
from daily d
join {{ ref('dim_currency') }} c using (currency_code)
where d.pct_change is not null
group by 1, 2, 3

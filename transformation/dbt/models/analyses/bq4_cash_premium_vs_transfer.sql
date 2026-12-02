-- BUSINESS QUESTION 4:
-- How much more does a traveller pay when buying foreign CASH at the counter
-- compared with the official transfer rate? (banknote_sell vs transfer_mid, same day)
with s as (
    select currency_code, rate_date, rate_mad_per_unit as cash_sell
    from {{ ref('fact_exchange_rates') }} where rate_type = 'banknote_sell'
),
m as (
    select currency_code, rate_date, rate_mad_per_unit as transfer_mid
    from {{ ref('fact_exchange_rates') }} where rate_type = 'transfer_mid'
)
select
    s.currency_code,
    c.currency_name,
    c.region,
    round(avg(s.cash_sell), 4)                              as avg_cash_sell_mad,
    round(avg(m.transfer_mid), 4)                           as avg_transfer_mid_mad,
    round(100 * avg(s.cash_sell / m.transfer_mid - 1), 2)   as avg_cash_premium_pct
from s
join m using (currency_code, rate_date)
join {{ ref('dim_currency') }} c on c.currency_code = s.currency_code
group by 1, 2, 3

-- BUSINESS QUESTION 2:
-- At the exchange counter, which currency has the widest margin between the
-- bank's selling and buying price (in % of the buying price), on the latest day?
with latest as (select max(rate_date) as d from {{ ref('fact_exchange_rates') }} where rate_type like 'banknote%'),
pivot as (
    select
        f.currency_code,
        max(if(f.rate_type = 'banknote_buy',  f.rate_mad_per_unit, null)) as buy_mad,
        max(if(f.rate_type = 'banknote_sell', f.rate_mad_per_unit, null)) as sell_mad
    from {{ ref('fact_exchange_rates') }} f, latest
    where f.rate_date = latest.d
    group by f.currency_code
)
select
    p.currency_code,
    c.currency_name,
    p.buy_mad,
    p.sell_mad,
    round(p.sell_mad - p.buy_mad, 4)                 as margin_mad,
    round(100 * (p.sell_mad / p.buy_mad - 1), 2)     as margin_pct,
    rank() over (order by p.sell_mad / p.buy_mad desc) as margin_rank
from pivot p
join {{ ref('dim_currency') }} c using (currency_code)
where p.buy_mad is not null and p.sell_mad is not null

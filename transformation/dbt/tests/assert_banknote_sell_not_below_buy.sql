-- Singular test: at the counter the bank never sells a currency cheaper than it buys it.
-- Returns the bad rows -> test fails if any row comes back.
select currency_code, rate_date, buy, sell
from (
    select
        currency_code,
        rate_date,
        max(if(rate_type = 'banknote_buy',  rate_mad_per_unit, null)) as buy,
        max(if(rate_type = 'banknote_sell', rate_mad_per_unit, null)) as sell
    from {{ ref('fact_exchange_rates') }}
    where rate_type like 'banknote%'
    group by 1, 2
)
where sell < buy

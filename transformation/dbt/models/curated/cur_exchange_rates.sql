-- Curated layer: typed, cleaned, one row per currency x rate type x publication day.
-- * unpivots the 2 endpoints into 3 rate types (banknote_buy / banknote_sell / transfer_mid)
-- * divides by unite_devise -> every rate is "MAD for 1 unit" (JPY, NOK... are quoted per 100)
-- * guards: 3-letter currency code, known unit (1/10/100/1000), rate > 0
-- * keeps the latest ingestion if a slice was ever loaded twice
with raw as (
    select
        endpoint,
        upper(trim(lib_devise))      as currency_code,
        cast(unite_devise as int64)  as unite_devise,
        achat_clientele,
        vente_clientele,
        moyen,
        rate_date,
        ingested_at
    from {{ source('raw', 'exchange_rates') }}
),

unpivoted as (
    select currency_code, unite_devise, rate_date, ingested_at, 'banknote_buy'  as rate_type, achat_clientele as rate_quoted
    from raw where endpoint = 'CoursBBE'
    union all
    select currency_code, unite_devise, rate_date, ingested_at, 'banknote_sell' as rate_type, vente_clientele as rate_quoted
    from raw where endpoint = 'CoursBBE'
    union all
    select currency_code, unite_devise, rate_date, ingested_at, 'transfer_mid'  as rate_type, moyen as rate_quoted
    from raw where endpoint = 'CoursVirement'
)

select
    concat(rate_type, '|', currency_code, '|', cast(rate_date as string)) as rate_id,
    currency_code,
    rate_type,
    rate_date,
    unite_devise,
    cast(rate_quoted as numeric)                                 as rate_quoted,
    round(cast(rate_quoted as numeric) / unite_devise, 6)       as rate_mad_per_unit,
    ingested_at
from unpivoted
where regexp_contains(currency_code, r'^[A-Z]{3}$')
  and unite_devise in (1, 10, 100, 1000)
  and rate_quoted > 0
qualify row_number() over (partition by rate_type, currency_code, rate_date order by ingested_at desc) = 1

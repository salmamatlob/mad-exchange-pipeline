-- Singular test (range guard): 1 EUR has been worth roughly 10-12 MAD for years.
-- A value outside 8-15 MAD means a unit / parsing bug (e.g. forgot to divide by unite_devise).
select rate_id, rate_mad_per_unit
from {{ ref('fact_exchange_rates') }}
where currency_code = 'EUR'
  and rate_mad_per_unit not between 8 and 15

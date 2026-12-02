-- one row per rate type (banknote buy / banknote sell / transfer mid)
select rate_type, market, side, description
from {{ ref('rate_types') }}

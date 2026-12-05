select
  store_id,
  store_name,
  region,
  timezone,
  store_type
from {{ ref('stores') }}
